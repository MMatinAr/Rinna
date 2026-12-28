import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import {
  Activity, ArrowDownLeft, ArrowUpLeft, Bell, Boxes, Check, CheckCheck,
  ClipboardList, Command, LayoutDashboard, MapPinned, Package,
  Menu, Plus, Search, Truck, Wallet, X,
} from "lucide-react";
import { useManufacturerData, type ManufacturerDistributorView, type ManufacturerProductView } from "../data/manufacturerData";
import { readDemoNetwork, writeDemoNetwork, type DemoDistributor, type DemoNetwork } from "../data/demoNetwork";
import "../manufacturer.css";
import RinnaSelect from "./RinnaSelect";
import ManufacturerProductForm, { type ManufacturerProductDraft } from "./ManufacturerProductForm";
import MoneyInput, { parseMoney, formatMoney } from "./MoneyInput";
import { createInvitation, listInvitations, revokeInvitation } from "../data/invitations";
import { apiErrorMessage, getBackendAuthSession } from "../services/cafeApiClient";
import { confirmAction, notifyError, notifyMessage, notifySuccess } from "../utils/alerts";

type Section = "overview" | "catalog" | "prices" | "distributors" | "regions";
const navItems: { id: Section; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "نمای کلی", icon: LayoutDashboard },
  { id: "catalog", label: "کاتالوگ محصولات", icon: Package },
  { id: "prices", label: "قیمت‌گذاری مناطق", icon: Wallet },
  { id: "distributors", label: "شبکه پخش", icon: Truck },
];
const money = (value: number) => value.toLocaleString("fa-IR") + " تومان";
const fa = (value: number) => value.toLocaleString("fa-IR");
const getDistributorAreas = (distributor: DemoDistributor) => {
  try {
    const raw = localStorage.getItem("rinna-distributor-v1:" + distributor.id) || (distributor.id === "SUP-3" ? localStorage.getItem("rinna-distributor-v1") : null);
    const workspace = raw ? JSON.parse(raw) : null;
    const activeZones = Array.isArray(workspace?.zones) ? workspace.zones.filter((zone: any) => zone.active).map((zone: any) => zone.name).filter(Boolean) : [];
    return Array.isArray(workspace?.zones) ? activeZones : distributor.areas;
  } catch { return distributor.areas; }
};
const apiErrorText = (error: unknown, fallback: string) => {
  if (typeof error === "object" && error) {
    return apiErrorMessage((error as { data?: unknown }).data, fallback);
  }
  return fallback;
};
type ActiveInvitation = { id: number; url: string; targetName: string; status: "pending" | "revoked"; expiresAt?: string };
const priceListStatusLabel = (status: "scheduled" | "active" | "archived") =>
  status === "active" ? "فعال" : status === "scheduled" ? "زمان‌بندی‌شده" : "بایگانی";

export default function ManufacturerDashboard() {
  // در حالت اتصال به سرویس، بدون ورود کاربر به صفحه ورود هدایت می‌شود.
  const requiresAuth = import.meta.env.VITE_MANUFACTURER_DATA_MODE !== "mock";
  const [authChecked, setAuthChecked] = useState(!requiresAuth);
  useEffect(() => {
    if (!requiresAuth) return;
    if (!getBackendAuthSession()) {
      window.location.replace("/login?next=%2Fmanufacturer");
      return;
    }
    setAuthChecked(true);
  }, [requiresAuth]);
  if (!authChecked) return null;
  return <ManufacturerWorkspace />;
}

