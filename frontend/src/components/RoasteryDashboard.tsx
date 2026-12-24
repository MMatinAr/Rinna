import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { Activity, BarChart3, Bean, Boxes, ChartNoAxesCombined, Check, ChevronLeft, CircleHelp, Coffee, LayoutDashboard, LogOut, Menu, MessageSquare, Package, Plus, Search, ShoppingBag, Store, Trash2, Truck, Users, X } from "lucide-react";
import RoasteryReports from "./RoasteryReports";
import RoasteryEmployees from "./RoasteryEmployees";
import "./RoasteryDashboard.css";
import { clearRoasteryAccess, hasRoasteryAccess } from "../services/authVerification";
import { backendLogout, cafeApiFetch, cafeApiGetAll, cafeApiJson, cafeApiMutation, cafeMediaUrl, clearBackendAuthSession, getBackendAuthSession, readApiError } from "../services/cafeApiClient";

type Variant = {
  id: number; catalog_item: number | null; catalog_item_name: string | null;
  quantity: number; unit: "gram" | "kilogram" | "milliliter" | "liter";
  display_quantity?: number | null; display_unit?: string;
  price: string | number; stock_quantity: number; is_active: boolean;
};
type Product = {
  id: number; name: string; product_code: string | null; coffee_type: string;
  roast_level: "" | "light" | "medium" | "medium_dark" | "dark";
  roasted_at: string | null; description: string; publication_status: "draft" | "published" | "archived";
  origin_type: "" | "single_origin" | "blend"; tasting_notes: string; brew_recommendation: string; origin: string;
  processing_method: string; image?: string | null; variants: Variant[];
  created_at: string; updated_at: string;
};
type OrderItem = { id: number; product_name: string; package_size: string; unit_price: string | number; quantity: number; total_price: string | number };
type Order = {
  id: number; order_number: string; recipient_name: string; recipient_phone: string;
  order_status: "registered" | "processing" | "shipped" | "delivered" | "cancelled";
  payment_status: "unpaid" | "paid" | "refunded";
  payment_method: "cash-on-delivery" | "online";
  shipping_method_name?: string; shipping_method_type?: string;
  subtotal: string | number; total_price: string | number; shipping_cost: string | number;
  city: string; created_at: string; items: OrderItem[];
};
type Review = {
  id: number; product_id: number; product_name: string; author: string; rating: number;
  comment: string; status: "pending" | "approved" | "rejected"; reply: string;
  replied_at: string | null; created_at: string; updated_at: string;
};
type Movement = {
  id: number; variant: number; product_name: string; package_size: string;
  movement_type: "opening" | "adjustment" | "sale" | "cancel_return";
  quantity_delta: number; stock_after: number; order: number | null;
  reference: string; note: string; created_by_name: string; created_at: string;
};
type ShippingMethod = {
  id: number; name: string; method_type: "courier" | "post" | "pickup";
  description: string; shipping_cost: string | number; estimated_delivery: string; is_active: boolean;
};
type ShippingForm = {
  name: string; method_type: "courier" | "post" | "pickup";
  description: string; shipping_cost: string; estimated_delivery: string; is_active: boolean;
};
type Profile = {
  id: number; name: string; slug: string; city: string; province: string;
  address_text: string; landline_phone: string; mobile_phone: string; bio: string;
  instagram_url: string; website_url: string;
  status: "pending" | "active" | "rejected" | "suspended"; avatar?: string | null;
};
type VariantDraft = { quantity: string; unit: Variant["unit"]; price: string; stock: string; is_active: boolean };
type PackageDraft = VariantDraft & { key: number };
type ProductForm = {
  name: string; product_code: string; origin_type: Product["origin_type"]; roast_level: Product["roast_level"];
  coffee_type: string; roasted_at: string; origin: string; processing_method: string; tasting_notes: string; brew_recommendation: string;
  description: string; publication_status: "draft" | "published";
  image: File | null; imagePreview: string; packages: PackageDraft[];
};

const money = (value: number) => new Intl.NumberFormat("fa-IR").format(value) + " تومان";
const unitLabel = (unit: string) => unit === "gram" ? "گرم" : unit === "kilogram" ? "کیلوگرم" : unit === "milliliter" ? "میلی‌لیتر" : "لیتر";
const originLabel = (value: string) => value === "blend" ? "بلند" : value === "single_origin" ? "تک‌خاستگاه" : "نامشخص";
const roastLabel = (value: string) => value === "light" ? "روشن" : value === "medium" ? "متوسط" : value === "medium_dark" ? "متوسط رو به تیره" : value === "dark" ? "تیره" : "نامشخص";
const coffeeTypeLabel = (value: string) => value === "arabica" ? "عربیکا" : value === "robusta" ? "روبوستا" : value === "blend" ? "ترکیبی" : "نامشخص";
const publicationLabel = (value: string) => value === "published" ? "منتشرشده" : value === "archived" ? "بایگانی" : "پیش‌نویس";
const orderStatusLabel = (value: string) => value === "registered" ? "ثبت‌شده" : value === "processing" ? "در حال آماده‌سازی" : value === "shipped" ? "ارسال‌شده" : value === "delivered" ? "تحویل‌شده" : "لغوشده";
const roasteryStatusLabel = (value: string) => value === "active" ? "تأییدشده" : value === "pending" ? "در انتظار تأیید" : value === "rejected" ? "ردشده" : "معلق";
const orderActions = (status: Order["order_status"]): { to: Order["order_status"]; label: string }[] =>
  status === "registered" ? [{ to: "processing", label: "شروع آماده‌سازی" }, { to: "cancelled", label: "لغو" }]
    : status === "processing" ? [{ to: "shipped", label: "ارسال شد" }, { to: "cancelled", label: "لغو" }]
      : status === "shipped" ? [{ to: "delivered", label: "تحویل شد" }] : [];
const paymentStatusLabel = (value: string) => value === "paid" ? "پرداخت‌شده" : value === "refunded" ? "بازپرداخت‌شده" : "پرداخت‌نشده";
const paymentMethodLabel = (value: string) => value === "online" ? "پرداخت آنلاین" : "پرداخت در محل";
const reviewStatusLabel = (value: string) => value === "approved" ? "تأییدشده" : value === "rejected" ? "ردشده" : "در انتظار تأیید";
const movementTypeLabel = (value: string) => value === "opening" ? "موجودی اولیه" : value === "adjustment" ? "اصلاح موجودی" : value === "sale" ? "فروش سفارش" : value === "cancel_return" ? "برگشت لغو سفارش" : value;
const shippingTypeLabel = (value: string) => value === "post" ? "پست" : value === "pickup" ? "تحویل حضوری" : "پیک";
const toEnglishDigits = (value: string) => value
  .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
  .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));
const variantPackageLabel = (variant: Variant) =>
  variant.display_quantity && variant.display_unit
    ? `${variant.display_quantity} ${unitLabel(variant.display_unit)}`
    : `${variant.quantity} ${unitLabel(variant.unit)}`;
