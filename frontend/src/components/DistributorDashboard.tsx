import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import {
  AlertTriangle, ArrowLeft, ArrowUpLeft, BarChart3, Boxes, CalendarDays, ChevronLeft,
  CircleDot, CircleHelp, ClipboardList, Coffee, Download, FileText, Gauge,
  LayoutDashboard, MapPin, Menu, Package, PackageCheck, RefreshCw, Search,
  Settings2, ShoppingBag, SlidersHorizontal, Truck, Wallet, X,
} from "lucide-react";
import "../distributor.css";
import RinnaSelect from "./RinnaSelect";
import DistributorInventory from "./DistributorInventory";
import DistributorReports from "./DistributorReports";
import DistributorFinance from "./DistributorFinance";
import { confirmAction, notifyError, notifySuccess } from "../utils/alerts";
import {
  getDistributorCatalog, getDistributorOrders, getDistributorOrderInvoice, getDistributorOrderPayments,
  getDistributorProducts, getDistributorProfile, issueDistributorInvoice, recordDistributorPayment,
  updateDistributorOrderStatus, updateDistributorProfile,
  type CatalogItem, type DistributorInvoice, type DistributorOrder, type DistributorOrderStatus,
  type DistributorPayment, type DistributorPaymentMethod, type DistributorProduct, type DistributorProfile,
} from "../services/distributorApi";

type Section = "home" | "orders" | "finance" | "inventory" | "reports" | "settings";

const navItems: { id: Section; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "home", label: "میز کار", icon: LayoutDashboard },
  { id: "orders", label: "سفارش‌ها", icon: ClipboardList },
  { id: "finance", label: "فاکتور و پرداخت", icon: Wallet },
  { id: "inventory", label: "کاتالوگ و موجودی", icon: Boxes },
  { id: "reports", label: "گزارش‌ها", icon: BarChart3 },
  { id: "settings", label: "پروفایل و تنظیمات", icon: Settings2 },
];

const ORDER_STATUS_LABEL: Record<string, string> = {
  pending: "در انتظار تأیید",
  accepted: "تأییدشده",
  processing: "در حال آماده‌سازی",
  shipped: "ارسال‌شده",
  delivered: "تحویل‌شده",
  cancelled: "لغوشده",
};

const PAYMENT_STATUS_LABEL: Record<string, string> = {
  unpaid: "پرداخت‌نشده",
  partial: "پرداخت ناقص",
  paid: "پرداخت‌شده",
};

const ORDER_FILTER_OPTIONS = [
  { value: "all", label: "همه وضعیت‌ها" },
  ...Object.entries(ORDER_STATUS_LABEL).map(([value, label]) => ({ value, label })),
];

const ORDER_NEXT: Partial<Record<DistributorOrderStatus, { status: DistributorOrderStatus; label: string }>> = {
  pending: { status: "accepted", label: "تأیید سفارش" },
  accepted: { status: "processing", label: "شروع آماده‌سازی" },
  processing: { status: "shipped", label: "ثبت ارسال" },
  shipped: { status: "delivered", label: "ثبت تحویل" },
};

const CANCELLABLE_STATUSES = new Set<DistributorOrderStatus>(["pending", "accepted", "processing"]);

const DISTRIBUTOR_STATUS_LABEL: Record<string, string> = {
  pending: "در انتظار بررسی",
  active: "فعال",
  suspended: "تعلیق‌شده",
  rejected: "ردشده",
};

