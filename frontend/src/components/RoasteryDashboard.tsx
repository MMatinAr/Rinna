import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { Activity, Bean, Boxes, ChartNoAxesCombined, Check, ChevronLeft, CircleHelp, Coffee, LayoutDashboard, LogOut, Menu, Package, Plus, Search, ShoppingBag, Store, Trash2, X } from "lucide-react";
import "./RoasteryDashboard.css";
import { clearRoasteryAccess, hasRoasteryAccess } from "../services/authVerification";
import { backendLogout, cafeApiGetAll, cafeApiJson, cafeApiMutation, clearBackendAuthSession, getBackendAuthSession } from "../services/cafeApiClient";

type Variant = {
  id: number; catalog_item: number | null; catalog_item_name: string | null;
  quantity: number; unit: "gram" | "kilogram" | "milliliter" | "liter";
  price: string | number; stock_quantity: number; is_active: boolean;
};
type Product = {
  id: number; name: string; product_code: string | null; coffee_type: string;
  roast_level: "" | "light" | "medium" | "medium_dark" | "dark";
  description: string; publication_status: "draft" | "published" | "archived";
  origin_type: "" | "single_origin" | "blend"; tasting_notes: string; origin: string;
  processing_method: string; image?: string | null; variants: Variant[];
  created_at: string; updated_at: string;
};
type OrderItem = { id: number; product_name: string; package_size: string; unit_price: string | number; quantity: number; total_price: string | number };
type Order = {
  id: number; order_number: string; recipient_name: string; recipient_phone: string;
  order_status: "registered" | "processing" | "shipped" | "delivered" | "cancelled";
  subtotal: string | number; total_price: string | number; shipping_cost: string | number;
  city: string; created_at: string; items: OrderItem[];
};
type Profile = {
  id: number; name: string; slug: string; city: string; province: string;
  address_text: string; landline_phone: string; mobile_phone: string; bio: string;
  status: "pending" | "active" | "rejected" | "suspended"; avatar?: string | null;
};
type ProductForm = {
  name: string; product_code: string; origin_type: Product["origin_type"]; roast_level: Product["roast_level"];
  coffee_type: string; description: string; publication_status: "draft" | "published";
  packageWeight: string; packagePrice: string; packageStock: string;
};

const money = (value: number) => new Intl.NumberFormat("fa-IR").format(value) + " تومان";
const unitLabel = (unit: string) => unit === "gram" ? "گرم" : unit === "kilogram" ? "کیلوگرم" : unit === "milliliter" ? "میلی‌لیتر" : "لیتر";
const originLabel = (value: string) => value === "blend" ? "بلند" : value === "single_origin" ? "تک‌خاستگاه" : "نامشخص";
const roastLabel = (value: string) => value === "light" ? "روشن" : value === "medium" ? "متوسط" : value === "medium_dark" ? "متوسط رو به تیره" : value === "dark" ? "تیره" : "نامشخص";
const publicationLabel = (value: string) => value === "published" ? "منتشرشده" : value === "archived" ? "بایگانی" : "پیش‌نویس";
const orderStatusLabel = (value: string) => value === "registered" ? "ثبت‌شده" : value === "processing" ? "در حال آماده‌سازی" : value === "shipped" ? "ارسال‌شده" : value === "delivered" ? "تحویل‌شده" : "لغوشده";
const roasteryStatusLabel = (value: string) => value === "active" ? "تأییدشده" : value === "pending" ? "در انتظار تأیید" : value === "rejected" ? "ردشده" : "معلق";
const orderActions = (status: Order["order_status"]): { to: Order["order_status"]; label: string }[] =>
  status === "registered" ? [{ to: "processing", label: "شروع آماده‌سازی" }, { to: "cancelled", label: "لغو" }]
    : status === "processing" ? [{ to: "shipped", label: "ارسال شد" }, { to: "cancelled", label: "لغو" }]
      : status === "shipped" ? [{ to: "delivered", label: "تحویل شد" }] : [];