const unitOptions: { value: Variant["unit"]; label: string }[] = [
  { value: "gram", label: "گرم" }, { value: "kilogram", label: "کیلوگرم" },
  { value: "milliliter", label: "میلی‌لیتر" }, { value: "liter", label: "لیتر" }
];
const unitFamily = (unit: string) => unit === "gram" || unit === "kilogram" ? "weight" : "volume";
const newPackage = (): PackageDraft => ({ key: Date.now() + Math.random(), quantity: "250", unit: "gram", price: "", stock: "0", is_active: true });
const variantDraft = (variant: Variant): VariantDraft => ({
  quantity: String(variant.display_quantity || variant.quantity),
  unit: ((variant.display_unit || variant.unit) as Variant["unit"]),
  price: String(Number(variant.price)), stock: String(variant.stock_quantity), is_active: variant.is_active
});
const defaultProductForm = (): ProductForm => ({
  name: "", product_code: "", origin_type: "blend", roast_level: "medium", coffee_type: "", roasted_at: "", origin: "",
  processing_method: "", tasting_notes: "", brew_recommendation: "", description: "", publication_status: "draft",
  image: null, imagePreview: "", packages: [newPackage()]
});
const defaultShippingForm = (): ShippingForm => ({ name: "", method_type: "courier", description: "", shipping_cost: "0", estimated_delivery: "", is_active: true });
const nav = [{ id: "overview", label: "داشبورد", icon: LayoutDashboard }, { id: "products", label: "محصولات", icon: Coffee }, { id: "inventory", label: "انبار و موجودی", icon: Boxes }, { id: "orders", label: "سفارش‌ها", icon: ShoppingBag }, { id: "reports", label: "گزارش‌ها", icon: BarChart3 }, { id: "reviews", label: "نظرات", icon: MessageSquare }, { id: "shipping", label: "روش‌های ارسال", icon: Truck }, { id: "employees", label: "کارکنان", icon: Users }, { id: "profile", label: "پروفایل رستری", icon: Store }];