function ManufacturerWorkspace() {
  const [section, setSection] = useState<Section>("overview");
  const [mobileNav, setMobileNav] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const notificationWrapRef = useRef<HTMLDivElement>(null);
  const [query, setQuery] = useState("");
  const [notice, setNotice] = useState("");
  const [showAdd, setShowAdd] = useState(false);
  const [editingProductId, setEditingProductId] = useState<string | null>(null);
  const [showAddDistributor, setShowAddDistributor] = useState(false);
  const [network, setNetwork] = useState<DemoNetwork>(readDemoNetwork);
  const [profileDistributorId, setProfileDistributorId] = useState<string | null>(null);
  const [profileRevision, setProfileRevision] = useState(0);
  const [newDistributor, setNewDistributor] = useState({ name: "", city: "تهران", areas: "" });
  const [addDistributorId, setAddDistributorId] = useState("");
  const [activeInvite, setActiveInvite] = useState<ActiveInvitation | null>(null);
  const [publishDate, setPublishDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [priceEdit, setPriceEdit] = useState<{ id: number; sku: string; name: string; price: string } | null>(null);
  const [regionalDistributorId, setRegionalDistributorId] = useState("");
  const [regionalProductId, setRegionalProductId] = useState("");
  const [regionalArea, setRegionalArea] = useState("");
  const [regionalPriceDraft, setRegionalPriceDraft] = useState("");
  const data = useManufacturerData(query);
  useEffect(() => {
    const sync = (event?: Event) => setNetwork((event as CustomEvent<DemoNetwork> | undefined)?.detail || readDemoNetwork());
    window.addEventListener("rinna-demo-network-updated", sync);
    const refreshProfiles = () => setProfileRevision((value) => value + 1);
    window.addEventListener("storage", sync);
    window.addEventListener("storage", refreshProfiles);
    window.addEventListener("rinna-distributor-workspace-updated", refreshProfiles);
    return () => { window.removeEventListener("rinna-demo-network-updated", sync); window.removeEventListener("storage", sync); window.removeEventListener("storage", refreshProfiles); window.removeEventListener("rinna-distributor-workspace-updated", refreshProfiles); };
  }, []);
  useEffect(() => {
    if (!profileDistributorId) return;
    const previousOverflow = document.body.style.overflow;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setProfileDistributorId(null);
    };
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", closeOnEscape);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", closeOnEscape);
    };
  }, [profileDistributorId]);
  useEffect(() => {
    if (!showNotifications) return;
    const closeOutside = (event: PointerEvent) => {
      if (event.target instanceof Node && !notificationWrapRef.current?.contains(event.target)) setShowNotifications(false);
    };
    const closeEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setShowNotifications(false);
    };
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("keydown", closeEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("keydown", closeEscape);
    };
  }, [showNotifications]);

  const manufacturerNotifications = [...(network.notifications || [])].sort((a, b) => b.createdAt.localeCompare(a.createdAt)).slice(0, 12);
  const unreadManufacturerNotifications = manufacturerNotifications.filter((item) => !item.manufacturerRead).length;
  const markManufacturerNotificationRead = (id: string) => {
    const latest = readDemoNetwork();
    const next = { ...latest, notifications: (latest.notifications || []).map((item) => item.id === id ? { ...item, manufacturerRead: true } : item) };
    setNetwork(next); writeDemoNetwork(next);
  };
  const markAllManufacturerNotificationsRead = () => {
    const latest = readDemoNetwork();
    const next = { ...latest, notifications: (latest.notifications || []).map((item) => ({ ...item, manufacturerRead: true })) };
    setNetwork(next); writeDemoNetwork(next);
  };

  const networkProducts: ManufacturerProductView[] = network.products.map((p) => ({ id: Number(p.id.replace(/\D/g, "")) || 1, name: p.name, sku: p.sku, category: p.category, pack: p.pack, price: p.basePrice, status: p.active ? "فعال" : "غیرفعال" }));
  const networkDistributors: ManufacturerDistributorView[] = network.distributors.map((d) => {
    let orders = 0;
    try {
      const workspace = JSON.parse(localStorage.getItem("rinna-distributor-v1:" + d.id) || (d.id === "SUP-3" ? localStorage.getItem("rinna-distributor-v1") : "null") || "null");
      orders = Array.isArray(workspace?.orders) ? workspace.orders.length : 0;
    } catch { /* keep the profile count at zero when local demo data is unavailable */ }
    return { id: d.id, name: d.name, area: getDistributorAreas(d).join("، ") || d.city, orders, score: "—", status: d.active ? "فعال" : "غیرفعال" };
  });

  const sourceProducts = data.isMock ? networkProducts : data.products;
  const sourceDistributors = data.isMock ? networkDistributors : data.distributors;
  const filteredProducts = useMemo(
    () => data.isMock
      ? sourceProducts.filter((p) => p.name.includes(query) || p.sku.includes(query) || p.pack.includes(query))
      : sourceProducts,
    [data.isMock, sourceProducts, query],
  );

  const filteredDistributors = useMemo(
    () => sourceDistributors.filter((d) => d.name.includes(query) || d.area.includes(query)),
    [sourceDistributors, query],
  );

  const announce = (message: string) => { setNotice(""); void notifyMessage(message); };


  const submitProduct = (draft: ManufacturerProductDraft) => {
    if (!data.isMock) {
      if (data.isCreatingProduct || data.isUpdatingProduct) return;
      const category = data.categories.find((item) => item.name === draft.category.trim());
      if (!category) {
        void notifyError("ثبت محصول انجام نشد", "دسته‌بندی انتخاب‌شده در سرور وجود ندارد؛ یک دسته‌بندی از فهرست انتخاب کن.");
        return;
      }
      const originalProduct = editingProductId ? data.products.find((item) => String(item.id) === editingProductId) : undefined;
      const currency = originalProduct?.currency ?? "IRT";
      const payload = {
        name: draft.name.trim(),
        barcode: draft.barcode.trim(),
        category_id: category.id,
        packaging: draft.packaging.trim(),
        // This form works in Toman; IRR products store their price in Rial.
        base_price: currency === "IRR" ? Math.round(draft.basePrice * 10) : draft.basePrice,
        status: draft.status ?? ((draft.active ? "active" : "inactive") as "active" | "inactive"),
      };
      void (async () => {
        try {
          if (editingProductId) {
            await data.updateProduct({ id: Number(editingProductId), body: payload }).unwrap();
            void notifySuccess("محصول ویرایش شد", "تغییرات کاتالوگ رسمی ذخیره شد.");
          } else {
            await data.createProduct(payload).unwrap();
            void notifySuccess("محصول ثبت شد", "محصول جدید به کاتالوگ رسمی اضافه شد.");
          }
          setShowAdd(false);
          setEditingProductId(null);
        } catch (caught) {
          void notifyError("ثبت محصول انجام نشد", apiErrorText(caught, "درخواست ناموفق بود."));
        }
      })();
      return;
    }
    const id = editingProductId || ("CAT-" + Date.now());
    const slug = draft.slug || ("product-" + id.toLowerCase());
    const previous = readDemoNetwork().products.find((p) => p.id === id);
    const nextProduct = {
      ...(previous || {}),
      id,
      sellerId: previous?.sellerId || "SELL-KAL",
      name: draft.name.trim(),
      sku: draft.barcode.trim() || id,
      category: draft.category,
      pack: draft.packaging.trim(),
      basePrice: draft.basePrice,
      description: draft.description.trim(),
      images: draft.images.map((image) => ({ ...image, alt: draft.name.trim() })),
      primaryImageId: draft.primaryImageId,
      slug: editingProductId && previous?.slug ? previous.slug : slug + "-" + id.toLowerCase(),
      priceTiers: draft.priceTiersEnabled ? draft.priceTiers : [],
      priceValidFrom: draft.priceValidFrom,
      priceValidUntil: draft.priceValidUntil || null,
      productionDate: draft.productionDate || null,
      expiryDate: draft.expiryDate || null,
      active: draft.active,
    };
    const latest = readDemoNetwork();
    const nextNetwork = { ...latest, products: editingProductId ? latest.products.map((p) => p.id === id ? nextProduct : p) : [nextProduct, ...latest.products], notifications: editingProductId ? (latest.notifications || []) : [...(latest.notifications || []), ...latest.distributors.filter(d=>d.active).map(d=>({id:"PRODUCT-NEW-"+Date.now()+"-"+d.id,distributorId:d.id,productId:id,productName:draft.name.trim(),oldPrice:0,newPrice:draft.basePrice,scope:"محصول جدید",createdAt:new Date().toISOString(),read:false,kind:"product" as const}))] };
    setNetwork(nextNetwork);
    writeDemoNetwork(nextNetwork);
    setShowAdd(false);
    setEditingProductId(null);
    announce(editingProductId ? "تغییرات محصول ذخیره شد." : "محصول با موفقیت ثبت شد.");
  };

  const saveDistributor = () => {
    if (!newDistributor.name.trim()) return announce("نام شرکت پخش را وارد کن.");
    if (network.distributors.some((d) => d.name.trim() === newDistributor.name.trim())) return announce("این پخش‌کننده قبلاً ثبت شده است.");
    const id = "SUP-" + Date.now();
    const next = { ...network, distributors: [...network.distributors, { id, sellerId: "SELL-KAL", name: newDistributor.name.trim(), city: newDistributor.city, areas: newDistributor.areas.split(/[،,]/).map((v) => v.trim()).filter(Boolean), active: true }] };
    setNetwork(next); writeDemoNetwork(next); setNewDistributor({ name: "", city: "تهران", areas: "" }); setShowAddDistributor(false);
    announce("پخش‌کننده اضافه شد.");
  };

  const addDistributorFromService = async () => {
    const distributorId = Number(addDistributorId);
    if (!Number.isFinite(distributorId) || distributorId <= 0) return announce("پخش‌کننده را انتخاب کن.");
    try {
      await data.addDistributor({ distributor_id: distributorId }).unwrap();
      setShowAddDistributor(false);
      setAddDistributorId("");
      void notifySuccess("پخش‌کننده به شبکه اضافه شد", "از دکمهٔ «لینک دعوت» برای ساخت دعوت‌نامه استفاده کن.");
    } catch (caught) {
      void notifyError("افزودن پخش‌کننده انجام نشد", apiErrorText(caught, "درخواست ناموفق بود."));
    }
  };

  const removeDistributor = async (distributor: ManufacturerDistributorView) => {
    const confirmed = await confirmAction({ title: "حذف پخش‌کننده از شبکه؟", text: "«" + distributor.name + "» از شبکه پخش این کارخانه حذف می‌شود. سوابق سفارش‌ها و داده‌های قبلی پاک نمی‌شوند. ادامه می‌دهی؟", confirmText: "بله، حذف از شبکه", danger: true });
    if (!confirmed) return;
    if (data.isMock) {
      const next = { ...network, distributors: network.distributors.filter((d) => d.id !== distributor.id) };
      setNetwork(next); writeDemoNetwork(next);
      announce("پخش‌کننده از شبکه حذف شد.");
      return;
    }
    if (typeof distributor.linkId !== "number") { void notifyError("حذف پخش‌کننده انجام نشد", "شناسه پخش‌کننده در دسترس نیست."); return; }
    try {
      await data.removeDistributor(distributor.linkId).unwrap();
      void notifySuccess("پخش‌کننده از شبکه حذف شد", "دعوت‌نامه‌های استفاده‌نشدهٔ این پخش‌کننده دیگر قابل پذیرش نیست.");
    } catch (caught) {
      void notifyError("حذف پخش‌کننده انجام نشد", apiErrorText(caught, "درخواست ناموفق بود."));
    }
  };

  const copyDistributorInvite = async () => {
    if (!activeInvite || activeInvite.status === "revoked" || !activeInvite.url) return;
    try { await navigator.clipboard.writeText(activeInvite.url); void notifySuccess("لینک کپی شد", "می‌توانی دعوت را برای مدیر پخش‌کننده ارسال کنی."); }
    catch { void notifyError("کپی لینک انجام نشد", "دسترسی مرورگر به کلیپ‌بورد ممکن نیست؛ لینک را دستی انتخاب و کپی کن."); }
  };

  const cancelDistributorInvite = async () => {
    if (!activeInvite || activeInvite.status === "revoked") return;
    const confirmed = await confirmAction({ title: "لغو دعوت‌نامه؟", text: "لینک دعوت این پخش‌کننده غیرفعال می‌شود و دیگر قابل استفاده نیست. ادامه می‌دهی؟", confirmText: "بله، لغو دعوت", danger: true });
    if (!confirmed) return;
    try {
      await revokeInvitation(activeInvite.id);
      setActiveInvite((current) => current ? { ...current, status: "revoked" } : current);
      void notifySuccess("دعوت‌نامه لغو شد", "لینک این دعوت‌نامه دیگر فعال نیست.");
    } catch (caught) {
      void notifyError("لغو دعوت‌نامه انجام نشد", caught instanceof Error ? caught.message : "درخواست ناموفق بود.");
    }
  };

  const createDistributorInvite = async (distributor: ManufacturerDistributorView) => {
    if (data.isMock) { void notifyMessage("ساخت لینک واقعی فقط در حالت اتصال به سرویس ممکن است."); return; }
    if (typeof distributor.distributorId !== "number") { void notifyError("ساخت لینک دعوت انجام نشد", "شناسه پخش‌کننده در دسترس نیست."); return; }
    try {
      const existing = (await listInvitations({ targetType: "distributor", targetId: String(distributor.distributorId) }))
        .find((invitation) => invitation.status === "pending");
      if (existing) {
        // Tokens are hashed server-side, so an existing link cannot be shown again.
        setActiveInvite({ id: existing.id, url: "", targetName: distributor.name, status: "pending", expiresAt: existing.expires_at });
        return;
      }
      const invite = await createInvitation({ targetType: "distributor", targetId: String(distributor.distributorId), targetName: distributor.name, role: "sales" });
      setActiveInvite({ id: invite.id, url: invite.url, targetName: distributor.name, status: invite.status === "revoked" ? "revoked" : "pending", expiresAt: invite.expires_at });
    } catch (caught) {
      void notifyError("ساخت لینک دعوت انجام نشد", caught instanceof Error ? caught.message : "درخواست ناموفق بود.");
    }
  };

  const saveBasePrice = (sku: string, price: number) => {
    const latest = readDemoNetwork();
    const currentProduct = latest.products.find((p) => p.sku === sku);
    if (!currentProduct) { announce("محصول در کاتالوگ فعلی پیدا نشد؛ صفحه را تازه‌سازی کن."); return; }
    if (!Number.isFinite(price) || price <= 0) { announce("قیمت واردشده معتبر نیست."); return; }
    if (currentProduct.basePrice === price) { announce("قیمت جدید با قیمت فعلی یکسان است."); return; }
    const changedAt = new Date().toISOString();
    const next: DemoNetwork = {
      ...latest,
      products: latest.products.map((p) => p.id === currentProduct.id ? { ...p, basePrice: price } : p),
      notifications: [
        ...(latest.notifications || []),
        ...latest.distributors.filter((d) => d.active).map((d) => ({
          id: "PRICE-BASE-" + changedAt + "-" + d.id,
          distributorId: d.id,
          productId: currentProduct.id,
          productName: currentProduct.name,
          oldPrice: currentProduct.basePrice,
          newPrice: price,
          scope: "قیمت پایه",
          createdAt: changedAt,
          read: false,
        })),
      ],
    };
    writeDemoNetwork(next);
    setNetwork(next);
    announce("قیمت پایه کارخانه تغییر کرد و برای " + fa(next.distributors.filter((d) => d.active).length) + " پخش‌کننده اعلان ارسال شد.");
  };

  const saveProductPrice = async (target: { id: number; sku: string; name: string; price: string }) => {
    const value = parseMoney(target.price);
    if (!Number.isFinite(value) || value <= 0) return announce("قیمت معتبر وارد کن.");
    if (data.isMock) {
      saveBasePrice(target.sku, value);
      setPriceEdit(null);
      return;
    }
    const originalProduct = data.products.find((item) => item.id === target.id);
    const storedPrice = originalProduct?.currency === "IRR" ? Math.round(value * 10) : value;
    try {
      await data.updateProduct({ id: target.id, body: { base_price: storedPrice } }).unwrap();
      void notifySuccess("قیمت پایه به‌روزرسانی شد", "قیمت جدید در کاتالوگ رسمی ذخیره شد.");
      setPriceEdit(null);
    } catch (caught) {
      void notifyError("ذخیره قیمت انجام نشد", apiErrorText(caught, "درخواست ناموفق بود."));
    }
  };

  const publishPriceList = async () => {
    try {
      const result = await data.publishPrices({ effective_from: publishDate }).unwrap();
      void notifySuccess("فهرست قیمت منتشر شد", `نسخهٔ ${fa(result.version)} با ${fa(result.product_count)} محصول ثبت شد.`);
    } catch (caught) {
      void notifyError("انتشار فهرست قیمت انجام نشد", apiErrorText(caught, "درخواست ناموفق بود."));
    }
  };

  const saveRegionalPrice = () => {
    const distributor = network.distributors.find((item) => item.id === regionalDistributorId && item.active);
    const product = network.products.find((item) => item.id === regionalProductId && item.active);
    const price = parseMoney(regionalPriceDraft);
    if (!distributor || !product || !regionalArea || !getDistributorAreas(distributor).includes(regionalArea) || !Number.isFinite(price) || price <= 0) {
      announce("پخش‌کننده، محصول، محدوده و قیمت معتبر را انتخاب کن.");
      return;
    }
    const key = regionalDistributorId + "::" + regionalArea;
    const oldPrice = product.regionalPrices?.[key] ?? product.basePrice;
    if (oldPrice === price) { announce("قیمت منطقه‌ای تغییری نکرده است."); return; }
    const next = {
      ...network,
      products: network.products.map((item) => item.id === product.id ? { ...item, regionalPrices: { ...(item.regionalPrices || {}), [key]: price } } : item),
      notifications: [
        ...(network.notifications || []),
        { id: "PRICE-REG-" + Date.now(), distributorId: distributor.id, productId: product.id, productName: product.name, oldPrice, newPrice: price, scope: regionalArea, createdAt: new Date().toISOString(), read: false },
      ],
    };
    setNetwork(next);
    writeDemoNetwork(next);
    announce("قیمت منطقه‌ای توسط کارخانه ثبت شد و اعلان برای پخش‌کننده ارسال شد.");
  };
  const profileDistributor = network.distributors.find((item) => item.id === profileDistributorId) || null;
  const profileData = (() => {
    void profileRevision;
    if (!profileDistributorId) return null;
    try { return JSON.parse(localStorage.getItem("rinna-distributor-v1:" + profileDistributorId) || (profileDistributorId === "SUP-3" ? localStorage.getItem("rinna-distributor-v1") : null) || "null"); } catch { return null; }
  })();
  const profileProducts = (profileData?.products || []).filter((item: any) => item.stock > 0);
  const profileOrders = profileData?.orders || [];
  const profileOpenOrders = profileOrders.filter((item: any) => !["تحویل‌شده", "لغوشده"].includes(item.status));
  const overview = data.isMock
    ? { ...data.overview, active_products: network.products.filter((p) => p.active).length, active_distributors: network.distributors.filter((d) => d.active).length, approved_distributors: network.distributors.length }
    : data.overview;
  const manufacturerName = overview.manufacturer?.name || "تولیدکننده";
  const canManage = data.isMock || overview.is_owner;
  const categoriesReady = data.isMock || data.categories.length > 0;
  const activeInviteExpired = Boolean(activeInvite && activeInvite.status === "pending" && activeInvite.expiresAt && new Date(activeInvite.expiresAt).getTime() <= Date.now());
  const productInitialDraft = (() => {
    if (!editingProductId) return undefined;
    if (data.isMock) {
      const p = network.products.find((x) => x.id === editingProductId);
      return p ? { name: p.name, barcode: p.sku, category: p.category, packaging: p.pack, basePrice: p.basePrice, description: p.description || "", images: p.images || [], primaryImageId: p.primaryImageId || p.images?.[0]?.id || "", active: p.active, slug: p.slug || "", priceTiersEnabled: !!p.priceTiers?.length, priceTiers: p.priceTiers || [], priceValidFrom: p.priceValidFrom || "", priceValidUntil: p.priceValidUntil || "", productionDate: p.productionDate || "", expiryDate: p.expiryDate || "" } : undefined;
    }
    const p = data.products.find((x) => String(x.id) === editingProductId);
    return p ? { name: p.name, barcode: p.sku, category: p.category, packaging: p.pack, basePrice: p.price, status: p.apiStatus, active: p.status === "فعال" } : undefined;
  })();

  return (
    <div className="manufacturer-shell" dir="rtl">
      <aside className={"manufacturer-sidebar " + (mobileNav ? "is-open" : "")}>
        <a className="manufacturer-brand" href="/">
          <span className="manufacturer-brand-symbol"><Command size={19} /></span>
          <span><b>RINNA</b><small>MANUFACTURER PORTAL</small></span>
        </a>
        <button className="manufacturer-mobile-close" onClick={() => setMobileNav(false)} aria-label="بستن منو"><X size={19} /></button>
        <div className="manufacturer-company">
          <span className="company-avatar">{manufacturerName.trim().charAt(0) || "ت"}</span>
          <span><b>{manufacturerName}</b><small>{canManage ? "حساب تولیدکننده" : "کارمند تولیدکننده"}</small></span>
        </div>
        <div className="manufacturer-nav-label">مدیریت شبکه</div>
        <nav className="manufacturer-nav">
          {navItems.map(({ id, label, icon: Icon }) => (
            <button key={id} className={section === id ? "selected" : ""} onClick={() => { setSection(id); setMobileNav(false); }}>
              <Icon size={17} /><span>{label}</span>{id === "distributors" && <i>{fa(data.isMock ? network.distributors.length : data.distributors.length)}</i>}
            </button>
          ))}
        </nav>
        <div className="manufacturer-sidebar-bottom">
          <div className="network-health"><span className="health-dot" /><span><b>شبکه فعال است</b><small>{data.isMock ? "داده‌های نمایشی" : "اتصال به سرویس داده"}</small></span></div>
          <div className="manufacturer-coming-soon"><span>تنظیمات شبکه</span><small>به‌زودی</small></div>
          <div className="manufacturer-coming-soon"><span>راهنما و پشتیبانی</span><small>به‌زودی</small></div>
        </div>
      </aside>
      {mobileNav && <button className="manufacturer-mobile-backdrop" aria-label="بستن منو" onClick={() => setMobileNav(false)} />}

      <main className="manufacturer-main">
        <header className="manufacturer-topbar">
          <button className="manufacturer-mobile-menu" onClick={() => setMobileNav(true)} aria-label="باز کردن منو"><Menu size={20} /></button>
          <div className="breadcrumb"><span>پنل تولیدکننده</span><b>/</b><strong>{navItems.find((item) => item.id === section)?.label}</strong></div>
          <div className="topbar-actions">
            <span className="topbar-date">{data.isMock ? "حالت ارائه MVP" : "داده‌های سرویس"}</span>
            <div className="manufacturer-notification-wrap" ref={notificationWrapRef}>
              <button className="notification-button" aria-label="اعلان‌ها" aria-expanded={showNotifications} aria-controls="manufacturer-notifications" onClick={() => setShowNotifications((open) => !open)}><Bell size={18} />{unreadManufacturerNotifications > 0 && <i>{fa(unreadManufacturerNotifications)}</i>}</button>
              {showNotifications && <div className="manufacturer-notification-popover" id="manufacturer-notifications">
                <div className="manufacturer-notification-heading"><div><b>اعلان‌های شبکه</b><small>{fa(unreadManufacturerNotifications)} خوانده‌نشده</small></div>{unreadManufacturerNotifications > 0 && <button type="button" onClick={markAllManufacturerNotificationsRead}><CheckCheck size={14}/> خواندن همه</button>}</div>
                {manufacturerNotifications.length === 0 ? <div className="manufacturer-notification-empty">هنوز اعلانی برای شبکه ثبت نشده است.</div> : manufacturerNotifications.map((item) => <div className={"manufacturer-notification-item " + (!item.manufacturerRead ? "unread" : "")} key={item.id}><div><b>{item.kind === "product" ? "محصول جدید" : "تغییر قیمت"}</b><p>{item.productName} · {item.scope || "قیمت پایه"}</p><time>{new Intl.DateTimeFormat("fa-IR", { dateStyle: "short", timeStyle: "short" }).format(new Date(item.createdAt))}</time></div>{!item.manufacturerRead && <button type="button" onClick={() => markManufacturerNotificationRead(item.id)} aria-label="خواندن اعلان"><Check size={14}/></button>}</div>)}
              </div>}
            </div>
            <span className="topbar-user">م</span>
          </div>
        </header>

        <div className="manufacturer-content">
          <div className="manufacturer-page-heading">
            <div>
              <span className="manufacturer-kicker">MANUFACTURER WORKSPACE</span>
              <h1>{section === "overview" ? "وضعیت شبکه توزیع" : navItems.find((item) => item.id === section)?.label}</h1>
              <p>{section === "overview" ? "نمایی خلاصه از محصولات، سفارش‌ها و عملکرد پخش‌کنندگان شما." : "اطلاعات رسمی شبکه را از یک نقطه مدیریت و به‌روزرسانی کنید."}</p>
            </div>
            <div className="heading-buttons">
              {section === "catalog" && canManage && <button className="manufacturer-button primary" disabled={!categoriesReady} onClick={() => setShowAdd(true)}><Plus size={16} /> محصول جدید</button>}
              {section === "distributors" && canManage && <button className="manufacturer-button primary" onClick={() => setShowAddDistributor(true)}><Plus size={16} /> افزودن پخش‌کننده</button>}
              {section === "overview" && <button className="manufacturer-button secondary" onClick={() => setSection("distributors")}>مدیریت شبکه <ArrowDownLeft size={15} /></button>}
            </div>
          </div>

          {data.isMock && <div className="manufacturer-data-note">حالت ارائه MVP فعال است؛ تغییرات کاتالوگ و شبکه در همین مرورگر بین دو پنل همگام می‌شوند. برای اتصال به بک‌اند، مقدار <code>VITE_MANUFACTURER_DATA_MODE</code> را روی <code>api</code> قرار دهید.</div>}
          {data.isLoading && <div className="manufacturer-data-note">در حال دریافت اطلاعات از سرویس...</div>}
          {data.hasError && <div className="manufacturer-data-error">دریافت بخشی از اطلاعات با خطا روبه‌رو شد. آدرس API، احراز هویت و قرارداد پاسخ سرور را بررسی کنید.</div>}
          {!data.isMock && !canManage && <div className="manufacturer-data-note">دسترسی شما فقط خواندن است؛ ساخت محصول، تغییر قیمت و مدیریت دعوت‌نامه‌ها فقط با مالک تولیدکننده است.</div>}

          {section === "overview" && <>
            <div className="manufacturer-metrics">
              <Metric label="پخش‌کنندگان فعال" value={fa(overview.active_distributors)} detail={`از ${fa(overview.approved_distributors)} پخش‌کننده تأییدشده`} icon={<Truck size={18} />} trend={`${fa(overview.approved_distributors - overview.active_distributors)} غیرفعال`} />
              <Metric label="سفارش‌های امروز" value={fa(overview.orders_today)} detail="در تمام مناطق تحت پوشش" icon={<ClipboardList size={18} />} trend="امروز" />
              <Metric label="محصولات فعال" value={fa(overview.active_products)} detail="در کاتالوگ رسمی برند" icon={<Boxes size={18} />} trend={`${fa(overview.products_needing_review)} نیازمند بررسی`} />
              <Metric label="پوشش جغرافیایی" value={fa(overview.covered_regions)} detail="منطقه تحت پوشش" icon={<MapPinned size={18} />} trend={`${fa(overview.uncovered_regions)} منطقه خالی`} />
            </div>

            <div className="manufacturer-overview-grid">
              <section className="manufacturer-panel network-panel">
                <div className="panel-heading"><div><h2>عملکرد شبکه پخش</h2><p>نرخ تحویل به‌موقع سفارش‌ها</p></div><button onClick={() => setSection("distributors")}>جزئیات <ArrowDownLeft size={14} /></button></div>
                <div className="network-summary"><strong>{fa(overview.on_time_delivery_rate)}٪</strong><span>تحویل به‌موقع</span><em><ArrowUpLeft size={13} /> {fa(overview.on_time_delivery_change)}٪</em></div>
                {data.isMock ? <div className="performance-bars">
                  {[{day:"شنبه",value:72},{day:"یکشنبه",value:88},{day:"دوشنبه",value:78},{day:"سه‌شنبه",value:94},{day:"چهارشنبه",value:83},{day:"پنجشنبه",value:97},{day:"جمعه",value:91}].map(({day,value}) => <div className="performance-day" key={day}><span>{value}٪</span><div><i style={{height: value + "%"}} /></div><small>{day}</small></div>)}
                </div> : <p className="manufacturer-chart-placeholder">برای نمایش روند هفتگی، فیلد تاریخچه عملکرد باید به قرارداد API اضافه شود.</p>}
              </section>
              <section className="manufacturer-panel attention-panel">
                <div className="panel-heading"><div><h2>نیازمند پیگیری</h2><p>مواردی که بهتر است بررسی شوند</p></div><span className="attention-count">{fa(overview.products_needing_review + overview.uncovered_regions)} مورد</span></div>
                <Attention icon={<Package size={17} />} title={`${fa(overview.products_needing_review)} محصول نیازمند بررسی`} desc="اطلاعات یا قیمت این محصولات کامل نیست." onClick={() => setSection("catalog")} />
                <Attention icon={<MapPinned size={17} />} title={`${fa(overview.uncovered_regions)} منطقه بدون پوشش`} desc="برای این مناطق پخش‌کننده فعال ندارید." onClick={() => setSection("regions")} />
                <Attention icon={<Activity size={17} />} title="بررسی عملکرد پخش‌کنندگان" desc="عملکرد تحویل و اختلاف سفارش‌ها را بررسی کنید." onClick={() => setSection("distributors")} />
              </section>
            </div>

            <section className="manufacturer-panel">
              <div className="panel-heading"><div><h2>پخش‌کنندگان اخیر</h2><p>خلاصه‌ای از عملکرد همکاران شبکه</p></div><button onClick={() => setSection("distributors")}>مشاهده همه <ArrowDownLeft size={14} /></button></div>
              <DistributorTable rows={sourceDistributors} companyLabel={manufacturerName} compact />
            </section>
          </>}

          {section === "catalog" && <section className="manufacturer-panel">
            <div className="panel-heading catalog-toolbar"><div><h2>کاتالوگ رسمی محصولات</h2><p>مشخصات و شناسه مرجع محصولات برند را مدیریت کنید.</p></div><label className="manufacturer-search"><Search size={16} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="نام محصول یا بارکد..." /></label></div>
            {!data.isMock && <div className="manufacturer-data-note">فهرست محصولات از سرویس خوانده می‌شود؛ ایجاد و ویرایش محصول و تغییر قیمت پایه برای مالک تولیدکننده فعال است.</div>}
            {!data.isMock && !categoriesReady && <div className="manufacturer-data-note">فهرست دسته‌بندی‌ها از سرور در دسترس نیست؛ تا دریافت آن امکان ساخت یا ویرایش محصول فعال نمی‌شود.</div>}
            <ProductTable products={filteredProducts} canEdit={canManage && categoriesReady} onEditPrice={(product) => setPriceEdit({ id: product.id, sku: product.sku, name: product.name, price: String(product.price) })} onEditProduct={(product) => { if (data.isMock) { const item=network.products.find(p=>p.sku===product.sku); if(!item)return; setEditingProductId(item.id); setShowAdd(true); return; } setEditingProductId(String(product.id)); setShowAdd(true); }} />
          </section>}


          {section === "prices" && (data.isMock ? <div className="manufacturer-price-layout">
            <section className="manufacturer-panel price-release">
              <span className="price-icon"><Wallet size={20} /></span>
              <h2>قیمت‌گذاری منطقه‌ای</h2>
              <p>قیمت منطقه‌ای را کارخانه برای هر محصول و هر پخش‌کننده تعیین می‌کند. این قیمت فقط برای همان محدوده اعمال می‌شود و قیمت پایه رسمی را تغییر نمی‌دهد.</p>
              <label>پخش‌کننده
                <RinnaSelect className="rinna-select-blue" ariaLabel="انتخاب پخش‌کننده" value={regionalDistributorId} placeholder="انتخاب پخش‌کننده" onChange={(id) => { setRegionalDistributorId(id); const d = network.distributors.find((x) => x.id === id); const area = d ? getDistributorAreas(d)[0] || "" : ""; setRegionalArea(area); const p = network.products.find((x) => x.id === regionalProductId); setRegionalPriceDraft(String(p?.regionalPrices?.[id + "::" + area] ?? p?.basePrice ?? "")); }} options={network.distributors.filter((d) => d.active).map((d) => ({ value: d.id, label: d.name }))} />
              </label>
              <label>محصول
                <RinnaSelect className="rinna-select-blue" ariaLabel="انتخاب محصول" value={regionalProductId} placeholder="انتخاب محصول" onChange={(id) => { setRegionalProductId(id); const p = network.products.find((x) => x.id === id); const selectedDistributor = network.distributors.find((x) => x.id === regionalDistributorId); const area = regionalArea || (selectedDistributor ? getDistributorAreas(selectedDistributor)[0] || "" : ""); setRegionalPriceDraft(formatMoney(p?.regionalPrices?.[regionalDistributorId + "::" + area] ?? p?.basePrice ?? "")); }} options={network.products.filter((p) => p.active).map((p) => ({ value: p.id, label: p.name }))} />
              </label>
              <label>محدوده تحویل
                <RinnaSelect className="rinna-select-blue" ariaLabel="انتخاب محدوده تحویل" value={regionalArea} placeholder="انتخاب محدوده" onChange={(area) => { setRegionalArea(area); const p = network.products.find((x) => x.id === regionalProductId); setRegionalPriceDraft(String(p?.regionalPrices?.[regionalDistributorId + "::" + area] ?? p?.basePrice ?? "")); }} options={network.distributors.flatMap((d) => d.id === regionalDistributorId ? getDistributorAreas(d).map((area:string) => ({ value: area, label: area })) : [])} />
              </label>
              <label>قیمت این محدوده (تومان)<MoneyInput value={regionalPriceDraft} onChange={setRegionalPriceDraft} placeholder="قیمت نهایی منطقه" /></label>
              <button className="manufacturer-button primary full" onClick={saveRegionalPrice}>ثبت و اعلام قیمت منطقه‌ای</button>
            </section>
            <section className="manufacturer-panel">
              <div className="panel-heading"><div><h2>قیمت‌های ثبت‌شده</h2><p>قیمت پایه و قیمت‌های منطقه‌ای به تفکیک پخش‌کننده</p></div></div>
              {network.products.filter((p) => p.active).map((product) => <div className="price-version" key={product.id}>
                <b>{product.name}</b><small>قیمت پایه کارخانه: {money(product.basePrice)}</small>
                {Object.entries(product.regionalPrices || {}).map(([key, value]) => {
                  const parts = key.split("::");
                  const distributor = network.distributors.find((d) => d.id === parts[0]);
                  return <div className="manufacturer-regional-price" key={key}><span>{(distributor?.name || "پخش‌کننده حذف‌شده") + " · " + parts.slice(1).join("::")}</span><strong>{money(value)}</strong></div>;
                })}
                {Object.keys(product.regionalPrices || {}).length === 0 && <small>هنوز قیمت منطقه‌ای ثبت نشده است.</small>}
              </div>)}
            </section>
          </div> : <section className="manufacturer-panel">
            <div className="panel-heading"><div><h2>نسخه‌های فهرست قیمت</h2><p>تاریخچهٔ فهرست‌های قیمت منتشرشده از سرویس</p></div></div>
            <div className="manufacturer-data-note">قیمت‌گذاری منطقه‌ای فعلاً فقط در حالت نمایشی فعال است؛ در حالت اتصال به سرویس می‌توانی فهرست قیمت جدید از قیمت پایهٔ فعلی محصولات فعال منتشر کنی.</div>
            {canManage && <div style={{ display: "flex", gap: 12, alignItems: "flex-end", flexWrap: "wrap", marginBottom: 12 }}>
              <label>شروع اعتبار<input type="date" dir="ltr" value={publishDate} onChange={(e) => setPublishDate(e.target.value)} /></label>
              <button className="manufacturer-button primary" disabled={data.isPublishingPrices || !publishDate} onClick={() => void publishPriceList()}>{data.isPublishingPrices ? "در حال انتشار…" : "انتشار فهرست قیمت"}</button>
            </div>}
            {data.priceLists.length === 0
              ? <div className="table-empty">هنوز فهرست قیمتی منتشر نشده است.</div>
              : <div className="manufacturer-table-wrap"><table className="manufacturer-table"><thead><tr><th>نسخه</th><th>وضعیت</th><th>شروع اعتبار</th><th>پایان اعتبار</th><th>تعداد محصول</th><th>زمان انتشار</th></tr></thead><tbody>
                {data.priceLists.map((list) => <tr key={list.id}>
                  <td data-label="نسخه">{fa(list.version)}</td>
                  <td data-label="وضعیت"><span className={list.status === "active" ? "table-status good" : "table-status"}>{priceListStatusLabel(list.status)}</span></td>
                  <td data-label="شروع اعتبار">{list.effective_from}</td>
                  <td data-label="پایان اعتبار">{list.effective_until || "—"}</td>
                  <td data-label="تعداد محصول">{fa(list.product_count)}</td>
                  <td data-label="زمان انتشار">{list.published_at || "—"}</td>
                </tr>)}
              </tbody></table></div>}
          </section>)}

          {section === "distributors" && <section className="manufacturer-panel">
            <div className="panel-heading"><div><h2>اعضای شبکه توزیع</h2><p>هر پخش‌کننده می‌تواند در چند منطقه و چند شبکه مجاز فعالیت کند.</p></div><label className="manufacturer-search"><Search size={16} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="جست‌وجوی پخش‌کننده..." /></label></div>

            <DistributorTable rows={filteredDistributors} companyLabel={manufacturerName} onSelect={data.isMock ? (row) => setProfileDistributorId(row.id) : undefined} onInvite={canManage ? (row) => void createDistributorInvite(row) : undefined} onRemove={canManage ? (row) => void removeDistributor(row) : undefined} />
          </section>}

          {section === "regions" && <section className="manufacturer-panel">
            <div className="panel-heading"><div><h2>پوشش مناطق توزیع</h2><p>هم‌پوشانی پخش‌کنندگان مجاز است؛ یک منطقه می‌تواند چند پخش‌کننده داشته باشد.</p></div><button className="manufacturer-button secondary" onClick={() => setSection("regions")}><MapPinned size={15} /> مشاهده محدوده‌ها</button></div>
            <div className="region-list">
              {data.regions.map((region) => <div className="region-row" key={region.id}><span className="region-pin"><MapPinned size={17} /></span><div><b>{region.name}</b><small>{region.partners}</small></div><span className={region.distributorCount === 0 ? "region-status empty" : "region-status"}>{region.distributorCount ? `${fa(region.distributorCount)} پخش‌کننده` : "نیازمند پوشش"}</span></div>)}
              {data.regions.length === 0 && <div className="table-empty">منطقه‌ای برای نمایش وجود ندارد.</div>}
            </div>
          </section>}
        </div>
      </main>

      {profileDistributor && <div className="manufacturer-modal-backdrop manufacturer-profile-backdrop" onClick={() => setProfileDistributorId(null)}>
        <section className="manufacturer-modal distributor-profile-modal" role="dialog" aria-modal="true" aria-labelledby="distributor-profile-title" onClick={(e) => e.stopPropagation()}>
          <button className="modal-close" onClick={() => setProfileDistributorId(null)} aria-label="بستن پروفایل"><X size={18}/></button>
          <div className="profile-modal-heading"><span className="manufacturer-kicker">DISTRIBUTOR PROFILE</span><h2 id="distributor-profile-title">{profileDistributor.name}</h2><p>{profileDistributor.city} · {getDistributorAreas(profileDistributor).join("، ") || "بدون محدوده فعال"}</p></div>
          <div className="manufacturer-profile-metrics">
            <div><small>محصولات دارای موجودی</small><b>{fa(profileProducts.length)}</b></div>
            <div><small>کل سفارش‌ها</small><b>{fa(profileOrders.length)}</b></div>
            <div><small>سفارش‌های در جریان</small><b>{fa(profileOpenOrders.length)}</b></div>
            <div><small>موجودی قابل فروش</small><b>{fa(profileProducts.reduce((sum: number, item: any) => sum + Math.max(0, item.stock - item.reserved), 0))}</b></div>
          </div>
          <div className="manufacturer-profile-columns">
            <div><h3>موجودی محصولات</h3>{profileProducts.length ? profileProducts.slice(0,8).map((item: any) => <div className="manufacturer-profile-row" key={item.id}><span>{item.name}</span><b>{fa(Math.max(0,item.stock-item.reserved))} قابل فروش</b></div>) : <p className="manufacturer-profile-empty">هنوز اطلاعات موجودی این پخش‌کننده ثبت نشده است.</p>}</div>
            <div><h3>آخرین سفارش‌ها</h3>{profileOrders.length ? profileOrders.slice(0,6).map((item: any) => <div className="manufacturer-profile-row" key={item.id}><span><b>{item.id}</b><small>{item.customer}</small></span><b>{item.status}</b></div>) : <p className="manufacturer-profile-empty">هنوز سفارشی برای این پخش‌کننده ثبت نشده است.</p>}</div>
          </div>
          <div className="profile-modal-footer"><button className="manufacturer-button secondary" onClick={() => setProfileDistributorId(null)}>بستن پنجره</button></div>
        </section>
      </div>}
      {priceEdit && <div className="manufacturer-modal-backdrop" onClick={() => setPriceEdit(null)}><div className="manufacturer-modal" onClick={(e) => e.stopPropagation()}><button className="modal-close" onClick={() => setPriceEdit(null)}><X size={18}/></button><h2>تغییر قیمت پایه رسمی</h2><p>{priceEdit.name} · این قیمت پس از ذخیره برای تمام پخش‌کننده‌های متصل به‌روزرسانی می‌شود.</p><label>قیمت جدید (تومان)<MoneyInput value={priceEdit.price} onChange={(price) => setPriceEdit((v) => v ? { ...v, price } : v)} /></label><button className="manufacturer-button primary full" disabled={data.isUpdatingProduct} onClick={() => void saveProductPrice(priceEdit)}>{data.isUpdatingProduct ? "در حال ذخیره…" : "ذخیره و انتشار قیمت"}</button></div></div>}
      {activeInvite && <div className="manufacturer-modal-backdrop" onClick={() => setActiveInvite(null)}>
        <section className="manufacturer-modal" onClick={(e) => e.stopPropagation()}>
          <button className="modal-close" onClick={() => setActiveInvite(null)}><X size={18}/></button>
          <h2>لینک دعوت پخش‌کننده</h2>
          <p>دعوت‌نامه برای «{activeInvite.targetName}» ساخته شد. این لینک یک‌بارمصرف است و پس از ۲۴ ساعت منقضی می‌شود.</p>
          <div className="manufacturer-invite-link"><code>{activeInvite.status === "revoked" ? "این دعوت‌نامه لغو شد و لینک آن غیرفعال است." : activeInviteExpired ? "مدت اعتبار این دعوت‌نامه (۲۴ ساعت) به پایان رسیده است؛ آن را لغو کن و لینک تازه بساز." : activeInvite.url ? activeInvite.url : "یک دعوت‌نامهٔ فعال برای این پخش‌کننده وجود دارد. لینک دعوت فقط هنگام ساخت نمایش داده می‌شود؛ برای ساخت لینک تازه، دعوت‌نامهٔ فعلی را لغو کن."}</code></div>
          {activeInvite.status !== "revoked" && !activeInviteExpired && activeInvite.url && <button className="manufacturer-button primary full" onClick={() => void copyDistributorInvite()}>کپی لینک</button>}
          {activeInvite.status !== "revoked" && <button className="manufacturer-button secondary full" onClick={() => void cancelDistributorInvite()}>لغو دعوت‌نامه</button>}
        </section>
      </div>}
      {showAddDistributor && <div className="manufacturer-modal-backdrop" onClick={() => setShowAddDistributor(false)}>
        <div className="manufacturer-modal" onClick={(e) => e.stopPropagation()}>
          <button className="modal-close" onClick={() => setShowAddDistributor(false)}><X size={18} /></button>
          <h2>افزودن پخش‌کننده به شبکه</h2>
          {data.isMock ? <>
            <p>در نسخه نمایشی، نام شرکت و محدوده فعالیت را ثبت کن تا در فضای پخش‌کننده هم قابل مشاهده شود.</p>
            <label>نام شرکت پخش<input value={newDistributor.name} onChange={(e) => setNewDistributor((v) => ({ ...v, name: e.target.value }))} placeholder="مثلاً پخش مرکزی" /></label>
            <label>شهر اصلی فعالیت<input value={newDistributor.city} onChange={(e) => setNewDistributor((v) => ({ ...v, city: e.target.value }))} /></label>
            <label>محدوده‌ها (با ویرگول فارسی جدا کن)<input value={newDistributor.areas} onChange={(e) => setNewDistributor((v) => ({ ...v, areas: e.target.value }))} placeholder="شمال تهران، مرکز تهران" /></label>
            <button className="manufacturer-button primary full" onClick={saveDistributor}>افزودن به شبکه</button>
          </> : <>
            <p>پخش‌کنندهٔ فعال را از فهرست سرویس انتخاب کن تا به شبکهٔ این کارخانه اضافه شود.</p>
            <label>پخش‌کننده
              <RinnaSelect className="rinna-select-blue" ariaLabel="انتخاب پخش‌کننده" value={addDistributorId} placeholder={data.isLoadingAvailableDistributors ? "در حال دریافت…" : "انتخاب پخش‌کننده"} onChange={setAddDistributorId} options={data.availableDistributors.map((item) => ({ value: String(item.id), label: item.name + (item.city ? " · " + item.city : "") }))} />
            </label>
            {!data.isLoadingAvailableDistributors && data.availableDistributors.length === 0 && <small>پخش‌کنندهٔ فعال دیگری برای افزودن وجود ندارد.</small>}
            <button className="manufacturer-button primary full" disabled={data.isAddingDistributor || !addDistributorId} onClick={() => void addDistributorFromService()}>{data.isAddingDistributor ? "در حال افزودن…" : "افزودن به شبکه"}</button>
          </>}
        </div>
      </div>}
      {notice && <div className="manufacturer-toast"><Check size={17} />{notice}<button onClick={() => setNotice("")} aria-label="بستن"><X size={14} /></button></div>}
      {showAdd && <ManufacturerProductForm initialDraft={productInitialDraft} categories={data.isMock ? undefined : data.categories.map((item) => ({ value: item.name, label: item.name }))} requireImages={data.isMock} showReviewStatus={!data.isMock} submitting={data.isCreatingProduct || data.isUpdatingProduct} onClose={() => {setShowAdd(false);setEditingProductId(null);}} onSubmit={submitProduct} />}
    </div>
  );
}