const defaultProductForm = (): ProductForm => ({ name: "", product_code: "", origin_type: "blend", roast_level: "medium", coffee_type: "", description: "", publication_status: "draft", packageWeight: "250", packagePrice: "", packageStock: "0" });
const nav = [{ id: "overview", label: "داشبورد", icon: LayoutDashboard }, { id: "products", label: "محصولات", icon: Coffee }, { id: "inventory", label: "انبار و موجودی", icon: Boxes }, { id: "orders", label: "سفارش‌ها", icon: ShoppingBag }, { id: "profile", label: "پروفایل رستری", icon: Store }];

export default function RoasteryDashboard() {
  const [tab, setTab] = useState("overview"), [mobileNav, setMobileNav] = useState(false), [accessReady, setAccessReady] = useState(false), [accessError, setAccessError] = useState("");
  const [products, setProducts] = useState<Product[]>([]), [orders, setOrders] = useState<Order[]>([]);
  const [profile, setProfile] = useState<Profile>({ id: 0, name: "", slug: "", city: "", province: "", address_text: "", landline_phone: "", mobile_phone: "", bio: "", status: "pending" });
  const [busy, setBusy] = useState(false);
  const [query, setQuery] = useState(""), [showProduct, setShowProduct] = useState(false), [editing, setEditing] = useState<Product | null>(null);
  const [productForm, setProductForm] = useState<ProductForm>(defaultProductForm);
  const [variantEdits, setVariantEdits] = useState<Record<number, { price: string; stock: string }>>({});
  const [stockEdit, setStockEdit] = useState<{ productId: number; variantId: number; quantity: string } | null>(null), [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    (async () => {
      if (!getBackendAuthSession() || !hasRoasteryAccess()) { window.location.replace("/roastery/login"); return; }
      try {
        const me = await cafeApiJson<Profile>("/roastery/me/");
        const [productRows, orderRows] = await Promise.all([
          cafeApiGetAll<Product>("/roastery/products/"),
          cafeApiGetAll<Order>("/roastery/orders/")
        ]);
        if (!active) return;
        setProfile(me); setProducts(productRows); setOrders(orderRows); setAccessReady(true);
      } catch (error) {
        if (active) setAccessError(error instanceof Error ? error.message : "دسترسی به پنل رستری ممکن نشد.");
      }
    })();
    return () => { active = false; };
  }, []);

  const reloadProducts = async () => {
    const rows = await cafeApiGetAll<Product>("/roastery/products/");
    setProducts(rows);
    return rows;
  };

  const lowStock = useMemo(() => products.flatMap(product => product.variants.filter(variant => variant.is_active && variant.stock_quantity <= 5).map(variant => ({ product, variant }))), [products]);
  const visibleProducts = useMemo(() => products.filter(p => (`${p.name} ${p.product_code || ""}`).toLowerCase().includes(query.toLowerCase())), [products, query]);
  const openOrders = orders.filter(order => order.order_status !== "delivered" && order.order_status !== "cancelled");
  const totalSales = orders.filter(order => order.order_status !== "cancelled").reduce((sum, order) => sum + Number(order.total_price || 0), 0);

  const openNew = () => { setEditing(null); setProductForm(defaultProductForm()); setVariantEdits({}); setShowProduct(true); };
  const openEdit = (product: Product) => {
    setEditing(product);
    setProductForm({
      name: product.name, product_code: product.product_code || "", origin_type: product.origin_type || "", roast_level: product.roast_level || "",
      coffee_type: product.coffee_type || "", description: product.description || "", publication_status: product.publication_status === "published" ? "published" : "draft",
      packageWeight: "250", packagePrice: "", packageStock: "0"
    });
    const edits: Record<number, { price: string; stock: string }> = {};
    product.variants.forEach(variant => { edits[variant.id] = { price: String(Number(variant.price)), stock: String(variant.stock_quantity) }; });
    setVariantEdits(edits);
    setShowProduct(true);
  };

  const saveProduct = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    const name = productForm.name.trim();
    if (!name) { setNotice("نام محصول را وارد کن."); return; }
    setBusy(true); setNotice("");
    try {
      const payload = {
        name, product_code: productForm.product_code.trim() || null, origin_type: productForm.origin_type, roast_level: productForm.roast_level,
        coffee_type: productForm.coffee_type.trim(), description: productForm.description.trim(), publication_status: productForm.publication_status
      };
      let productId = editing?.id;
      if (editing) {
        await cafeApiMutation(`/roastery/products/${editing.id}/`, "PATCH", payload, "ویرایش محصول ناموفق بود.");
      } else {
        const created = await cafeApiMutation<Product>("/roastery/products/", "POST", payload, "ثبت محصول ناموفق بود.");
        productId = created.id;
      }
      const weight = Number(productForm.packageWeight), price = Number(productForm.packagePrice), stock = Number(productForm.packageStock || 0);
      if (productId && weight > 0 && price > 0) {
        await cafeApiMutation(`/roastery/products/${productId}/variants/`, "POST", {
          quantity: weight, unit: "gram", price, stock_quantity: Number.isFinite(stock) && stock >= 0 ? stock : 0
        }, "ثبت بسته فروش ناموفق بود.");
      }
      await reloadProducts();
      setShowProduct(false);
      setNotice(editing ? "محصول ذخیره شد." : "محصول جدید ثبت شد.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "ثبت محصول ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const removeProduct = async (product: Product) => {
    if (!window.confirm(`محصول «${product.name}» بایگانی شود؟`)) return;
    setBusy(true); setNotice("");
    try {
      await cafeApiMutation(`/roastery/products/${product.id}/`, "DELETE", undefined, "بایگانی محصول ناموفق بود.");
      await reloadProducts();
      setNotice("محصول بایگانی شد.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "بایگانی محصول ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const saveVariant = async (productId: number, variantId: number) => {
    const draft = variantEdits[variantId];
    if (!draft) return;
    const price = Number(draft.price), stock = Number(draft.stock);
    if (!Number.isFinite(price) || price <= 0 || !Number.isFinite(stock) || stock < 0) { setNotice("قیمت و موجودی بسته را معتبر وارد کن."); return; }
    setBusy(true); setNotice("");
    try {
      await cafeApiMutation(`/roastery/products/${productId}/variants/${variantId}/`, "PATCH", { price, stock_quantity: stock }, "ذخیره بسته فروش ناموفق بود.");
      const rows = await reloadProducts();
      const fresh = rows.find(row => row.id === productId) || null;
      if (fresh) setEditing(fresh);
      setNotice("بسته فروش ذخیره شد.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "ذخیره بسته فروش ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const removeVariant = async (productId: number, variantId: number) => {
    if (!window.confirm("این بسته فروش حذف شود؟")) return;
    setBusy(true); setNotice("");
    try {
      await cafeApiMutation(`/roastery/products/${productId}/variants/${variantId}/`, "DELETE", undefined, "حذف بسته فروش ناموفق بود.");
      const rows = await reloadProducts();
      const fresh = rows.find(row => row.id === productId) || null;
      setEditing(fresh);
      setNotice("بسته فروش حذف شد.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "حذف بسته فروش ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const saveStockEdit = async () => {
    if (!stockEdit) return;
    const quantity = Number(stockEdit.quantity);
    if (!Number.isFinite(quantity) || quantity < 0 || !Number.isInteger(quantity)) { setNotice("موجودی باید عدد صحیح نامنفی باشد."); return; }
    setBusy(true); setNotice("");
    try {
      await cafeApiMutation(`/roastery/products/${stockEdit.productId}/variants/${stockEdit.variantId}/`, "PATCH", { stock_quantity: quantity }, "اصلاح موجودی ناموفق بود.");
      await reloadProducts();
      setStockEdit(null);
      setNotice("موجودی به‌روزرسانی شد.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "اصلاح موجودی ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const changeOrderStatus = async (order: Order, status: Order["order_status"]) => {
    setBusy(true); setNotice("");
    try {
      const updated = await cafeApiMutation<Order>(`/roastery/orders/${order.id}/status/`, "POST", { status }, "تغییر وضعیت سفارش ناموفق بود.");
      setOrders(current => current.map(row => row.id === order.id ? updated : row));
      setNotice(`وضعیت سفارش ${order.order_number} به «${orderStatusLabel(updated.order_status)}» تغییر کرد.`);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "تغییر وضعیت سفارش ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const saveProfile = async () => {
    if (profile.name.trim().length < 2) { setNotice("نام رستری را کامل وارد کن."); return; }
    setBusy(true); setNotice("");
    try {
      const updated = await cafeApiMutation<Profile>("/roastery/me/", "PATCH", {
        name: profile.name.trim(), city: profile.city.trim(), province: profile.province.trim(), address_text: profile.address_text.trim(),
        landline_phone: profile.landline_phone.trim(), mobile_phone: profile.mobile_phone.trim(), bio: profile.bio.trim()
      }, "ذخیره پروفایل ناموفق بود.");
      setProfile(updated);
      setNotice("پروفایل رستری ذخیره شد.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "ذخیره پروفایل ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const logout = async () => { await backendLogout(); clearRoasteryAccess(); window.location.href = "/roastery/login"; };

  if (accessError) return <div className="rd-app" dir="rtl"><main className="rd-main"><div className="rd-content"><div className="rd-empty"><ShoppingBag size={30} /><b>دسترسی به پنل رستری ممکن نشد.</b><p>{accessError}</p><button className="rd-primary" onClick={() => { clearBackendAuthSession(); clearRoasteryAccess(); window.location.href = "/roastery/login"; }}>بازگشت به ورود</button></div></div></main></div>;
  if (!accessReady) return null;

  const pendingVariantCount = (product: Product) => product.variants.length;

  return <div className="rd-app" dir="rtl">
    <aside className={mobileNav ? "rd-sidebar is-open" : "rd-sidebar"}><div className="rd-brand"><span className="rd-brand-mark"><Bean size={23} /></span><span><b>RINNA</b><small>ROASTERY WORKSPACE</small></span><button className="rd-close-nav" onClick={() => setMobileNav(false)} aria-label="بستن منو"><X size={18} /></button></div><div className="rd-workspace-label">فضای کاری</div><nav>{nav.map(item => { const Icon = item.icon; return <button key={item.id} className={tab === item.id ? "active" : ""} onClick={() => { setTab(item.id); setMobileNav(false); }}><Icon size={18} />{item.label}{tab === item.id && <ChevronLeft size={16} />}</button>; })}</nav><div className="rd-sidebar-bottom"><div className="rd-help"><CircleHelp size={18} /><span><b>راهنمای پنل</b><small>پنل متصل به سرور</small></span></div><div className="rd-user"><div className="rd-avatar">R</div><span><b>{profile.name || "مدیر رستری"}</b><small>{roasteryStatusLabel(profile.status)}</small></span><button className="rd-logout" title="خروج" aria-label="خروج از پنل" onClick={() => void logout()}><LogOut size={17} /></button></div></div></aside>
    {mobileNav && <button className="rd-backdrop" onClick={() => setMobileNav(false)} aria-label="بستن منو" />}
    <main className="rd-main"><header className="rd-topbar"><button className="rd-menu-button" onClick={() => setMobileNav(true)} aria-label="باز کردن منو"><Menu /></button><div className="rd-breadcrumb">پنل رستری <ChevronLeft size={14} /><b>{nav.find(x => x.id === tab)?.label}</b></div><div className="rd-top-actions"><span className="rd-live-dot" />متصل به سرور <div className="rd-top-avatar">R</div></div></header>
      <div className="rd-content">
        <div className="rd-page-heading"><div><span className="rd-eyebrow">ROASTERY MANAGEMENT</span><h1>{tab === "overview" ? "نمای کلی رستری" : nav.find(x => x.id === tab)?.label}</h1><p>{tab === "overview" ? "وضعیت محصولات، موجودی و سفارش‌های کسب‌وکارت را یک‌جا ببین." : "اطلاعات از سرور RINNA خوانده و همان‌جا ذخیره می‌شود."}</p></div>{tab === "products" && <button className="rd-primary" onClick={openNew}><Plus size={17} /> محصول جدید</button>}</div>
        {notice && <div className="rd-notice"><Check size={17} />{notice}<button onClick={() => setNotice("")} aria-label="بستن"><X size={15} /></button></div>}
        {tab === "overview" && <><div className="rd-welcome"><div><span>خوش آمدی، مدیر رستری</span><h2>{profile.name || "رستری من"}</h2><p>برای شروع، کاتالوگ و موجودی بسته‌هایت را به‌روز نگه دار.</p></div><div className="rd-welcome-icon"><Coffee size={40} /></div></div><div className="rd-kpis"><article><span className="rd-kpi-icon"><Package /></span><small>کل محصولات</small><strong>{products.length.toLocaleString("fa-IR")}</strong><em>{products.filter(p => p.publication_status === "published").length.toLocaleString("fa-IR")} محصول منتشرشده</em></article><article><span className="rd-kpi-icon"><Boxes /></span><small>بسته‌های کم‌موجودی</small><strong>{lowStock.length.toLocaleString("fa-IR")}</strong><em>موجودی ۵ یا کمتر</em></article><article><span className="rd-kpi-icon"><ShoppingBag /></span><small>سفارش‌های باز</small><strong>{openOrders.length.toLocaleString("fa-IR")}</strong><em>سفارش‌های ثبت‌شده در سرور</em></article><article><span className="rd-kpi-icon"><ChartNoAxesCombined /></span><small>فروش ثبت‌شده</small><strong>{money(totalSales)}</strong><em>مجموع سفارش‌های لغونشده</em></article></div><div className="rd-overview-grid"><section className="rd-card"><div className="rd-card-heading"><div><h3>هشدار موجودی</h3><p>بسته‌هایی که موجودی آن‌ها کم است</p></div><button onClick={() => setTab("inventory")}>مدیریت انبار <ChevronLeft size={15} /></button></div>{lowStock.length ? lowStock.map(({ product, variant }) => <div className="rd-stock-alert" key={`${product.id}-${variant.id}`}><span className="rd-alert-mark"><Activity size={17} /></span><div><b>{product.name}</b><small>{variant.quantity} {unitLabel(variant.unit)} موجود · {money(Number(variant.price))}</small></div><span>نیاز به تأمین</span></div>) : <div className="rd-empty-inline"><Check />موجودی همه بسته‌ها مناسب است.</div>}</section><section className="rd-card"><div className="rd-card-heading"><div><h3>محصولات اخیر</h3><p>آخرین تغییرات کاتالوگ</p></div><button onClick={() => setTab("products")}>همه محصولات <ChevronLeft size={15} /></button></div>{products.slice(0, 4).map(p => <div className="rd-product-line" key={p.id}><div className="rd-product-icon"><Coffee size={17} /></div><span><b>{p.name}</b><small>{p.product_code || "بدون کد"} · {p.variants.length} بسته</small></span><strong>{p.variants[0] ? money(Number(p.variants[0].price)) : "—"}</strong></div>)}{!products.length && <div className="rd-empty-inline"><Check />هنوز محصولی ثبت نشده است.</div>}</section></div></>}

        {tab === "products" && <section className="rd-card"><div className="rd-card-heading"><div><h3>کاتالوگ محصولات</h3><p>محصولات قابل عرضه، پیش‌نویس‌ها و بسته‌های فروش</p></div><label className="rd-search"><Search size={16} /><input value={query} onChange={e => setQuery(e.target.value)} placeholder="جست‌وجوی نام یا کد محصول" /></label></div><div className="rd-table-wrap"><table className="rd-table"><thead><tr><th>محصول</th><th>نوع</th><th>رست</th><th>بسته‌ها</th><th>قیمت پایه</th><th>وضعیت</th><th>عملیات</th></tr></thead><tbody>{visibleProducts.map(p => <tr key={p.id}><td><b>{p.name}</b><small>{p.product_code || "—"}</small></td><td>{originLabel(p.origin_type)}</td><td>{roastLabel(p.roast_level)}</td><td>{pendingVariantCount(p) ? p.variants.map(v => `${v.quantity} ${unitLabel(v.unit)}`).join(" · ") : "بدون بسته"}</td><td>{p.variants[0] ? money(Number(p.variants[0].price)) : "—"}</td><td><span className={p.publication_status === "published" ? "rd-status active" : "rd-status draft"}>{publicationLabel(p.publication_status)}</span></td><td><div className="rd-row-actions"><button onClick={() => openEdit(p)} disabled={busy}>ویرایش</button><button className="danger" onClick={() => void removeProduct(p)} disabled={busy || p.publication_status === "archived"}><Trash2 size={15} /></button></div></td></tr>)}</tbody></table>{!visibleProducts.length && <div className="rd-empty">محصولی با این مشخصات پیدا نشد.</div>}</div></section>}

        {tab === "inventory" && <><div className="rd-section-note"><Boxes size={19} /><span><b>موجودی بسته‌های فروش</b><small>موجودی هر بسته از سرور خوانده می‌شود؛ با فروش سفارش‌ها به‌صورت خودکار کم و با لغو سفارش برگشت داده می‌شود.</small></span></div><section className="rd-card"><div className="rd-card-heading"><div><h3>موجودی بسته‌ها</h3><p>موجودی فعلی هر بسته فروش</p></div></div>{products.flatMap(product => product.variants.map(variant => <div className="rd-inventory-row" key={`${product.id}-${variant.id}`}><div><b>{product.name}</b><small>{variant.quantity} {unitLabel(variant.unit)} · {money(Number(variant.price))}{!variant.is_active && " · غیرفعال"}</small></div><div className="rd-stock-meter"><span><b>{variant.stock_quantity}</b> عدد</span></div><span className={variant.stock_quantity <= 5 ? "rd-status low" : "rd-status active"}>{variant.stock_quantity <= 5 ? "کمبود" : "مناسب"}</span><div className="rd-stock-edit">{stockEdit?.productId === product.id && stockEdit?.variantId === variant.id ? <><input inputMode="numeric" value={stockEdit.quantity} onChange={e => setStockEdit({ ...stockEdit, quantity: e.target.value.replace(/[^0-9]/g, "") })} placeholder="موجودی جدید" /><button onClick={() => void saveStockEdit()} disabled={busy}>ثبت</button><button onClick={() => setStockEdit(null)}><X size={15} /></button></> : <button onClick={() => setStockEdit({ productId: product.id, variantId: variant.id, quantity: String(variant.stock_quantity) })}>اصلاح موجودی</button>}</div></div>))}{!products.some(product => product.variants.length) && <div className="rd-empty">هنوز بسته فروشی ثبت نشده است.</div>}</section></>}

        {tab === "orders" && <section className="rd-card"><div className="rd-card-heading"><div><h3>سفارش‌های عمده</h3><p>پیگیری سفارش‌های دریافتی از بازار RINNA</p></div></div>{orders.length ? orders.map(order => <div className="rd-order-row" key={order.id}><div><b>{order.order_number} · {order.recipient_name || "مشتری"}</b><small>{order.items.map(item => `${item.product_name} (${item.package_size}) ×${item.quantity}`).join("، ") || "بدون قلم"}</small></div><strong>{money(Number(order.total_price))}</strong><span className={order.order_status === "cancelled" ? "rd-status low" : "rd-status draft"}>{orderStatusLabel(order.order_status)}</span><div className="rd-row-actions">{orderActions(order.order_status).map(action => <button key={action.to} onClick={() => void changeOrderStatus(order, action.to)} disabled={busy}>{action.label}</button>)}</div></div>) : <div className="rd-empty"><ShoppingBag size={30} /><b>هنوز سفارشی ثبت نشده است.</b><p>سفارش‌های عمده ثبت‌شده در بازار RINNA در این بخش نمایش داده می‌شوند.</p></div>}</section>}

        {tab === "profile" && <div className="rd-profile-grid"><section className="rd-card rd-profile-form"><h3>اطلاعات رستری</h3><label>نام رستری<input value={profile.name} onChange={e => setProfile({ ...profile, name: e.target.value })} /></label><label>شهر<input value={profile.city} onChange={e => setProfile({ ...profile, city: e.target.value })} /></label><label>استان<input value={profile.province} onChange={e => setProfile({ ...profile, province: e.target.value })} /></label><label>نشانی<input value={profile.address_text} onChange={e => setProfile({ ...profile, address_text: e.target.value })} /></label><label>شماره تماس<input value={profile.landline_phone} onChange={e => setProfile({ ...profile, landline_phone: e.target.value })} inputMode="tel" /></label><label>موبایل<input value={profile.mobile_phone} onChange={e => setProfile({ ...profile, mobile_phone: e.target.value })} inputMode="tel" /></label><label>معرفی کوتاه<textarea rows={4} value={profile.bio} onChange={e => setProfile({ ...profile, bio: e.target.value })} /></label><button className="rd-primary" onClick={() => void saveProfile()} disabled={busy}>ذخیره اطلاعات <Check size={16} /></button></section><aside className="rd-profile-preview"><span className="rd-eyebrow">PUBLIC PROFILE PREVIEW</span><div className="rd-profile-avatar"><Bean size={32} /></div><h3>{profile.name || "نام رستری"}</h3><p>{profile.bio}</p><small>{profile.city} {profile.mobile_phone && "· " + profile.mobile_phone}</small><span className="rd-preview-tag">وضعیت رستری: {roasteryStatusLabel(profile.status)}</span></aside></div>}
        <footer className="rd-footer"><span>RINNA ROASTERY WORKSPACE</span><span>متصل به سرور RINNA · تغییرات در سرور ذخیره می‌شوند</span></footer>
      </div>
    </main>
    {showProduct && <div className="rd-modal-backdrop" role="presentation" onMouseDown={e => { if (e.target === e.currentTarget) setShowProduct(false); }}><form className="rd-modal" onSubmit={saveProduct}><div className="rd-modal-head"><div><span className="rd-eyebrow">PRODUCT CATALOG</span><h2>{editing ? "ویرایش محصول" : "افزودن محصول جدید"}</h2></div><button type="button" onClick={() => setShowProduct(false)} aria-label="بستن"><X /></button></div>
      <label>نام محصول<input autoFocus required value={productForm.name} onChange={e => setProductForm({ ...productForm, name: e.target.value })} placeholder="مثلاً اتیوپی گوجی" /></label>
      <label>کد محصول / SKU<input value={productForm.product_code} onChange={e => setProductForm({ ...productForm, product_code: e.target.value })} placeholder="مثلاً ET-GUJ-250" /></label>
      <div className="rd-form-grid">
        <label>نوع قهوه<div className="rd-choice-row">{([{ value: "single_origin", label: "تک‌خاستگاه" }, { value: "blend", label: "بلند" }, { value: "", label: "نامشخص" }] as const).map(x => <button type="button" key={x.value || "none"} className={productForm.origin_type === x.value ? "active" : ""} onClick={() => setProductForm({ ...productForm, origin_type: x.value })}>{x.label}</button>)}</div></label>
        <label>درجه رست<div className="rd-choice-row">{([{ value: "light", label: "روشن" }, { value: "medium", label: "متوسط" }, { value: "medium_dark", label: "متوسط رو به تیره" }, { value: "dark", label: "تیره" }, { value: "", label: "نامشخص" }] as const).map(x => <button type="button" key={x.value || "none"} className={productForm.roast_level === x.value ? "active" : ""} onClick={() => setProductForm({ ...productForm, roast_level: x.value })}>{x.label}</button>)}</div></label>
      </div>
      <label>نوع دانه / توضیح کوتاه<input value={productForm.coffee_type} onChange={e => setProductForm({ ...productForm, coffee_type: e.target.value })} placeholder="مثلاً عربیکا" /></label>
      <label>توضیحات<textarea rows={3} value={productForm.description} onChange={e => setProductForm({ ...productForm, description: e.target.value })} /></label>
      <label>وضعیت انتشار<div className="rd-choice-row"><button type="button" className={productForm.publication_status === "draft" ? "active" : ""} onClick={() => setProductForm({ ...productForm, publication_status: "draft" })}>پیش‌نویس</button><button type="button" className={productForm.publication_status === "published" ? "active" : ""} onClick={() => setProductForm({ ...productForm, publication_status: "published" })}>منتشرشده</button></div></label>
      {editing && <div className="rd-variant-list">
        <b>بسته‌های فروش این محصول</b>
        {editing.variants.map(variant => <div className="rd-variant-row" key={variant.id}>
          <span>{variant.quantity} {unitLabel(variant.unit)}</span>
          <input inputMode="numeric" value={variantEdits[variant.id]?.price ?? ""} onChange={e => setVariantEdits(current => ({ ...current, [variant.id]: { price: e.target.value.replace(/[^0-9]/g, ""), stock: current[variant.id]?.stock ?? String(variant.stock_quantity) } }))} placeholder="قیمت" />
          <input inputMode="numeric" value={variantEdits[variant.id]?.stock ?? ""} onChange={e => setVariantEdits(current => ({ ...current, [variant.id]: { price: current[variant.id]?.price ?? String(Number(variant.price)), stock: e.target.value.replace(/[^0-9]/g, "") } }))} placeholder="موجودی" />
          <button type="button" onClick={() => void saveVariant(editing.id, variant.id)} disabled={busy}>ذخیره</button>
          <button type="button" className="danger" onClick={() => void removeVariant(editing.id, variant.id)} disabled={busy}><Trash2 size={14} /></button>
        </div>)}
        {!editing.variants.length && <small>هنوز بسته‌ای برای این محصول ثبت نشده است.</small>}
      </div>}
      <div className="rd-form-grid">
        <label>{editing ? "افزودن بسته جدید · وزن (گرم)" : "وزن بسته (گرم)"}<input type="number" min="1" value={productForm.packageWeight} onChange={e => setProductForm({ ...productForm, packageWeight: e.target.value })} /></label>
        <label>{editing ? "قیمت بسته جدید (تومان)" : "قیمت (تومان)"}<input inputMode="numeric" value={productForm.packagePrice} onChange={e => setProductForm({ ...productForm, packagePrice: e.target.value.replace(/[^0-9]/g, "") })} placeholder="۶۴۰۰۰۰" /></label>
        <label>{editing ? "موجودی بسته جدید" : "موجودی اولیه"}<input inputMode="numeric" value={productForm.packageStock} onChange={e => setProductForm({ ...productForm, packageStock: e.target.value.replace(/[^0-9]/g, "") })} /></label>
      </div>
      <div className="rd-modal-actions"><button type="button" className="rd-secondary" onClick={() => setShowProduct(false)}>انصراف</button><button className="rd-primary" type="submit" disabled={busy}>ذخیره محصول <Check size={16} /></button></div>
    </form></div>}
  </div>;
}