export default function RoasteryDashboard() {
  const [tab, setTab] = useState("overview"), [mobileNav, setMobileNav] = useState(false), [accessReady, setAccessReady] = useState(false), [accessError, setAccessError] = useState("");
  const [products, setProducts] = useState<Product[]>([]), [orders, setOrders] = useState<Order[]>([]);
  const [reviews, setReviews] = useState<Review[]>([]), [movements, setMovements] = useState<Movement[]>([]), [shippingMethods, setShippingMethods] = useState<ShippingMethod[]>([]);
  const [profile, setProfile] = useState<Profile>({ id: 0, name: "", slug: "", city: "", province: "", address_text: "", landline_phone: "", mobile_phone: "", bio: "", instagram_url: "", website_url: "", status: "pending" });
  const [busy, setBusy] = useState(false);
  const [query, setQuery] = useState(""), [showProduct, setShowProduct] = useState(false), [editing, setEditing] = useState<Product | null>(null);
  const [productForm, setProductForm] = useState<ProductForm>(defaultProductForm);
  const [variantEdits, setVariantEdits] = useState<Record<number, VariantDraft>>({});
  const [formError, setFormError] = useState("");
  const [stockEdit, setStockEdit] = useState<{ productId: number; variantId: number; delta: string; note: string } | null>(null), [notice, setNotice] = useState("");
  const [reviewFilter, setReviewFilter] = useState<"all" | "pending" | "approved" | "rejected">("all");
  const [replyingId, setReplyingId] = useState<number | null>(null), [replyDraft, setReplyDraft] = useState("");
  const [showShipping, setShowShipping] = useState(false), [editingShipping, setEditingShipping] = useState<ShippingMethod | null>(null), [shippingForm, setShippingForm] = useState<ShippingForm>(defaultShippingForm);

  useEffect(() => {
    let active = true;
    (async () => {
      if (!getBackendAuthSession() || !hasRoasteryAccess()) { window.location.replace("/login?next=%2Froastery"); return; }
      try {
        const me = await cafeApiJson<Profile>("/roastery/me/");
        const [productRows, orderRows, reviewRows, shippingRows, movementRows] = await Promise.all([
          cafeApiGetAll<Product>("/roastery/products/"),
          cafeApiGetAll<Order>("/roastery/orders/"),
          cafeApiGetAll<Review>("/roastery/reviews/"),
          cafeApiGetAll<ShippingMethod>("/roastery/shipping-methods/"),
          cafeApiGetAll<Movement>("/roastery/inventory/movements/")
        ]);
        if (!active) return;
        setProfile({ ...me, instagram_url: me.instagram_url || "", website_url: me.website_url || "" }); setProducts(productRows); setOrders(orderRows); setReviews(reviewRows); setShippingMethods(shippingRows); setMovements(movementRows); setAccessReady(true);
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
  const reloadMovements = async () => {
    const rows = await cafeApiGetAll<Movement>("/roastery/inventory/movements/");
    setMovements(rows);
    return rows;
  };
  const reloadShipping = async () => {
    const rows = await cafeApiGetAll<ShippingMethod>("/roastery/shipping-methods/");
    setShippingMethods(rows);
    return rows;
  };

  const lowStock = useMemo(() => products.flatMap(product => product.variants.filter(variant => variant.is_active && variant.stock_quantity <= 5).map(variant => ({ product, variant }))), [products]);
  const visibleProducts = useMemo(() => products.filter(p => (`${p.name} ${p.product_code || ""}`).toLowerCase().includes(query.toLowerCase())), [products, query]);
  const visibleReviews = useMemo(() => reviews.filter(review => reviewFilter === "all" || review.status === reviewFilter), [reviews, reviewFilter]);
  const openOrders = orders.filter(order => order.order_status !== "delivered" && order.order_status !== "cancelled");
  const totalSales = orders.filter(order => order.order_status !== "cancelled").reduce((sum, order) => sum + Number(order.total_price || 0), 0);

  const openNew = () => { setEditing(null); setProductForm(defaultProductForm()); setVariantEdits({}); setFormError(""); setShowProduct(true); };
  const closeProduct = () => { setShowProduct(false); setFormError(""); };
  const openEdit = (product: Product) => {
    setEditing(product);
    setProductForm({
      name: product.name, product_code: product.product_code || "", origin_type: product.origin_type || "", roast_level: product.roast_level || "",
      coffee_type: product.coffee_type || "", roasted_at: product.roasted_at || "", origin: product.origin || "",
      processing_method: product.processing_method || "", tasting_notes: product.tasting_notes || "", brew_recommendation: product.brew_recommendation || "",
      description: product.description || "", publication_status: product.publication_status === "published" ? "published" : "draft",
      image: null, imagePreview: "", packages: []
    });
    const edits: Record<number, VariantDraft> = {};
    product.variants.forEach(variant => { edits[variant.id] = variantDraft(variant); });
    setVariantEdits(edits);
    setFormError("");
    setShowProduct(true);
  };

  const pickProductImage = (file: File | null) => {
    if (!file) { setProductForm(current => ({ ...current, image: null, imagePreview: "" })); return; }
    const reader = new FileReader();
    reader.onload = () => setProductForm(current => ({ ...current, image: file, imagePreview: typeof reader.result === "string" ? reader.result : "" }));
    reader.readAsDataURL(file);
  };

  const saveProduct = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    setFormError("");
    const name = productForm.name.trim();
    if (!name) { setFormError("نام محصول را وارد کن."); return; }
    const today = new Date().toISOString().slice(0, 10);
    if (productForm.roasted_at && productForm.roasted_at > today) { setFormError("تاریخ رست نمی‌تواند بعد از امروز باشد."); return; }
    const packagePayloads: { quantity: number; unit: Variant["unit"]; price: number; stock_quantity: number; is_active: boolean }[] = [];
    let family = editing?.variants.length ? unitFamily(editing.variants[0].unit) : "";
    for (const pkg of productForm.packages) {
      const quantity = Number(toEnglishDigits(pkg.quantity));
      const price = Number(toEnglishDigits(pkg.price));
      const stock = Number(toEnglishDigits(pkg.stock || "0"));
      if (!Number.isInteger(quantity) || quantity < 1) { setFormError("مقدار هر بسته باید عدد صحیح و بزرگ‌تر از صفر باشد."); return; }
      if (pkg.price.trim() === "" || !Number.isFinite(price) || price < 0) { setFormError("قیمت هر بسته را معتبر و نامنفی وارد کن."); return; }
      if (!Number.isInteger(stock) || stock < 0) { setFormError("موجودی هر بسته باید عدد صحیح و نامنفی باشد."); return; }
      const pkgFamily = unitFamily(pkg.unit);
      if (family && family !== pkgFamily) { setFormError("همه بسته‌های یک محصول باید هم‌جنس باشند: گرم/کیلوگرم یا میلی‌لیتر/لیتر."); return; }
      family = pkgFamily;
      packagePayloads.push({ quantity, unit: pkg.unit, price, stock_quantity: stock, is_active: pkg.is_active });
    }
    setBusy(true); setNotice("");
    try {
      // Product, image and packages go in one request so the server saves
      // all of them or none of them; a failure keeps the modal open.
      const form = new FormData();
      form.append("name", name);
      form.append("product_code", productForm.product_code.trim());
      form.append("origin_type", productForm.origin_type);
      form.append("roast_level", productForm.roast_level);
      form.append("coffee_type", productForm.coffee_type);
      form.append("roasted_at", productForm.roasted_at);
      form.append("origin", productForm.origin.trim());
      form.append("processing_method", productForm.processing_method.trim());
      form.append("tasting_notes", productForm.tasting_notes.trim());
      form.append("brew_recommendation", productForm.brew_recommendation.trim());
      form.append("description", productForm.description.trim());
      form.append("publication_status", productForm.publication_status);
      if (productForm.image) form.append("image", productForm.image, productForm.image.name || "product-image");
      form.append("variants", JSON.stringify(packagePayloads));
      const response = await cafeApiFetch(editing ? `/roastery/products/${editing.id}/` : "/roastery/products/", { method: editing ? "PATCH" : "POST", body: form });
      if (!response.ok) throw new Error(await readApiError(response, editing ? "ویرایش محصول ناموفق بود." : "ثبت محصول ناموفق بود."));
      await reloadProducts();
      setShowProduct(false);
      setNotice(editing ? "محصول ذخیره شد." : "محصول جدید ثبت شد.");
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "ثبت محصول ناموفق بود.");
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
    const quantity = Number(toEnglishDigits(draft.quantity));
    const price = Number(toEnglishDigits(draft.price));
    const stock = Number(toEnglishDigits(draft.stock));
    if (!Number.isInteger(quantity) || quantity < 1) { setNotice("مقدار بسته باید عدد صحیح و بزرگ‌تر از صفر باشد."); return; }
    if (draft.price.trim() === "" || !Number.isFinite(price) || price < 0) { setNotice("قیمت بسته را معتبر و نامنفی وارد کن."); return; }
    if (!Number.isInteger(stock) || stock < 0) { setNotice("موجودی بسته را عدد صحیح و نامنفی وارد کن."); return; }
    setBusy(true); setNotice("");
    try {
      await cafeApiMutation(`/roastery/products/${productId}/variants/${variantId}/`, "PATCH", {
        quantity, unit: draft.unit, price, stock_quantity: stock, is_active: draft.is_active
      }, "ذخیره بسته فروش ناموفق بود.");
      const rows = await reloadProducts();
      const fresh = rows.find(row => row.id === productId) || null;
      if (fresh) {
        setEditing(fresh);
        const edits: Record<number, VariantDraft> = {};
        fresh.variants.forEach(variant => { edits[variant.id] = variantDraft(variant); });
        setVariantEdits(edits);
      }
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
    const delta = Number(toEnglishDigits(stockEdit.delta).replace(/\s/g, ""));
    if (!Number.isInteger(delta) || delta === 0) { setNotice("مقدار اصلاح باید عدد صحیح و غیرصفر باشد؛ مثبت برای افزایش و منفی برای کاهش."); return; }
    if (delta < 0 && !stockEdit.note.trim()) { setNotice("برای کاهش موجودی، دلیل اصلاح را وارد کن."); return; }
    setBusy(true); setNotice("");
    try {
      await cafeApiMutation(`/roastery/inventory/${stockEdit.variantId}/adjustments/`, "POST", { delta, note: stockEdit.note.trim() }, "اصلاح موجودی ناموفق بود.");
      await Promise.all([reloadProducts(), reloadMovements()]);
      setStockEdit(null);
      setNotice("موجودی انبار اصلاح و در گردش ثبت شد.");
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

  const changePaymentStatus = async (order: Order, paymentStatus: Order["payment_status"]) => {
    if (paymentStatus === "refunded" && !window.confirm(`بازپرداخت سفارش ${order.order_number} ثبت شود؟`)) return;
    setBusy(true); setNotice("");
    try {
      const updated = await cafeApiMutation<Order>(`/roastery/orders/${order.id}/payment/`, "POST", { payment_status: paymentStatus }, "تغییر وضعیت پرداخت سفارش ناموفق بود.");
      setOrders(current => current.map(row => row.id === order.id ? updated : row));
      setNotice(`وضعیت پرداخت سفارش ${order.order_number} به «${paymentStatusLabel(updated.payment_status)}» تغییر کرد.`);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "تغییر وضعیت پرداخت سفارش ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const moderateReview = async (review: Review, action: "approve" | "reject") => {
    setBusy(true); setNotice("");
    try {
      const updated = await cafeApiMutation<Review>(`/roastery/reviews/${review.id}/${action}/`, "POST", {}, "بررسی نظر ناموفق بود.");
      setReviews(current => current.map(row => row.id === review.id ? updated : row));
      setNotice(action === "approve" ? "نظر تأیید شد و در صفحه محصول نمایش داده می‌شود." : "نظر رد شد.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "بررسی نظر ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const submitReply = async (review: Review) => {
    const reply = replyDraft.trim();
    if (!reply) { setNotice("متن پاسخ را وارد کن."); return; }
    setBusy(true); setNotice("");
    try {
      const updated = await cafeApiMutation<Review>(`/roastery/reviews/${review.id}/reply/`, "POST", { reply }, "ثبت پاسخ به نظر ناموفق بود.");
      setReviews(current => current.map(row => row.id === review.id ? updated : row));
      setReplyingId(null); setReplyDraft("");
      setNotice("پاسخ به نظر ثبت شد.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "ثبت پاسخ به نظر ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const openNewShipping = () => { setEditingShipping(null); setShippingForm(defaultShippingForm()); setShowShipping(true); };
  const openEditShipping = (method: ShippingMethod) => {
    setEditingShipping(method);
    setShippingForm({
      name: method.name, method_type: method.method_type, description: method.description || "",
      shipping_cost: String(Number(method.shipping_cost)), estimated_delivery: method.estimated_delivery || "", is_active: method.is_active
    });
    setShowShipping(true);
  };
  const saveShipping = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    const name = shippingForm.name.trim();
    if (!name) { setNotice("نام روش ارسال را وارد کن."); return; }
    const isPickup = shippingForm.method_type === "pickup";
    const cost = isPickup ? 0 : Number(toEnglishDigits(shippingForm.shipping_cost));
    if (!isPickup && (!Number.isFinite(cost) || cost < 0)) { setNotice("هزینه ارسال را معتبر و نامنفی وارد کن."); return; }
    setBusy(true); setNotice("");
    try {
      const payload = {
        name, method_type: shippingForm.method_type, description: shippingForm.description.trim(),
        shipping_cost: cost, estimated_delivery: shippingForm.estimated_delivery.trim(), is_active: shippingForm.is_active
      };
      if (editingShipping) await cafeApiMutation(`/roastery/shipping-methods/${editingShipping.id}/`, "PATCH", payload, "ویرایش روش ارسال ناموفق بود.");
      else await cafeApiMutation("/roastery/shipping-methods/", "POST", payload, "ثبت روش ارسال ناموفق بود.");
      await reloadShipping();
      setShowShipping(false);
      setNotice(editingShipping ? "روش ارسال ذخیره شد." : "روش ارسال جدید ثبت شد.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "ثبت روش ارسال ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };
  const removeShipping = async (method: ShippingMethod) => {
    if (!window.confirm(`روش ارسال «${method.name}» حذف شود؟`)) return;
    setBusy(true); setNotice("");
    try {
      await cafeApiMutation(`/roastery/shipping-methods/${method.id}/`, "DELETE", undefined, "حذف روش ارسال ناموفق بود.");
      await reloadShipping();
      setNotice("روش ارسال حذف شد.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "حذف روش ارسال ناموفق بود.");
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
        landline_phone: profile.landline_phone.trim(), mobile_phone: profile.mobile_phone.trim(), bio: profile.bio.trim(),
        instagram_url: profile.instagram_url.trim(), website_url: profile.website_url.trim()
      }, "ذخیره پروفایل ناموفق بود.");
      setProfile({ ...updated, instagram_url: updated.instagram_url || "", website_url: updated.website_url || "" });
      setNotice("پروفایل رستری ذخیره شد.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "ذخیره پروفایل ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const logout = async () => { await backendLogout(); clearRoasteryAccess(); window.location.href = "/login?next=%2Froastery"; };

  if (accessError) return <div className="rd-app" dir="rtl"><main className="rd-main"><div className="rd-content"><div className="rd-empty"><ShoppingBag size={30} /><b>دسترسی به پنل رستری ممکن نشد.</b><p>{accessError}</p><button className="rd-primary" onClick={() => { clearBackendAuthSession(); clearRoasteryAccess(); window.location.href = "/login?next=%2Froastery"; }}>بازگشت به ورود</button></div></div></main></div>;
  if (!accessReady) return null;

  const pendingVariantCount = (product: Product) => product.variants.length;

  return <div className="rd-app" dir="rtl">
    <aside className={mobileNav ? "rd-sidebar is-open" : "rd-sidebar"}><div className="rd-brand"><span className="rd-brand-mark"><Bean size={23} /></span><span><b>RINNA</b><small>ROASTERY WORKSPACE</small></span><button className="rd-close-nav" onClick={() => setMobileNav(false)} aria-label="بستن منو"><X size={18} /></button></div><div className="rd-workspace-label">فضای کاری</div><nav>{nav.map(item => { const Icon = item.icon; return <button key={item.id} className={tab === item.id ? "active" : ""} onClick={() => { setTab(item.id); setMobileNav(false); }}><Icon size={18} />{item.label}{tab === item.id && <ChevronLeft size={16} />}</button>; })}</nav><div className="rd-sidebar-bottom"><div className="rd-help"><CircleHelp size={18} /><span><b>راهنمای پنل</b><small>پنل متصل به سرور</small></span></div><div className="rd-user"><div className="rd-avatar">R</div><span><b>{profile.name || "مدیر رستری"}</b><small>{roasteryStatusLabel(profile.status)}</small></span><button className="rd-logout" title="خروج" aria-label="خروج از پنل" onClick={() => void logout()}><LogOut size={17} /></button></div></div></aside>
    {mobileNav && <button className="rd-backdrop" onClick={() => setMobileNav(false)} aria-label="بستن منو" />}
    <main className="rd-main"><header className="rd-topbar"><button className="rd-menu-button" onClick={() => setMobileNav(true)} aria-label="باز کردن منو"><Menu /></button><div className="rd-breadcrumb">پنل رستری <ChevronLeft size={14} /><b>{nav.find(x => x.id === tab)?.label}</b></div><div className="rd-top-actions"><span className="rd-live-dot" />متصل به سرور <div className="rd-top-avatar">R</div></div></header>
      <div className="rd-content">
        <div className="rd-page-heading"><div><span className="rd-eyebrow">ROASTERY MANAGEMENT</span><h1>{tab === "overview" ? "نمای کلی رستری" : nav.find(x => x.id === tab)?.label}</h1><p>{tab === "overview" ? "وضعیت محصولات، موجودی و سفارش‌های کسب‌وکارت را یک‌جا ببین." : "اطلاعات از سرور RINNA خوانده و همان‌جا ذخیره می‌شود."}</p></div>{tab === "products" && <button className="rd-primary" onClick={openNew}><Plus size={17} /> محصول جدید</button>}{tab === "shipping" && <button className="rd-primary" onClick={openNewShipping}><Plus size={17} /> روش ارسال جدید</button>}</div>
        {notice && <div className="rd-notice"><Check size={17} />{notice}<button onClick={() => setNotice("")} aria-label="بستن"><X size={15} /></button></div>}
        {tab === "overview" && <><div className="rd-welcome"><div><span>خوش آمدی، مدیر رستری</span><h2>{profile.name || "رستری من"}</h2><p>برای شروع، کاتالوگ و موجودی بسته‌هایت را به‌روز نگه دار.</p></div><div className="rd-welcome-icon"><Coffee size={40} /></div></div><div className="rd-kpis"><article><span className="rd-kpi-icon"><Package /></span><small>کل محصولات</small><strong>{products.length.toLocaleString("fa-IR")}</strong><em>{products.filter(p => p.publication_status === "published").length.toLocaleString("fa-IR")} محصول منتشرشده</em></article><article><span className="rd-kpi-icon"><Boxes /></span><small>بسته‌های کم‌موجودی</small><strong>{lowStock.length.toLocaleString("fa-IR")}</strong><em>موجودی ۵ یا کمتر</em></article><article><span className="rd-kpi-icon"><ShoppingBag /></span><small>سفارش‌های باز</small><strong>{openOrders.length.toLocaleString("fa-IR")}</strong><em>سفارش‌های ثبت‌شده در سرور</em></article><article><span className="rd-kpi-icon"><ChartNoAxesCombined /></span><small>فروش ثبت‌شده</small><strong>{money(totalSales)}</strong><em>مجموع سفارش‌های لغونشده</em></article></div><div className="rd-overview-grid"><section className="rd-card"><div className="rd-card-heading"><div><h3>هشدار موجودی</h3><p>بسته‌هایی که موجودی آن‌ها کم است</p></div><button onClick={() => setTab("inventory")}>مدیریت انبار <ChevronLeft size={15} /></button></div>{lowStock.length ? lowStock.map(({ product, variant }) => <div className="rd-stock-alert" key={`${product.id}-${variant.id}`}><span className="rd-alert-mark"><Activity size={17} /></span><div><b>{product.name}</b><small>{variantPackageLabel(variant)} موجود · {money(Number(variant.price))}</small></div><span>نیاز به تأمین</span></div>) : <div className="rd-empty-inline"><Check />موجودی همه بسته‌ها مناسب است.</div>}</section><section className="rd-card"><div className="rd-card-heading"><div><h3>محصولات اخیر</h3><p>آخرین تغییرات کاتالوگ</p></div><button onClick={() => setTab("products")}>همه محصولات <ChevronLeft size={15} /></button></div>{products.slice(0, 4).map(p => <div className="rd-product-line" key={p.id}><div className="rd-product-icon"><Coffee size={17} /></div><span><b>{p.name}</b><small>{p.product_code || "بدون کد"} · {p.variants.length} بسته</small></span><strong>{p.variants[0] ? money(Number(p.variants[0].price)) : "—"}</strong></div>)}{!products.length && <div className="rd-empty-inline"><Check />هنوز محصولی ثبت نشده است.</div>}</section></div></>}

        {tab === "products" && <section className="rd-card"><div className="rd-card-heading"><div><h3>کاتالوگ محصولات</h3><p>محصولات قابل عرضه، پیش‌نویس‌ها و بسته‌های فروش</p></div><label className="rd-search"><Search size={16} /><input value={query} onChange={e => setQuery(e.target.value)} placeholder="جست‌وجوی نام یا کد محصول" /></label></div><div className="rd-table-wrap"><table className="rd-table"><thead><tr><th>محصول</th><th>تصویر</th><th>نوع</th><th>نوع دانه</th><th>رست</th><th>تاریخ رست</th><th>خاستگاه / فرآوری</th><th>نُت‌ها و دم‌آوری</th><th>بسته‌ها</th><th>قیمت پایه</th><th>وضعیت</th><th>عملیات</th></tr></thead><tbody>{visibleProducts.map(p => <tr key={p.id}><td><b>{p.name}</b><small>{p.product_code || "—"}</small>{p.description && <small className="rd-cell-description">{p.description}</small>}</td><td>{p.image ? <img className="rd-thumb" src={cafeMediaUrl(p.image)} alt={p.name} /> : "—"}</td><td>{originLabel(p.origin_type)}</td><td>{coffeeTypeLabel(p.coffee_type)}</td><td>{roastLabel(p.roast_level)}</td><td>{p.roasted_at ? new Date(p.roasted_at).toLocaleDateString("fa-IR") : "—"}</td><td><b>{p.origin || "—"}</b><small>{p.processing_method || "—"}</small></td><td className="rd-cell-notes"><b>{p.tasting_notes || "—"}</b><small>{p.brew_recommendation || "—"}</small></td><td>{pendingVariantCount(p) ? p.variants.map(v => variantPackageLabel(v)).join(" · ") : "بدون بسته"}</td><td>{p.variants[0] ? money(Number(p.variants[0].price)) : "—"}</td><td><span className={p.publication_status === "published" ? "rd-status active" : "rd-status draft"}>{publicationLabel(p.publication_status)}</span></td><td><div className="rd-row-actions"><button onClick={() => openEdit(p)} disabled={busy}>ویرایش</button><button className="danger" onClick={() => void removeProduct(p)} disabled={busy || p.publication_status === "archived"}><Trash2 size={15} /></button></div></td></tr>)}</tbody></table>{!visibleProducts.length && <div className="rd-empty">محصولی با این مشخصات پیدا نشد.</div>}</div></section>}

        {tab === "inventory" && <>
          <div className="rd-section-note"><Boxes size={19} /><span><b>موجودی بسته‌های فروش</b><small>موجودی هر بسته از سرور خوانده می‌شود؛ هر اصلاح با مقدار افزایش/کاهش و دلیل ثبت می‌شود و در گردش انبار می‌ماند.</small></span></div>
          <section className="rd-card">
            <div className="rd-card-heading"><div><h3>موجودی بسته‌ها</h3><p>موجودی فعلی هر بسته فروش</p></div></div>
            {products.flatMap(product => product.variants.map(variant => <div className="rd-inventory-row" key={`${product.id}-${variant.id}`}>
              <div><b>{product.name}</b><small>{variantPackageLabel(variant)} · {money(Number(variant.price))}{!variant.is_active && " · غیرفعال"}</small></div>
              <div className="rd-stock-meter"><span><b>{variant.stock_quantity}</b> عدد</span></div>
              <span className={variant.stock_quantity <= 5 ? "rd-status low" : "rd-status active"}>{variant.stock_quantity <= 5 ? "کمبود" : "مناسب"}</span>
              <div className="rd-stock-edit">
                {stockEdit?.productId === product.id && stockEdit?.variantId === variant.id
                  ? <>
                    <input inputMode="numeric" value={stockEdit.delta} onChange={e => setStockEdit({ ...stockEdit, delta: e.target.value.replace(/[^0-9-]/g, "").replace(/(?!^)-/g, "") })} placeholder="مثلاً 10 یا 3-" title="مقدار مثبت برای افزایش و منفی برای کاهش" />
                    <input value={stockEdit.note} onChange={e => setStockEdit({ ...stockEdit, note: e.target.value })} placeholder="دلیل اصلاح" />
                    <button onClick={() => void saveStockEdit()} disabled={busy}>ثبت</button>
                    <button onClick={() => setStockEdit(null)}><X size={15} /></button>
                  </>
                  : <button onClick={() => setStockEdit({ productId: product.id, variantId: variant.id, delta: "", note: "" })}>اصلاح موجودی</button>}
              </div>
            </div>))}
            {!products.some(product => product.variants.length) && <div className="rd-empty">هنوز بسته فروشی ثبت نشده است.</div>}
          </section>
          <section className="rd-card" style={{ marginTop: 16 }}>
            <div className="rd-card-heading"><div><h3>گردش موجودی انبار</h3><p>ثبت تغییرات موجودی بسته‌ها: فروش، برگشت لغو سفارش و اصلاح دستی</p></div></div>
            {movements.length ? <div className="rd-table-wrap"><table className="rd-table">
              <thead><tr><th>بسته</th><th>نوع</th><th>تغییر</th><th>موجودی پس از تغییر</th><th>مرجع / توضیح</th><th>کاربر</th><th>تاریخ</th></tr></thead>
              <tbody>{movements.slice(0, 40).map(row => <tr key={row.id}>
                <td><b>{row.product_name}</b><small>{row.package_size}</small></td>
                <td>{movementTypeLabel(row.movement_type)}</td>
                <td><b className={row.quantity_delta < 0 ? "rd-delta-down" : "rd-delta-up"}>{row.quantity_delta > 0 ? "+" : ""}{row.quantity_delta.toLocaleString("fa-IR")}</b></td>
                <td>{row.stock_after.toLocaleString("fa-IR")}</td>
                <td>{row.reference || "—"}{row.note ? " · " + row.note : ""}</td>
                <td>{row.created_by_name || "سیستم"}</td>
                <td><small>{new Date(row.created_at).toLocaleString("fa-IR")}</small></td>
              </tr>)}</tbody>
            </table></div> : <div className="rd-empty">هنوز گردشی در انبار ثبت نشده است.</div>}
          </section>
        </>}

        {tab === "orders" && <section className="rd-card">
          <div className="rd-card-heading"><div><h3>سفارش‌های عمده</h3><p>پیگیری سفارش‌های دریافتی از بازار RINNA</p></div></div>
          {orders.length ? orders.map(order => <div className="rd-order-row" key={order.id}>
            <div>
              <b>{order.order_number} · {order.recipient_name || "مشتری"}</b>
              <small>{order.items.map(item => `${item.product_name} (${item.package_size}) ×${item.quantity}`).join("، ") || "بدون قلم"}</small>
              <small>پرداخت: {paymentMethodLabel(order.payment_method)} · {paymentStatusLabel(order.payment_status)}{order.shipping_method_name ? " · تحویل: " + order.shipping_method_name + (order.shipping_method_type === "pickup" ? " (حضوری)" : "") : ""}</small>
            </div>
            <strong>{money(Number(order.total_price))}</strong>
            <span className={order.order_status === "cancelled" ? "rd-status low" : "rd-status draft"}>{orderStatusLabel(order.order_status)}</span>
            <span className={order.payment_status === "paid" ? "rd-status active" : order.payment_status === "refunded" ? "rd-status low" : "rd-status draft"}>{paymentStatusLabel(order.payment_status)}</span>
            <div className="rd-row-actions">
              {orderActions(order.order_status).map(action => <button key={action.to} onClick={() => void changeOrderStatus(order, action.to)} disabled={busy}>{action.label}</button>)}
              {order.payment_status === "unpaid" && <button onClick={() => void changePaymentStatus(order, "paid")} disabled={busy}>ثبت پرداخت</button>}
              {order.payment_status === "paid" && <button onClick={() => void changePaymentStatus(order, "refunded")} disabled={busy}>ثبت بازپرداخت</button>}
            </div>
          </div>) : <div className="rd-empty"><ShoppingBag size={30} /><b>هنوز سفارشی ثبت نشده است.</b><p>سفارش‌های عمده ثبت‌شده در بازار RINNA در این بخش نمایش داده می‌شوند.</p></div>}
        </section>}

        {tab === "reports" && <RoasteryReports />}

        {tab === "employees" && <RoasteryEmployees />}

        {tab === "reviews" && <section className="rd-card">
          <div className="rd-card-heading">
            <div><h3>نظرات محصولات</h3><p>نظرهای ثبت‌شده خریداران را بررسی، تأیید یا رد کن و در صورت نیاز پاسخ بده.</p></div>
            <label className="rd-search"><Search size={16} /><select value={reviewFilter} onChange={e => setReviewFilter(e.target.value as typeof reviewFilter)}>
              <option value="all">همه نظرها</option>
              <option value="pending">در انتظار تأیید</option>
              <option value="approved">تأییدشده</option>
              <option value="rejected">ردشده</option>
            </select></label>
          </div>
          {visibleReviews.length ? visibleReviews.map(review => <div className="rd-review-row" key={review.id}>
            <div className="rd-review-head">
              <div>
                <b>{review.product_name} · {review.author}</b>
                <small>امتیاز {review.rating.toLocaleString("fa-IR")} از ۵ · {new Date(review.created_at).toLocaleDateString("fa-IR")}</small>
              </div>
              <span className={review.status === "approved" ? "rd-status active" : review.status === "rejected" ? "rd-status low" : "rd-status draft"}>{reviewStatusLabel(review.status)}</span>
            </div>
            {review.comment ? <p>{review.comment}</p> : <p className="rd-muted">بدون توضیح</p>}
            {review.reply && replyingId !== review.id && <div className="rd-review-reply"><b>پاسخ رستری</b><p>{review.reply}</p></div>}
            {replyingId === review.id
              ? <div className="rd-review-reply-form">
                <textarea rows={2} value={replyDraft} onChange={e => setReplyDraft(e.target.value)} placeholder="متن پاسخ به این نظر" />
                <div className="rd-row-actions"><button onClick={() => void submitReply(review)} disabled={busy}>ثبت پاسخ</button><button onClick={() => { setReplyingId(null); setReplyDraft(""); }}>انصراف</button></div>
              </div>
              : <div className="rd-row-actions">
                {review.status !== "approved" && <button onClick={() => void moderateReview(review, "approve")} disabled={busy}>تأیید</button>}
                {review.status !== "rejected" && <button className="danger" onClick={() => void moderateReview(review, "reject")} disabled={busy}>رد</button>}
                <button onClick={() => { setReplyingId(review.id); setReplyDraft(review.reply || ""); }} disabled={busy}>{review.reply ? "ویرایش پاسخ" : "پاسخ"}</button>
              </div>}
          </div>) : <div className="rd-empty"><MessageSquare size={30} /><b>نظری در این فیلتر وجود ندارد.</b><p>نظرهای خریداران پس از ثبت در این بخش نمایش داده می‌شوند.</p></div>}
        </section>}

        {tab === "shipping" && <section className="rd-card">
          <div className="rd-card-heading"><div><h3>روش‌های ارسال</h3><p>روش‌های قابل انتخاب مشتری هنگام ثبت سفارش؛ تحویل حضوری هزینه ندارد.</p></div></div>
          {shippingMethods.length ? <div className="rd-table-wrap"><table className="rd-table">
            <thead><tr><th>نام روش</th><th>نوع</th><th>هزینه</th><th>زمان تحویل</th><th>توضیح</th><th>وضعیت</th><th>عملیات</th></tr></thead>
            <tbody>{shippingMethods.map(method => <tr key={method.id}>
              <td><b>{method.name}</b></td>
              <td>{shippingTypeLabel(method.method_type)}</td>
              <td>{method.method_type === "pickup" ? "رایگان" : money(Number(method.shipping_cost))}</td>
              <td>{method.estimated_delivery || "—"}</td>
              <td>{method.description || "—"}</td>
              <td><span className={method.is_active ? "rd-status active" : "rd-status draft"}>{method.is_active ? "فعال" : "غیرفعال"}</span></td>
              <td><div className="rd-row-actions"><button onClick={() => openEditShipping(method)} disabled={busy}>ویرایش</button><button className="danger" onClick={() => void removeShipping(method)} disabled={busy}><Trash2 size={15} /></button></div></td>
            </tr>)}</tbody>
          </table></div> : <div className="rd-empty"><Truck size={30} /><b>هنوز روش ارسالی ثبت نشده است.</b><p>با دکمه «روش ارسال جدید» اولین روش ارسال رستری را اضافه کن.</p></div>}
        </section>}

        {tab === "profile" && <div className="rd-profile-grid"><section className="rd-card rd-profile-form"><h3>اطلاعات رستری</h3><label>نام رستری<input value={profile.name} onChange={e => setProfile({ ...profile, name: e.target.value })} /></label><label>شهر<input value={profile.city} onChange={e => setProfile({ ...profile, city: e.target.value })} /></label><label>استان<input value={profile.province} onChange={e => setProfile({ ...profile, province: e.target.value })} /></label><label>نشانی<input value={profile.address_text} onChange={e => setProfile({ ...profile, address_text: e.target.value })} /></label><label>شماره تماس<input value={profile.landline_phone} onChange={e => setProfile({ ...profile, landline_phone: e.target.value })} inputMode="tel" /></label><label>موبایل<input value={profile.mobile_phone} onChange={e => setProfile({ ...profile, mobile_phone: e.target.value })} inputMode="tel" /></label><label>معرفی کوتاه<textarea rows={4} value={profile.bio} onChange={e => setProfile({ ...profile, bio: e.target.value })} /></label><label>اینستاگرام<input dir="ltr" value={profile.instagram_url} onChange={e => setProfile({ ...profile, instagram_url: e.target.value })} placeholder="instagram.com/roastery" /></label><label>وب‌سایت<input dir="ltr" value={profile.website_url} onChange={e => setProfile({ ...profile, website_url: e.target.value })} placeholder="roastery.example" /></label><button className="rd-primary" onClick={() => void saveProfile()} disabled={busy}>ذخیره اطلاعات <Check size={16} /></button></section><aside className="rd-profile-preview"><span className="rd-eyebrow">PUBLIC PROFILE PREVIEW</span><div className="rd-profile-avatar"><Bean size={32} /></div><h3>{profile.name || "نام رستری"}</h3><p>{profile.bio}</p><small>{profile.city} {profile.mobile_phone && "· " + profile.mobile_phone}</small>{profile.instagram_url && <small dir="ltr">{profile.instagram_url}</small>}{profile.website_url && <small dir="ltr">{profile.website_url}</small>}<span className="rd-preview-tag">وضعیت رستری: {roasteryStatusLabel(profile.status)}</span></aside></div>}
        <footer className="rd-footer"><span>RINNA ROASTERY WORKSPACE</span><span>متصل به سرور RINNA · تغییرات در سرور ذخیره می‌شوند</span></footer>
      </div>
    </main>
    {showProduct && <div className="rd-modal-backdrop" role="presentation" onMouseDown={e => { if (e.target === e.currentTarget) closeProduct(); }}><form className="rd-modal" onSubmit={saveProduct}><div className="rd-modal-head"><div><span className="rd-eyebrow">PRODUCT CATALOG</span><h2>{editing ? "ویرایش محصول" : "افزودن محصول جدید"}</h2></div><button type="button" onClick={closeProduct} aria-label="بستن"><X /></button></div>
      {formError && <div className="rd-notice rd-form-error" role="alert">{formError}<button type="button" onClick={() => setFormError("")} aria-label="بستن"><X size={15} /></button></div>}
      <label>نام محصول<input autoFocus required value={productForm.name} onChange={e => setProductForm({ ...productForm, name: e.target.value })} placeholder="مثلاً اتیوپی گوجی" /></label>
      <div className="rd-form-grid">
        <label>کد محصول / SKU<input value={productForm.product_code} onChange={e => setProductForm({ ...productForm, product_code: e.target.value })} placeholder="مثلاً ET-GUJ-250" /></label>
        <label>تاریخ رست<input type="date" max={new Date().toISOString().slice(0, 10)} value={productForm.roasted_at} onChange={e => setProductForm({ ...productForm, roasted_at: e.target.value })} /></label>
      </div>
      <div className="rd-form-grid">
        <label>خاستگاه محصول<div className="rd-choice-row">{([{ value: "single_origin", label: "تک‌خاستگاه" }, { value: "blend", label: "ترکیبی" }, { value: "", label: "نامشخص" }] as const).map(x => <button type="button" key={x.value || "none"} className={productForm.origin_type === x.value ? "active" : ""} onClick={() => setProductForm({ ...productForm, origin_type: x.value })}>{x.label}</button>)}</div></label>
        <label>درجه رست<div className="rd-choice-row">{([{ value: "light", label: "روشن" }, { value: "medium", label: "متوسط" }, { value: "medium_dark", label: "متوسط رو به تیره" }, { value: "dark", label: "تیره" }, { value: "", label: "نامشخص" }] as const).map(x => <button type="button" key={x.value || "none"} className={productForm.roast_level === x.value ? "active" : ""} onClick={() => setProductForm({ ...productForm, roast_level: x.value })}>{x.label}</button>)}</div></label>
      </div>
      <label>نوع دانه<div className="rd-choice-row">{([{ value: "arabica", label: coffeeTypeLabel("arabica") }, { value: "robusta", label: coffeeTypeLabel("robusta") }, { value: "blend", label: coffeeTypeLabel("blend") }, { value: "", label: "نامشخص" }] as const).map(x => <button type="button" key={x.value || "none"} className={productForm.coffee_type === x.value ? "active" : ""} onClick={() => setProductForm({ ...productForm, coffee_type: x.value })}>{x.label}</button>)}</div></label>
      <div className="rd-form-grid">
        <label>خاستگاه جغرافیایی<input value={productForm.origin} onChange={e => setProductForm({ ...productForm, origin: e.target.value })} placeholder="مثلاً اتیوپی، سیدامو" /></label>
        <label>روش فرآوری<input value={productForm.processing_method} onChange={e => setProductForm({ ...productForm, processing_method: e.target.value })} placeholder="مثلاً شسته (Washed)" /></label>
      </div>
      <label>نُت‌های چشایی<textarea rows={2} value={productForm.tasting_notes} onChange={e => setProductForm({ ...productForm, tasting_notes: e.target.value })} placeholder="مثلاً شکوفه پرتقال، عسل، شکلات تلخ" /></label>
      <label>پیشنهاد دم‌آوری<textarea rows={2} value={productForm.brew_recommendation} onChange={e => setProductForm({ ...productForm, brew_recommendation: e.target.value })} placeholder="مثلاً ۱۵ گرم قهوه، ۲۵۰ میلی‌لیتر آب، ۹۳ درجه" /></label>
      <label>توضیحات<textarea rows={3} value={productForm.description} onChange={e => setProductForm({ ...productForm, description: e.target.value })} /></label>
      <div className="rd-image-field">
        <span className="rd-field-title">تصویر محصول</span>
        <div className="rd-image-preview">{productForm.imagePreview ? <img src={productForm.imagePreview} alt="پیش‌نمایش تصویر محصول" /> : editing?.image ? <img src={cafeMediaUrl(editing.image)} alt={editing.name} /> : <span>بدون تصویر</span>}</div>
        <label className="rd-secondary rd-upload-button">{productForm.imagePreview || editing?.image ? "تغییر تصویر" : "انتخاب تصویر"}<input type="file" accept="image/*" hidden onChange={e => { pickProductImage(e.target.files?.[0] || null); e.currentTarget.value = ""; }} /></label>
      </div>
      <label>وضعیت انتشار<div className="rd-choice-row"><button type="button" className={productForm.publication_status === "draft" ? "active" : ""} onClick={() => setProductForm({ ...productForm, publication_status: "draft" })}>پیش‌نویس</button><button type="button" className={productForm.publication_status === "published" ? "active" : ""} onClick={() => setProductForm({ ...productForm, publication_status: "published" })}>منتشرشده</button></div></label>
      {editing && <div className="rd-variant-list">
        <b>بسته‌های فروش این محصول</b>
        {editing.variants.map(variant => {
          const draft = variantEdits[variant.id] || variantDraft(variant);
          const update = (patch: Partial<VariantDraft>) => setVariantEdits(current => ({ ...current, [variant.id]: { ...draft, ...patch } }));
          return <div className="rd-variant-row rd-variant-row-edit" key={variant.id}>
            <span>{variantPackageLabel(variant)}</span>
            <input inputMode="numeric" value={draft.quantity} onChange={e => update({ quantity: toEnglishDigits(e.target.value).replace(/[^0-9]/g, "") })} placeholder="مقدار" title="مقدار بسته" />
            <select value={draft.unit} onChange={e => update({ unit: e.target.value as Variant["unit"] })} title="واحد بسته">{unitOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select>
            <input inputMode="numeric" value={draft.price} onChange={e => update({ price: toEnglishDigits(e.target.value).replace(/[^0-9]/g, "") })} placeholder="قیمت" />
            <input inputMode="numeric" value={draft.stock} onChange={e => update({ stock: toEnglishDigits(e.target.value).replace(/[^0-9]/g, "") })} placeholder="موجودی" />
            <button type="button" className={draft.is_active ? "active-toggle" : "active-toggle is-off"} onClick={() => update({ is_active: !draft.is_active })}>{draft.is_active ? "فعال" : "غیرفعال"}</button>
            <button type="button" onClick={() => void saveVariant(editing.id, variant.id)} disabled={busy}>ذخیره</button>
            <button type="button" className="danger" onClick={() => void removeVariant(editing.id, variant.id)} disabled={busy}><Trash2 size={14} /></button>
          </div>;
        })}
        {!editing.variants.length && <small>هنوز بسته‌ای برای این محصول ثبت نشده است.</small>}
      </div>}
      <div className="rd-variant-list">
        <b>{editing ? "افزودن بسته فروش جدید" : "بسته‌های فروش"}</b>
        <small>همه بسته‌های یک محصول باید هم‌جنس باشند (گرم/کیلوگرم یا میلی‌لیتر/لیتر). موجودی اولیه در گردش انبار ثبت می‌شود.</small>
        {productForm.packages.map(pkg => {
          const update = (patch: Partial<PackageDraft>) => setProductForm(current => ({ ...current, packages: current.packages.map(row => row.key === pkg.key ? { ...row, ...patch } : row) }));
          return <div className="rd-variant-row rd-variant-row-edit" key={pkg.key}>
            <input inputMode="numeric" value={pkg.quantity} onChange={e => update({ quantity: toEnglishDigits(e.target.value).replace(/[^0-9]/g, "") })} placeholder="مقدار" title="مقدار بسته" />
            <select value={pkg.unit} onChange={e => update({ unit: e.target.value as Variant["unit"] })} title="واحد بسته">{unitOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select>
            <input inputMode="numeric" value={pkg.price} onChange={e => update({ price: toEnglishDigits(e.target.value).replace(/[^0-9]/g, "") })} placeholder="قیمت (تومان)" />
            <input inputMode="numeric" value={pkg.stock} onChange={e => update({ stock: toEnglishDigits(e.target.value).replace(/[^0-9]/g, "") })} placeholder="موجودی اولیه" />
            <button type="button" className={pkg.is_active ? "active-toggle" : "active-toggle is-off"} onClick={() => update({ is_active: !pkg.is_active })}>{pkg.is_active ? "فعال" : "غیرفعال"}</button>
            <button type="button" className="danger" onClick={() => setProductForm(current => ({ ...current, packages: current.packages.filter(row => row.key !== pkg.key) }))} disabled={busy || (!editing && productForm.packages.length === 1)}><Trash2 size={14} /></button>
          </div>;
        })}
        <button type="button" className="rd-secondary rd-add-package" onClick={() => setProductForm(current => ({ ...current, packages: [...current.packages, newPackage()] }))} disabled={busy}><Plus size={15} /> افزودن بسته</button>
      </div>
      <div className="rd-modal-actions"><button type="button" className="rd-secondary" onClick={closeProduct}>انصراف</button><button className="rd-primary" type="submit" disabled={busy}>ذخیره محصول <Check size={16} /></button></div>
    </form></div>}
    {showShipping && <div className="rd-modal-backdrop" role="presentation" onMouseDown={e => { if (e.target === e.currentTarget) setShowShipping(false); }}><form className="rd-modal" onSubmit={saveShipping}><div className="rd-modal-head"><div><span className="rd-eyebrow">SHIPPING METHODS</span><h2>{editingShipping ? "ویرایش روش ارسال" : "افزودن روش ارسال"}</h2></div><button type="button" onClick={() => setShowShipping(false)} aria-label="بستن"><X /></button></div>
      <label>نام روش<input autoFocus required value={shippingForm.name} onChange={e => setShippingForm({ ...shippingForm, name: e.target.value })} placeholder="مثلاً پست پیشتاز" /></label>
      <div className="rd-form-grid">
        <label>نوع روش<div className="rd-choice-row">{([{ value: "courier", label: "پیک" }, { value: "post", label: "پست" }, { value: "pickup", label: "تحویل حضوری" }] as const).map(x => <button type="button" key={x.value} className={shippingForm.method_type === x.value ? "active" : ""} onClick={() => setShippingForm({ ...shippingForm, method_type: x.value, shipping_cost: x.value === "pickup" ? "0" : shippingForm.shipping_cost })}>{x.label}</button>)}</div></label>
        <label>هزینه ارسال (تومان)<input inputMode="numeric" value={shippingForm.method_type === "pickup" ? "0" : shippingForm.shipping_cost} disabled={shippingForm.method_type === "pickup"} onChange={e => setShippingForm({ ...shippingForm, shipping_cost: toEnglishDigits(e.target.value).replace(/[^0-9]/g, "") })} placeholder="۰" /></label>
      </div>
      <label>زمان تحویل<input value={shippingForm.estimated_delivery} onChange={e => setShippingForm({ ...shippingForm, estimated_delivery: e.target.value })} placeholder="مثلاً ۲ تا ۳ روز کاری" /></label>
      <label>توضیح<input value={shippingForm.description} onChange={e => setShippingForm({ ...shippingForm, description: e.target.value })} placeholder="توضیح کوتاه برای مشتری" /></label>
      <label>وضعیت<div className="rd-choice-row"><button type="button" className={shippingForm.is_active ? "active" : ""} onClick={() => setShippingForm({ ...shippingForm, is_active: true })}>فعال</button><button type="button" className={!shippingForm.is_active ? "active" : ""} onClick={() => setShippingForm({ ...shippingForm, is_active: false })}>غیرفعال</button></div></label>
      {shippingForm.method_type === "pickup" && <small className="rd-muted">تحویل حضوری در محل رستری انجام می‌شود، هنگام ثبت سفارش نشانی نمی‌گیرد و هزینه ارسال آن همیشه صفر است.</small>}
      <div className="rd-modal-actions"><button type="button" className="rd-secondary" onClick={() => setShowShipping(false)}>انصراف</button><button className="rd-primary" type="submit" disabled={busy}>ذخیره روش ارسال <Check size={16} /></button></div>
    </form></div>}
  </div>;
}