function Metric({ label, value, detail, icon, trend }: { label: string; value: string; detail: string; icon: ReactNode; trend: string }) {
  return <div className="manufacturer-metric"><span className="metric-icon">{icon}</span><small>{label}</small><strong>{value}</strong><p>{detail}</p><em>{trend}</em></div>;
}
function Attention({ icon, title, desc, onClick }: { icon: ReactNode; title: string; desc: string; onClick: () => void }) {
  return <button className="attention-item" onClick={onClick}><span>{icon}</span><div><b>{title}</b><small>{desc}</small></div><ArrowDownLeft size={15} /></button>;
}
function ProductTable({ products, canEdit = true, onEditPrice, onEditProduct }: { products: ManufacturerProductView[]; canEdit?: boolean; onEditPrice: (product: ManufacturerProductView) => void; onEditProduct: (product: ManufacturerProductView) => void }) {
  return <div className="manufacturer-table-wrap"><table className="manufacturer-table"><thead><tr><th>محصول</th><th>شناسه کالا</th><th>بسته‌بندی</th><th>قیمت پایه</th><th>وضعیت</th>{canEdit && <th>عملیات</th>}</tr></thead><tbody>{products.map((p) => <tr key={p.id}><td data-label="محصول"><b>{p.name}</b><small>{p.category}</small></td><td data-label="شناسه کالا">{p.sku}</td><td data-label="بسته‌بندی">{p.pack}</td><td data-label="قیمت پایه">{money(p.price)}</td><td data-label="وضعیت"><span className={p.status === "فعال" ? "table-status good" : "table-status warn"}>{p.status}</span></td>{canEdit && <td data-label="عملیات"><div className="product-table-actions"><button className="manufacturer-button secondary" onClick={() => onEditPrice(p)}>تغییر قیمت</button><button className="manufacturer-button secondary" onClick={() => onEditProduct(p)}>ویرایش محصول</button></div></td>}</tr>)}</tbody></table>{products.length === 0 && <div className="table-empty">محصولی پیدا نشد.</div>}</div>;
}
function DistributorTable({ rows, companyLabel, compact = false, onRemove, onSelect, onInvite }: { rows: ManufacturerDistributorView[]; companyLabel?: string; compact?: boolean; onRemove?: (row: ManufacturerDistributorView) => void; onSelect?: (row: ManufacturerDistributorView) => void; onInvite?: (row: ManufacturerDistributorView) => void }) {
  const visibleRows = compact ? rows.slice(0, 3) : rows;
  return <div className="manufacturer-table-wrap"><table className="manufacturer-table"><thead><tr><th>پخش‌کننده</th><th>محدوده فعالیت</th><th>سفارش‌های ماه</th><th>تحویل به‌موقع</th><th>وضعیت</th>{(onRemove || onSelect || onInvite) && <th>عملیات</th>}</tr></thead><tbody>{visibleRows.map((d) => <tr key={d.id}><td data-label="پخش‌کننده"><b>{d.name}</b><small>{companyLabel ? "شبکه رسمی " + companyLabel : "شبکه رسمی"}</small></td><td data-label="محدوده فعالیت">{d.area}</td><td data-label="سفارش‌های ماه">{fa(d.orders)}</td><td data-label="تحویل به‌موقع">{d.score}</td><td data-label="وضعیت"><span className={d.status === "فعال" ? "table-status good" : d.status === "غیرفعال" ? "table-status" : "table-status warn"}>{d.status}</span></td>{(onRemove || onSelect || onInvite) && <td data-label="عملیات">{onSelect && <button className="manufacturer-button secondary" onClick={() => onSelect(d)}>پروفایل</button>} {onInvite && <button className="manufacturer-button secondary" onClick={() => onInvite(d)}>لینک دعوت</button>} {onRemove && <button className="manufacturer-button secondary" onClick={() => onRemove(d)}>حذف از شبکه</button>}</td>}</tr>)}</tbody></table>{visibleRows.length === 0 && <div className="table-empty">پخش‌کننده‌ای پیدا نشد.</div>}</div>;
}