const fa = (value: number) => new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 3 }).format(value);
const num = (value: string | number | null | undefined) => Number(value ?? 0);
const toman = (value: number) => fa(Math.round(value)) + " تومان";
const compactToman = (value: number) => {
  if (value >= 1_000_000_000) return fa(Math.round(value / 100_000_000) / 10) + " میلیارد تومان";
  if (value >= 1_000_000) return fa(Math.round(value / 100_000) / 10) + " میلیون تومان";
  return toman(value);
};
const dateTimeLabel = (value?: string | null) => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("fa-IR", { dateStyle: "short", timeStyle: "short" }).format(date);
};
const isoDateLabel = (value?: string | null) => {
  if (!value) return "—";
  const date = new Date(value.length <= 10 ? value + "T00:00:00" : value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium" }).format(date);
};
const toEnglishDigits = (value: string) =>
  value
    .replace(/[۰-۹]/g, (digit) => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
    .replace(/[٠-٩]/g, (digit) => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));

const initialProfileForm = { name: "", city: "", province: "", address: "", phone: "" };

export default function DistributorDashboard() {
  const [profile, setProfile] = useState<DistributorProfile | null>(null);
  const [products, setProducts] = useState<DistributorProduct[]>([]);
  const [orders, setOrders] = useState<DistributorOrder[]>([]);
  const [catalog, setCatalog] = useState<CatalogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [accessError, setAccessError] = useState("");

  const [section, setSection] = useState<Section>("home");
  const [mobileNav, setMobileNav] = useState(false);
  const [query, setQuery] = useState("");
  const [orderFilter, setOrderFilter] = useState("all");
  const [selectedOrderId, setSelectedOrderId] = useState<number | null>(null);
  const [orderBusy, setOrderBusy] = useState<number | null>(null);

  const [orderInvoice, setOrderInvoice] = useState<DistributorInvoice | null>(null);
  const [orderPayments, setOrderPayments] = useState<DistributorPayment[]>([]);
  const [orderFinanceLoading, setOrderFinanceLoading] = useState(false);
  const [invoiceBusy, setInvoiceBusy] = useState(false);
  const [payAmount, setPayAmount] = useState("");
  const [payMethod, setPayMethod] = useState<DistributorPaymentMethod>("cash");
  const [payReference, setPayReference] = useState("");
  const [payNote, setPayNote] = useState("");
  const [payBusy, setPayBusy] = useState(false);
  const [payError, setPayError] = useState("");

  const [profileForm, setProfileForm] = useState(initialProfileForm);
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileError, setProfileError] = useState("");

  const applyProfile = (data: DistributorProfile) => {
    setProfile(data);
    setProfileForm({
      name: data.name || "",
      city: data.city || "",
      province: data.province || "",
      address: data.address || "",
      phone: data.phone || "",
    });
  };

  const reloadProducts = useCallback(async () => {
    const rows = await getDistributorProducts();
    setProducts(rows);
  }, []);

  const reloadOrders = useCallback(async () => {
    const rows = await getDistributorOrders();
    rows.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
    setOrders(rows);
  }, []);

  const loadAll = useCallback(async (silent = false) => {
    if (silent) setRefreshing(true); else setLoading(true);
    setAccessError("");
    try {
      const [profileData, productRows, orderRows, catalogRows] = await Promise.all([
        getDistributorProfile(),
        getDistributorProducts(),
        getDistributorOrders(),
        getDistributorCatalog().catch(() => [] as CatalogItem[]),
      ]);
      orderRows.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
      applyProfile(profileData);
      setProducts(productRows);
      setOrders(orderRows);
      setCatalog(catalogRows);
    } catch (error) {
      setAccessError(error instanceof Error ? error.message : "دریافت اطلاعات شرکت پخش ناموفق بود.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    setOrderInvoice(null);
    setOrderPayments([]);
    setPayAmount("");
    setPayMethod("cash");
    setPayReference("");
    setPayNote("");
    setPayError("");
    if (selectedOrderId === null) return;
    let active = true;
    setOrderFinanceLoading(true);
    Promise.all([
      getDistributorOrderInvoice(selectedOrderId),
      getDistributorOrderPayments(selectedOrderId),
    ])
      .then(([invoice, payments]) => {
        if (!active) return;
        setOrderInvoice(invoice);
        setOrderPayments(payments);
        if (invoice && num(invoice.balance) > 0) setPayAmount(String(num(invoice.balance)));
      })
      .catch(() => {
        if (!active) return;
        setOrderInvoice(null);
        setOrderPayments([]);
      })
      .finally(() => {
        if (active) setOrderFinanceLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedOrderId]);

  const handleNotify = useCallback((message: string, isError = false) => {
    if (isError) notifyError(message);
    else notifySuccess(message);
  }, []);

  const activeOrders = useMemo(() => orders.filter((order) => !["delivered", "cancelled"].includes(order.status)), [orders]);
  const pendingOrders = useMemo(() => orders.filter((order) => order.status === "pending"), [orders]);
  const lowStock = useMemo(
    () => products.filter((product) => product.is_active && num(product.available_quantity) <= num(product.low_stock_threshold)),
    [products]
  );
  const sales30Total = useMemo(() => {
    const cutoff = Date.now() - 30 * 24 * 60 * 60 * 1000;
    return orders
      .filter((order) => order.status !== "cancelled" && new Date(order.created_at).getTime() >= cutoff)
      .reduce((sum, order) => sum + num(order.total), 0);
  }, [orders]);

  const visibleOrders = useMemo(() => {
    const search = query.trim().toLowerCase();
    return orders.filter((order) => {
      const matchesQuery = !search || (order.order_number + " " + order.cafe_name).toLowerCase().includes(search);
      const matchesFilter = orderFilter === "all" || order.status === orderFilter;
      return matchesQuery && matchesFilter;
    });
  }, [orders, query, orderFilter]);

  const selectedOrder = orders.find((order) => order.id === selectedOrderId) || null;
  const selectedNextAction = selectedOrder ? ORDER_NEXT[selectedOrder.status] : undefined;

  const recentActivity = useMemo(() => {
    const rows = orders.flatMap((order) =>
      (order.events || []).map((event) => ({
        id: `${order.id}-${event.id}`,
        orderNumber: order.order_number,
        cafeName: order.cafe_name,
        status: event.to_status,
        actor: event.actor_name || "سیستم",
        note: event.note || "",
        at: event.created_at,
      }))
    );
    rows.sort((a, b) => new Date(b.at).getTime() - new Date(a.at).getTime());
    return rows.slice(0, 5);
  }, [orders]);

  const changeOrderStatus = async (order: DistributorOrder, status: DistributorOrderStatus) => {
    if (orderBusy !== null) return;
    if (status === "cancelled") {
      const confirmed = await confirmAction({
        title: "لغو سفارش؟",
        text: `سفارش ${order.order_number} لغو می‌شود و رزرو کالاهای آن آزاد خواهد شد.`,
        confirmText: "بله، لغو سفارش",
        danger: true,
      });
      if (!confirmed) return;
    } else if (status === "shipped") {
      const confirmed = await confirmAction({
        title: "ثبت ارسال سفارش؟",
        text: "با ثبت ارسال، موجودی رزروشده از موجودی فیزیکی انبار کسر می‌شود و دیگر قابل برگشت نیست.",
        confirmText: "بله، ثبت ارسال",
      });
      if (!confirmed) return;
    } else if (status === "delivered") {
      const confirmed = await confirmAction({
        title: "ثبت تحویل سفارش؟",
        text: `وضعیت سفارش ${order.order_number} به «تحویل‌شده» تغییر می‌کند.`,
        confirmText: "بله، ثبت تحویل",
      });
      if (!confirmed) return;
    }
    setOrderBusy(order.id);
    try {
      const updated = await updateDistributorOrderStatus(order.id, status);
      setOrders((current) => current.map((row) => (row.id === order.id ? updated : row)));
      void reloadProducts().catch(() => undefined);
      notifySuccess(`وضعیت سفارش ${order.order_number} به «${ORDER_STATUS_LABEL[updated.status] || updated.status}» تغییر کرد.`);
    } catch (error) {
      notifyError(error instanceof Error ? error.message : "تغییر وضعیت سفارش ناموفق بود.");
    } finally {
      setOrderBusy(null);
    }
  };

  const advanceOrder = (order: DistributorOrder) => {
    const nextAction = ORDER_NEXT[order.status];
    if (!nextAction) return;
    void changeOrderStatus(order, nextAction.status);
  };

  const refreshOrderFinance = async (orderId: number): Promise<DistributorInvoice | null> => {
    try {
      const [invoice, payments] = await Promise.all([
        getDistributorOrderInvoice(orderId),
        getDistributorOrderPayments(orderId),
      ]);
      setOrderInvoice(invoice);
      setOrderPayments(payments);
      return invoice;
    } catch {
      return null;
    }
  };

  const handleIssueInvoice = async (order: DistributorOrder) => {
    if (invoiceBusy) return;
    const confirmed = await confirmAction({
      title: "صدور صورت‌حساب؟",
      text: `برای سفارش ${order.order_number} صورت‌حساب صادر می‌شود و کافه می‌تواند آن را ببیند.`,
      confirmText: "بله، صدور صورت‌حساب",
    });
    if (!confirmed) return;
    setInvoiceBusy(true);
    try {
      const invoice = await issueDistributorInvoice(order.id);
      setOrderInvoice(invoice);
      setPayAmount(num(invoice.balance) > 0 ? String(num(invoice.balance)) : "");
      notifySuccess(`صورت‌حساب ${invoice.invoice_number} صادر شد.`);
      void reloadOrders().catch(() => undefined);
    } catch (error) {
      notifyError(error instanceof Error ? error.message : "صدور صورت‌حساب ناموفق بود.");
    } finally {
      setInvoiceBusy(false);
    }
  };

  const handleRecordPayment = async (order: DistributorOrder, event: FormEvent) => {
    event.preventDefault();
    if (payBusy) return;
    const normalized = toEnglishDigits(payAmount).replace(/[^0-9.]/g, "");
    const amount = Number(normalized);
    if (!normalized || !Number.isFinite(amount) || amount <= 0) {
      setPayError("مبلغ پرداخت باید عددی بیشتر از صفر باشد.");
      return;
    }
    setPayBusy(true);
    setPayError("");
    try {
      const payment = await recordDistributorPayment(order.id, {
        amount,
        method: payMethod,
        reference: payReference.trim(),
        note: payNote.trim(),
      });
      notifySuccess(`پرداخت ${toman(num(payment.amount))} برای سفارش ${order.order_number} ثبت شد.`);
      setPayReference("");
      setPayNote("");
      const invoice = await refreshOrderFinance(order.id);
      setPayAmount(invoice && num(invoice.balance) > 0 ? String(num(invoice.balance)) : "");
      void reloadOrders().catch(() => undefined);
    } catch (error) {
      setPayError(error instanceof Error ? error.message : "ثبت پرداخت ناموفق بود.");
    } finally {
      setPayBusy(false);
    }
  };

  const saveProfile = async (event: FormEvent) => {
    event.preventDefault();
    if (profileSaving) return;
    if (!profileForm.name.trim()) {
      setProfileError("نام شرکت پخش را وارد کن.");
      return;
    }
    setProfileSaving(true);
    setProfileError("");
    try {
      const updated = await updateDistributorProfile({
        name: profileForm.name.trim(),
        city: profileForm.city.trim(),
        province: profileForm.province.trim(),
        address: profileForm.address.trim(),
        phone: profileForm.phone.trim(),
      });
      applyProfile(updated);
      notifySuccess("پروفایل شرکت پخش ذخیره شد.");
    } catch (error) {
      setProfileError(error instanceof Error ? error.message : "ذخیره پروفایل شرکت پخش ناموفق بود.");
    } finally {
      setProfileSaving(false);
    }
  };

  const exportOrders = () => {
    const rows = [
      ["کد سفارش", "کافه", "تاریخ ثبت", "تعداد ردیف اقلام", "مبلغ کل", "وضعیت", "وضعیت پرداخت"],
      ...visibleOrders.map((order) => [
        order.order_number,
        order.cafe_name,
        dateTimeLabel(order.created_at),
        order.items.length,
        Math.round(num(order.total)),
        ORDER_STATUS_LABEL[order.status] || order.status,
        PAYMENT_STATUS_LABEL[order.payment_status] || order.payment_status,
      ]),
    ];
    const csv = "\uFEFF" + rows.map((row) => row.map((cell) => '"' + String(cell).replace(/"/g, '""') + '"').join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "rinna-distributor-orders.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  if (loading) {
    return (
      <div className="distributor-shell dist-state-shell" dir="rtl">
        <div className="dist-state-card">
          <span className="dist-state-mark"><Coffee size={24} /></span>
          <b>در حال دریافت اطلاعات شرکت پخش...</b>
          <p>اتصال به سرور RINNA و خواندن پروفایل، کالاها و سفارش‌ها</p>
        </div>
      </div>
    );
  }

  if (accessError) {
    return (
      <div className="distributor-shell dist-state-shell" dir="rtl">
        <div className="dist-state-card">
          <span className="dist-state-mark"><Coffee size={24} /></span>
          <b>دسترسی به پنل شرکت پخش ممکن نشد</b>
          <p>{accessError}</p>
          <div className="dist-state-actions">
            <button className="dist-btn dist-btn-primary" type="button" onClick={() => void loadAll()}><RefreshCw size={15} /> تلاش دوباره</button>
            <a className="dist-btn dist-btn-outline" href="/login">ورود به حساب کاربری</a>
            <a className="dist-btn dist-btn-outline" href="/">بازگشت به صفحه اصلی</a>
          </div>
        </div>
      </div>
    );
  }

  const title = navItems.find((item) => item.id === section)?.label || "میز کار";
  const companyInitial = (profile?.name || "پ").trim().charAt(0) || "پ";
  const sectionDescription =
    section === "home"
      ? "وضعیت امروز شرکت پخش را یک‌جا ببین و سفارش‌های در جریان را جلو ببر."
      : section === "orders"
        ? "سفارش‌های ثبت‌شده کافه‌ها را تأیید، آماده‌سازی، ارسال، تحویل یا لغو کن."
        : section === "finance"
          ? "صورت‌حساب سفارش‌ها را صادر کن، پرداخت‌ها را ثبت کن و درخواست‌های مرجوعی کافه‌ها را بررسی کن."
        : section === "inventory"
          ? "کالاهای عرضه، قیمت فروش، موجودی قابل فروش و تاریخچه تغییرات را مدیریت کن."
          : section === "reports"
            ? "گزارش فروش، وضعیت موجودی و مانده مطالبات کافه‌ها را ببین و خروجی فایل بگیر."
            : "اطلاعات پروفایل شرکت پخش را ویرایش کن.";

  return (
    <div className="distributor-shell" dir="rtl">
      <aside className={"dist-sidebar " + (mobileNav ? "is-open" : "")}>
        <div className="dist-brand">
          <a className="dist-brand-home" href="/" aria-label="بازگشت به صفحه اصلی RINNA"><span className="dist-brand-mark"><Coffee size={20} /></span><span><b>RINNA</b><small>PARTNER WORKSPACE</small></span></a>
          <button className="dist-mobile-close" onClick={() => setMobileNav(false)} aria-label="بستن منو"><X size={18} /></button>
        </div>
        <div className="dist-company">
          <span className="dist-company-avatar">{companyInitial}</span>
          <div>
            <b>{profile?.name || "شرکت پخش"}</b>
            <small>{profile?.city || "پنل شرکت پخش"} · {DISTRIBUTOR_STATUS_LABEL[profile?.status || ""] || "متصل به سرور"}</small>
          </div>
        </div>
        <div className="dist-nav-label">فضای کاری</div>
        <nav className="dist-nav">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button key={item.id} className={section === item.id ? "active" : ""} onClick={() => { setSection(item.id); setQuery(""); setMobileNav(false); }}>
                <Icon size={17} strokeWidth={1.8} /><span>{item.label}</span>{item.id === "orders" && activeOrders.length > 0 && <i>{fa(activeOrders.length)}</i>}
              </button>
            );
          })}
        </nav>
        <div className="dist-sidebar-bottom">
          <div className="dist-network-state"><span></span><div><b>اتصال به سرور برقرار است</b><small>داده‌ها روی حساب شرکت پخش ذخیره می‌شود</small></div></div>
          <a className="dist-support-link" href="/support"><CircleHelp size={16} /> راهنما و پشتیبانی</a>
          <div className="dist-user"><span className="dist-user-avatar">{companyInitial}</span><div><b>{profile?.name || "شرکت پخش"}</b><small>{profile?.phone || "حساب شرکت پخش"}</small></div></div>
        </div>
      </aside>

      <main className="dist-main">
        <header className="dist-topbar">
          <button className="dist-mobile-menu" onClick={() => setMobileNav(true)} aria-label="باز کردن منو"><Menu size={20} /></button>
          <div className="dist-breadcrumb"><span>فضای همکاران</span><ChevronLeft size={14} /><b>{title}</b></div>
          <div className="dist-top-actions">
            <span className="dist-date"><CalendarDays size={15} /> {new Intl.DateTimeFormat("fa-IR", { weekday: "long", year: "numeric", month: "long", day: "numeric" }).format(new Date())}</span>
            <button className="dist-icon-btn dist-refresh-btn" onClick={() => void loadAll(true)} disabled={refreshing} aria-label="به‌روزرسانی اطلاعات" title="به‌روزرسانی اطلاعات"><RefreshCw size={17} className={refreshing ? "dist-spin" : ""} /></button>
            <span className="dist-top-avatar">{companyInitial}</span>
          </div>
        </header>

        <div className="dist-content">
          <div className="dist-page-head">
            <div>
              <div className="dist-kicker">DISTRIBUTOR WORKSPACE <span></span> SERVER CONNECTED</div>
              <h1>{section === "home" ? `روز بخیر، ${profile?.name || "مدیر مجموعه"}` : title}</h1>
              <p>{sectionDescription}</p>
            </div>
            <div className="dist-head-actions">
              {section === "inventory" && <span className="dist-local-tag">متصل به سرور RINNA</span>}
              {section === "orders" && <button className="dist-btn dist-btn-outline" onClick={exportOrders} disabled={visibleOrders.length === 0}><Download size={15} /> خروجی سفارش‌ها</button>}
              {section === "home" && <button className="dist-btn dist-btn-outline" onClick={() => void loadAll(true)} disabled={refreshing}><RefreshCw size={15} className={refreshing ? "dist-spin" : ""} /> به‌روزرسانی</button>}
            </div>
          </div>

          {section === "home" && (
            <>
              <div className="dist-summary-strip">
                <div className="dist-summary-main">
                  <span className="dist-summary-icon"><Gauge size={19} /></span>
                  <div>
                    <small>عملیات امروز</small>
                    <strong>{fa(activeOrders.length)} سفارش در جریان</strong>
                    <p>اولویت امروزت را از سفارش‌های در انتظار تأیید یا آماده‌سازی شروع کن.</p>
                  </div>
                  <button onClick={() => setSection("orders")}>مشاهده سفارش‌ها <ArrowLeft size={15} /></button>
                </div>
                <div className="dist-summary-side">
                  <span className="dist-live-dot"></span>
                  <div><b>وضعیت اتصال</b><small>همگام با سرور RINNA و آماده دریافت سفارش</small></div>
                </div>
              </div>
              <div className="dist-metrics">
                <Metric icon={<ShoppingBag size={18} />} label="سفارش‌های فعال" value={fa(activeOrders.length)} note="در انتظار تکمیل" tone="copper" />
                <Metric icon={<Wallet size={18} />} label="فروش ۳۰ روز اخیر" value={compactToman(sales30Total)} note="بدون سفارش‌های لغوشده" tone="olive" />
                <Metric icon={<Package size={18} />} label="محصولات کم‌موجود" value={fa(lowStock.length)} note="نیازمند بررسی موجودی" tone="clay" />
                <Metric icon={<Truck size={18} />} label="در انتظار تأیید" value={fa(pendingOrders.length)} note="منتظر تأیید شرکت پخش" tone="ink" />
              </div>
              <div className="dist-home-grid">
                <section className="dist-panel dist-orders-panel">
                  <div className="dist-panel-head"><div><span className="dist-eyebrow">ORDER FLOW</span><h2>سفارش‌هایی که باید پیگیری شوند</h2></div><button className="dist-text-btn" onClick={() => setSection("orders")}>همه سفارش‌ها <ArrowLeft size={14} /></button></div>
                  <div className="dist-order-list">
                    {activeOrders.slice(0, 4).map((order) => (
                      <OrderRow key={order.id} order={order} busy={orderBusy === order.id} onOpen={() => setSelectedOrderId(order.id)} onAdvance={() => advanceOrder(order)} />
                    ))}
                    {activeOrders.length === 0 && <Empty title="سفارشی در جریان نیست" desc="به محض ثبت سفارش جدید توسط کافه‌ها، اینجا نمایش داده می‌شود." />}
                  </div>
                </section>
                <section className="dist-panel dist-attention-panel">
                  <div className="dist-panel-head"><div><span className="dist-eyebrow">NEEDS ATTENTION</span><h2>موارد نیازمند توجه</h2></div><span className="dist-count-badge">{fa(lowStock.length + pendingOrders.length)}</span></div>
                  {lowStock.slice(0, 3).map((product) => (
                    <button className="dist-alert-row" key={product.id} onClick={() => { setSection("inventory"); setQuery(product.sku); }}>
                      <span className="dist-alert-icon"><AlertTriangle size={16} /></span>
                      <span><b>{product.catalog_item_detail?.name || product.sku}</b><small>موجودی قابل فروش: {fa(num(product.available_quantity))} {product.package_label || ""}</small></span>
                      <ArrowUpLeft size={15} />
                    </button>
                  ))}
                  {pendingOrders.slice(0, 3).map((order) => (
                    <button className="dist-alert-row" key={order.id} onClick={() => setSelectedOrderId(order.id)}>
                      <span className="dist-alert-icon delivery"><ClipboardList size={16} /></span>
                      <span><b>{order.order_number} در انتظار تأیید</b><small>{order.cafe_name} · {toman(num(order.total))}</small></span>
                      <ArrowUpLeft size={15} />
                    </button>
                  ))}
                  {lowStock.length === 0 && pendingOrders.length === 0 && <Empty title="همه‌چیز مرتب است" desc="در حال حاضر مورد فوری برای پیگیری وجود ندارد." />}
                </section>
              </div>
              <section className="dist-panel dist-activity-panel">
                <div className="dist-panel-head"><div><span className="dist-eyebrow">RECENT ACTIVITY</span><h2>آخرین تغییرات سفارش‌ها</h2></div><span className="dist-muted-label">ثبت‌شده در سرور</span></div>
                {recentActivity.length > 0 ? (
                  <div className="dist-activity-list">
                    {recentActivity.map((row) => (
                      <div className="dist-activity-row" key={row.id}>
                        <span className={"dist-activity-dot" + (row.status === "cancelled" ? " warning" : "")}></span>
                        <p>سفارش {row.orderNumber} · {row.cafeName} → «{ORDER_STATUS_LABEL[row.status] || row.status}»{row.note ? " · " + row.note : ""} · {row.actor}</p>
                        <time>{dateTimeLabel(row.at)}</time>
                      </div>
                    ))}
                  </div>
                ) : (
                  <Empty title="هنوز رویدادی ثبت نشده است" desc="تغییر وضعیت سفارش‌ها اینجا به‌عنوان آخرین تغییرات نمایش داده می‌شود." />
                )}
              </section>
            </>
          )}

          {section === "orders" && (
            <>
              <div className="dist-toolbar">
                <label className="dist-search"><Search size={17} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="جست‌وجوی کد سفارش یا نام کافه..." /></label>
                <div className="dist-filter-wrap">
                  <SlidersHorizontal size={15} />
                  <RinnaSelect ariaLabel="فیلتر وضعیت سفارش" value={orderFilter} onChange={setOrderFilter} options={ORDER_FILTER_OPTIONS} />
                </div>
                <span className="dist-result-count">{fa(visibleOrders.length)} سفارش</span>
              </div>
              <section className="dist-panel dist-table-panel">
                <div className="dist-table-scroll">
                  <table className="dist-table">
                    <thead><tr><th>کد سفارش</th><th>کافه</th><th>تاریخ ثبت</th><th>اقلام</th><th>مبلغ کل</th><th>وضعیت</th><th>وضعیت پرداخت</th><th></th></tr></thead>
                    <tbody>
                      {visibleOrders.map((order) => {
                        const quantity = order.items.reduce((sum, item) => sum + num(item.quantity), 0);
                        return (
                          <tr key={order.id}>
                            <td data-label="کد سفارش"><b className="dist-order-code">{order.order_number}</b></td>
                            <td data-label="کافه"><b>{order.cafe_name}</b></td>
                            <td data-label="تاریخ ثبت">{dateTimeLabel(order.created_at)}</td>
                            <td data-label="اقلام">{fa(quantity)} قلم</td>
                            <td data-label="مبلغ کل" className="dist-price-cell">{toman(num(order.total))}</td>
                            <td data-label="وضعیت"><Status status={order.status} /></td>
                            <td data-label="وضعیت پرداخت"><PaymentBadge status={order.payment_status} /></td>
                            <td data-label="عملیات"><button className="dist-row-action" onClick={() => setSelectedOrderId(order.id)}>جزئیات <ArrowLeft size={13} /></button></td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                  {visibleOrders.length === 0 && <Empty title="سفارشی پیدا نشد" desc={orders.length === 0 ? "هنوز کافه‌ای سفارشی برای این شرکت پخش ثبت نکرده است." : "عبارت جست‌وجو یا فیلتر وضعیت را تغییر بده."} />}
                </div>
              </section>
              <p className="dist-footnote"><CircleDot size={13} /> هر تغییر وضعیت در تاریخچه سفارش ثبت می‌شود؛ با ثبت ارسال موجودی از انبار کسر و با لغو سفارش رزرو کالاها آزاد می‌شود.</p>
            </>
          )}

          {section === "finance" && <DistributorFinance />}

          {section === "inventory" && (
            <DistributorInventory products={products} catalog={catalog} initialQuery={query} onProductsChanged={reloadProducts} onNotify={handleNotify} />
          )}

          {section === "reports" && <DistributorReports />}

          {section === "settings" && (
            <>
              <section className="dist-panel dist-settings-panel">
                <div className="dist-panel-head">
                  <div><span className="dist-eyebrow">DISTRIBUTOR PROFILE</span><h2>پروفایل شرکت پخش</h2></div>
                  <span className="dist-status success"><i />{DISTRIBUTOR_STATUS_LABEL[profile?.status || ""] || profile?.status || "—"}</span>
                </div>
                <form className="dist-profile-form" onSubmit={saveProfile}>
                  <div className="dist-form-grid">
                    <label className="dist-form-label">نام شرکت پخش<input value={profileForm.name} onChange={(event) => setProfileForm({ ...profileForm, name: event.target.value })} placeholder="نام شرکت" /></label>
                    <label className="dist-form-label">شماره تماس<input value={profileForm.phone} onChange={(event) => setProfileForm({ ...profileForm, phone: event.target.value })} dir="ltr" placeholder="۰۲۱-..." /></label>
                  </div>
                  <div className="dist-form-grid">
                    <label className="dist-form-label">استان<input value={profileForm.province} onChange={(event) => setProfileForm({ ...profileForm, province: event.target.value })} placeholder="مثلاً تهران" /></label>
                    <label className="dist-form-label">شهر<input value={profileForm.city} onChange={(event) => setProfileForm({ ...profileForm, city: event.target.value })} placeholder="مثلاً تهران" /></label>
                  </div>
                  <label className="dist-form-label">نشانی<textarea rows={2} value={profileForm.address} onChange={(event) => setProfileForm({ ...profileForm, address: event.target.value })} placeholder="نشانی دفتر یا انبار شرکت پخش" /></label>
                  <div className="dist-setting-row dist-profile-meta">
                    <span className="dist-setting-icon"><CircleDot size={18} /></span>
                    <div><b>شناسه یکتای شرکت</b><small>این مقدار توسط سامانه تعیین می‌شود و قابل ویرایش نیست.</small></div>
                    <span className="dist-local-tag" dir="ltr">{profile?.slug || "—"}</span>
                  </div>
                  {profileError && <div className="dist-inv-error">{profileError}</div>}
                  <div className="dist-profile-actions">
                    <button className="dist-btn dist-btn-primary" type="submit" disabled={profileSaving}>{profileSaving ? "در حال ذخیره..." : "ذخیره پروفایل"}</button>
                  </div>
                </form>
              </section>
              <div className="dist-info-note"><AlertTriangle size={16} /><span>به‌روزرسانی پروفایل فقط برای مالک شرکت پخش مجاز است؛ اگر با نقش دیگری وارد شده باشی، سرور پیام مربوط را نشان می‌دهد.</span></div>
            </>
          )}
        </div>
      </main>

      {mobileNav && <button className="dist-backdrop" onClick={() => setMobileNav(false)} aria-label="بستن منو" />}

      {selectedOrder && (
        <div className="dist-drawer-backdrop" onClick={() => setSelectedOrderId(null)}>
          <aside className="dist-order-drawer" onClick={(event) => event.stopPropagation()}>
            <div className="dist-drawer-head">
              <div><span className="dist-eyebrow">ORDER DETAILS</span><h2>{selectedOrder.order_number}</h2></div>
              <button onClick={() => setSelectedOrderId(null)} aria-label="بستن"><X size={19} /></button>
            </div>
            <div className="dist-drawer-customer">
              <span className="dist-customer-avatar"><Coffee size={19} /></span>
              <div><b>{selectedOrder.cafe_name}</b><small>ثبت {dateTimeLabel(selectedOrder.created_at)}</small></div>
              <Status status={selectedOrder.status} />
            </div>
            <div className="dist-drawer-total">
              <small>مبلغ سفارش</small>
              <b>{toman(num(selectedOrder.total))}</b>
              <span>جمع جزء: {toman(num(selectedOrder.subtotal))} · ارسال: {toman(num(selectedOrder.shipping_fee))} · {PAYMENT_STATUS_LABEL[selectedOrder.payment_status] || selectedOrder.payment_status}</span>
            </div>
            <div className="dist-drawer-block">
              <h3>اقلام سفارش</h3>
              <div className="dist-order-items">
                {selectedOrder.items.map((item) => (
                  <div className="dist-order-item" key={item.id}>
                    <div>
                      <b>{item.product_name}</b>
                      <small>{item.package_label || item.sku} · {fa(num(item.quantity))} × {toman(num(item.unit_price))}</small>
                    </div>
                    <strong>{toman(num(item.line_total))}</strong>
                  </div>
                ))}
                {selectedOrder.items.length === 0 && <small className="dist-muted">این سفارش قلمی ندارد.</small>}
              </div>
            </div>
            {(selectedOrder.delivery_address || selectedOrder.notes || selectedOrder.requested_delivery_date) && (
              <div className="dist-drawer-block">
                <h3>اطلاعات تحویل</h3>
                {selectedOrder.delivery_address && <p><MapPin size={15} />{selectedOrder.delivery_address}</p>}
                {selectedOrder.requested_delivery_date && <p><CalendarDays size={15} />تاریخ تحویل درخواستی: {isoDateLabel(selectedOrder.requested_delivery_date)}</p>}
                {selectedOrder.notes && <p><FileText size={15} />{selectedOrder.notes}</p>}
              </div>
            )}
            <div className="dist-drawer-block">
              <h3>صورت‌حساب و پرداخت</h3>
              {orderFinanceLoading ? (
                <small className="dist-muted">در حال دریافت اطلاعات مالی...</small>
              ) : (
                <>
                  {orderInvoice ? (
                    <>
                      <div className="dist-order-item">
                        <div>
                          <b>{orderInvoice.invoice_number}</b>
                          <small>صدور {dateTimeLabel(orderInvoice.issued_at)} · {orderInvoice.issued_by_name || "—"}</small>
                        </div>
                        <PaymentBadge status={orderInvoice.payment_status} />
                      </div>
                      <div className="dist-invoice-summary">
                        <span>مبلغ کل: <b>{toman(num(orderInvoice.total))}</b></span>
                        {num(orderInvoice.return_credit) > 0 && <span>اعتبار مرجوعی: <b>{toman(num(orderInvoice.return_credit))}</b></span>}
                        <span>مبلغ خالص: <b>{toman(num(orderInvoice.net_total))}</b></span>
                        <span>پرداخت‌شده: <b>{toman(num(orderInvoice.paid_amount))}</b></span>
                        <span>مانده: <b>{toman(num(orderInvoice.balance))}</b></span>
                      </div>
                    </>
                  ) : selectedOrder.status === "cancelled" ? (
                    <small className="dist-muted">برای سفارش لغوشده نمی‌توان صورت‌حساب صادر کرد.</small>
                  ) : (
                    <div className="dist-drawer-invoice-issue">
                      <small className="dist-muted">برای این سفارش هنوز صورت‌حسابی صادر نشده است.</small>
                      <button className="dist-btn dist-btn-primary" type="button" disabled={invoiceBusy} onClick={() => void handleIssueInvoice(selectedOrder)}>
                        {invoiceBusy ? "در حال صدور..." : "صدور صورت‌حساب"}
                      </button>
                    </div>
                  )}
                  {orderPayments.length > 0 && (
                    <div className="dist-order-payments">
                      {orderPayments.map((payment) => (
                        <div className="dist-order-item" key={payment.id}>
                          <div>
                            <b>{toman(num(payment.amount))} · {payment.method_display || payment.method}</b>
                            <small>{dateTimeLabel(payment.paid_at || payment.created_at)}{payment.reference ? " · " + payment.reference : ""}{payment.recorded_by_name ? " · " + payment.recorded_by_name : ""}</small>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                  {selectedOrder.status !== "cancelled" && (!orderInvoice || num(orderInvoice.balance) > 0) && (
                    <form className="dist-payment-form" onSubmit={(event) => void handleRecordPayment(selectedOrder, event)}>
                      <div className="dist-form-grid">
                        <label className="dist-form-label">مبلغ پرداخت (تومان)
                          <input value={payAmount} onChange={(event) => setPayAmount(event.target.value)} inputMode="decimal" dir="ltr" placeholder="مثلاً 500000" />
                        </label>
                        <label className="dist-form-label">روش پرداخت
                          <select value={payMethod} onChange={(event) => setPayMethod(event.target.value as DistributorPaymentMethod)}>
                            <option value="cash">نقدی</option>
                            <option value="card">کارت‌خوان</option>
                            <option value="transfer">حواله/کارت‌به‌کارت</option>
                            <option value="cheque">چک</option>
                            <option value="other">سایر</option>
                          </select>
                        </label>
                      </div>
                      <label className="dist-form-label">کد پیگیری یا مرجع
                        <input value={payReference} onChange={(event) => setPayReference(event.target.value)} placeholder="شماره تراکنش، چک یا حواله" />
                      </label>
                      <label className="dist-form-label">توضیح
                        <input value={payNote} onChange={(event) => setPayNote(event.target.value)} placeholder="توضیح اختیاری" />
                      </label>
                      {payError && <div className="dist-inv-error">{payError}</div>}
                      <button className="dist-btn dist-btn-primary dist-btn-full" type="submit" disabled={payBusy}>{payBusy ? "در حال ثبت..." : "ثبت پرداخت"}</button>
                    </form>
                  )}
                  {orderInvoice && num(orderInvoice.balance) <= 0 && (
                    <small className="dist-muted">این سفارش تسویه شده است.</small>
                  )}
                </>
              )}
            </div>
            <div className="dist-drawer-block">
              <h3>تاریخچه وضعیت</h3>
              <div className="dist-timeline">
                {selectedOrder.events.map((event) => (
                  <div className="dist-timeline-item" key={event.id}>
                    <i />
                    <div>
                      <b>{ORDER_STATUS_LABEL[event.to_status] || event.to_status}</b>
                      <small>{dateTimeLabel(event.created_at)} · {event.actor_name || "سیستم"}{event.note ? " · " + event.note : ""}</small>
                    </div>
                  </div>
                ))}
                {selectedOrder.events.length === 0 && <small className="dist-muted">هنوز رویدادی ثبت نشده است.</small>}
              </div>
            </div>
            <div className="dist-drawer-actions">
              {selectedNextAction && (
                <button
                  className="dist-btn dist-btn-primary"
                  disabled={orderBusy === selectedOrder.id}
                  onClick={() => void changeOrderStatus(selectedOrder, selectedNextAction.status)}
                >
                  {orderBusy === selectedOrder.id ? "در حال ثبت..." : selectedNextAction.label} <ArrowLeft size={15} />
                </button>
              )}
              {CANCELLABLE_STATUSES.has(selectedOrder.status) && (
                <button
                  className="dist-btn dist-btn-danger"
                  disabled={orderBusy === selectedOrder.id}
                  onClick={() => void changeOrderStatus(selectedOrder, "cancelled")}
                >
                  لغو سفارش
                </button>
              )}
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}

function Metric({ icon, label, value, note, tone }: { icon: ReactNode; label: string; value: string; note: string; tone: string }) {
  return <div className="dist-metric"><span className={"dist-metric-icon " + tone}>{icon}</span><small>{label}</small><b>{value}</b><p>{note}</p></div>;
}

function Status({ status }: { status: string }) {
  const cls = status === "delivered" ? "success" : status === "cancelled" ? "danger" : status === "pending" ? "warning" : status === "processing" || status === "shipped" ? "copper" : "neutral";
  return <span className={"dist-status " + cls}><i />{ORDER_STATUS_LABEL[status] || status}</span>;
}

function PaymentBadge({ status }: { status: string }) {
  const cls = status === "paid" ? "success" : status === "partial" ? "warning" : "neutral";
  return <span className={"dist-status " + cls}><i />{PAYMENT_STATUS_LABEL[status] || status}</span>;
}

function OrderRow({ order, busy, onOpen, onAdvance }: { order: DistributorOrder; busy: boolean; onOpen: () => void; onAdvance: () => void }) {
  const nextAction = ORDER_NEXT[order.status];
  return (
    <div className="dist-order-row">
      <button className="dist-order-info" onClick={onOpen}>
        <span className="dist-order-symbol"><PackageCheck size={17} /></span>
        <span><b>{order.cafe_name}</b><small>{order.order_number} · {dateTimeLabel(order.created_at)}</small></span>
      </button>
      <div className="dist-order-meta"><Status status={order.status} /><b>{toman(num(order.total))}</b></div>
      <button className="dist-order-next" disabled={!nextAction || busy} onClick={onAdvance}>
        {nextAction ? nextAction.label : "بسته‌شده"} <ArrowLeft size={13} />
      </button>
    </div>
  );
}

function Empty({ title, desc }: { title: string; desc: string }) {
  return <div className="dist-empty"><span><ClipboardList size={21} /></span><b>{title}</b><p>{desc}</p></div>;
}
