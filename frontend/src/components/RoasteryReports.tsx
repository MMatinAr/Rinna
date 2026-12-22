import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { BarChart3, Boxes, Download, Package, RefreshCw, ShoppingBag, Wallet } from "lucide-react";
import { notifyError, notifySuccess } from "../utils/alerts";
import {
  downloadRoasteryReport,
  getRoasteryInventoryReport,
  getRoasteryOutstandingReport,
  getRoasterySalesReport,
  type RoasteryInventoryReport,
  type RoasteryOutstandingReport,
  type RoasteryReportKind,
  type RoasterySalesReport,
} from "../services/roasteryOperationsApi";

type ReportTab = "sales" | "inventory" | "outstanding";

const fa = (value: number) => new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 3 }).format(value);
const num = (value: string | number | null | undefined) => Number(value ?? 0);
const toman = (value: number) => fa(Math.round(value)) + " تومان";
const toEnglishDigits = (value: string) => value
  .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
  .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));
const dateLabel = (value?: string | null) => {
  if (!value) return "—";
  const date = new Date(value.length <= 10 ? value + "T00:00:00" : value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium" }).format(date);
};
const buyerTypeLabel = (value: string) => value === "cafe" ? "کافه" : "مشتری";
const orderStatusLabel = (value: string) => ({ registered: "ثبت‌شده", processing: "در حال آماده‌سازی", shipped: "ارسال‌شده", delivered: "تحویل‌شده", cancelled: "لغوشده" } as Record<string, string>)[value] || value;
const paymentStatusLabel = (value: string) => ({ unpaid: "پرداخت‌نشده", paid: "پرداخت‌شده", refunded: "بازپرداخت‌شده" } as Record<string, string>)[value] || value;

export default function RoasteryReports() {
  const [tab, setTab] = useState<ReportTab>("sales");
  const [exporting, setExporting] = useState<string | null>(null);

  const [salesFrom, setSalesFrom] = useState("");
  const [salesTo, setSalesTo] = useState("");
  const [sales, setSales] = useState<RoasterySalesReport | null>(null);
  const [appliedSales, setAppliedSales] = useState<{ from?: string; to?: string }>({});
  const [salesLoading, setSalesLoading] = useState(false);
  const [salesError, setSalesError] = useState("");

  const [invLow, setInvLow] = useState("all");
  const [invSearch, setInvSearch] = useState("");
  const [invThreshold, setInvThreshold] = useState("");
  const [inv, setInv] = useState<RoasteryInventoryReport | null>(null);
  const [appliedInv, setAppliedInv] = useState<{ low: string; search: string; threshold?: number }>({ low: "all", search: "" });
  const [invLoading, setInvLoading] = useState(false);
  const [invError, setInvError] = useState("");

  const [outstanding, setOutstanding] = useState<RoasteryOutstandingReport | null>(null);
  const [outstandingLoading, setOutstandingLoading] = useState(false);
  const [outstandingError, setOutstandingError] = useState("");

  const runSales = async (from = salesFrom, to = salesTo) => {
    if (salesLoading) return;
    setSalesLoading(true);
    setSalesError("");
    try {
      const report = await getRoasterySalesReport(from.trim() || undefined, to.trim() || undefined);
      setSales(report);
      setAppliedSales({ from: from.trim() || undefined, to: to.trim() || undefined });
    } catch (error) {
      setSalesError(error instanceof Error ? error.message : "دریافت گزارش فروش ناموفق بود.");
    } finally {
      setSalesLoading(false);
    }
  };

  const runInventory = async (low = invLow, search = invSearch, rawThreshold = invThreshold) => {
    if (invLoading) return;
    const normalized = toEnglishDigits(rawThreshold).trim();
    let threshold: number | undefined;
    if (normalized !== "") {
      threshold = Number(normalized);
      if (!Number.isInteger(threshold) || threshold < 0) {
        setInvError("حد موجودی کم باید عدد صحیح نامنفی باشد.");
        return;
      }
    }
    setInvLoading(true);
    setInvError("");
    try {
      const lowStock = low === "low" ? true : low === "ok" ? false : undefined;
      const report = await getRoasteryInventoryReport({ low_stock: lowStock, search, threshold });
      setInv(report);
      setAppliedInv({ low, search: search.trim(), threshold });
    } catch (error) {
      setInvError(error instanceof Error ? error.message : "دریافت گزارش موجودی ناموفق بود.");
    } finally {
      setInvLoading(false);
    }
  };

  const runOutstanding = async () => {
    if (outstandingLoading) return;
    setOutstandingLoading(true);
    setOutstandingError("");
    try {
      setOutstanding(await getRoasteryOutstandingReport());
    } catch (error) {
      setOutstandingError(error instanceof Error ? error.message : "دریافت گزارش مطالبات ناموفق بود.");
    } finally {
      setOutstandingLoading(false);
    }
  };

  useEffect(() => { void runSales(); }, []);

  const switchTab = (next: ReportTab) => {
    setTab(next);
    if (next === "inventory" && !inv && !invLoading) void runInventory();
    if (next === "outstanding" && !outstanding && !outstandingLoading) void runOutstanding();
  };

  const exportReport = async (
    kind: RoasteryReportKind,
    params: Record<string, string | number | boolean | undefined | null>,
    format: "csv" | "xlsx"
  ) => {
    const key = `${kind}-${format}`;
    setExporting(key);
    try {
      await downloadRoasteryReport(kind, params, format);
      notifySuccess("خروجی گزارش آماده شد", "فایل گزارش در مرورگر ذخیره شد.");
    } catch (error) {
      notifyError("خروجی گزارش ناموفق بود", error instanceof Error ? error.message : "");
    } finally {
      setExporting(null);
    }
  };

  const salesExportParams = { from: appliedSales.from, to: appliedSales.to };
  const invExportParams = {
    low_stock: appliedInv.low === "low" ? true : appliedInv.low === "ok" ? false : undefined,
    search: appliedInv.search || undefined,
    threshold: appliedInv.threshold,
  };

  const submitSales = (event: FormEvent) => { event.preventDefault(); void runSales(); };
  const submitInventory = (event: FormEvent) => { event.preventDefault(); void runInventory(); };

  return <div className="rd-report-stack">
    <div className="rd-tabs" role="tablist">
      <button type="button" className={tab === "sales" ? "active" : ""} onClick={() => switchTab("sales")}><BarChart3 size={15} /> گزارش فروش</button>
      <button type="button" className={tab === "inventory" ? "active" : ""} onClick={() => switchTab("inventory")}><Boxes size={15} /> گزارش موجودی</button>
      <button type="button" className={tab === "outstanding" ? "active" : ""} onClick={() => switchTab("outstanding")}><Wallet size={15} /> گزارش مطالبات</button>
    </div>

    {tab === "sales" && <section className="rd-card">
      <div className="rd-card-heading">
        <div><h3>گزارش فروش</h3><p>فروش بازه انتخابی به تفکیک بسته فروش؛ سفارش‌های لغوشده در جمع محاسبه نمی‌شوند. اگر تاریخ خالی بماند، ۳۰ روز اخیر محاسبه می‌شود.</p></div>
      </div>
      <form className="rd-filter-bar" onSubmit={submitSales}>
        <label>از تاریخ<input type="date" dir="ltr" value={salesFrom} onChange={e => setSalesFrom(e.target.value)} /></label>
        <label>تا تاریخ<input type="date" dir="ltr" value={salesTo} onChange={e => setSalesTo(e.target.value)} /></label>
        <div className="rd-filter-actions">
          <button type="submit" className="rd-primary" disabled={salesLoading}><RefreshCw size={15} /> {salesLoading ? "در حال دریافت…" : "نمایش گزارش"}</button>
          <button type="button" className="rd-export-btn" disabled={exporting === "sales-csv"} onClick={() => void exportReport("sales", salesExportParams, "csv")}><Download size={15} /> CSV</button>
          <button type="button" className="rd-export-btn" disabled={exporting === "sales-xlsx"} onClick={() => void exportReport("sales", salesExportParams, "xlsx")}><Download size={15} /> Excel</button>
        </div>
      </form>
      {salesError && <p className="rd-inline-error">{salesError}</p>}
      {salesLoading && !sales && <div className="rd-empty">در حال دریافت گزارش…</div>}
      {sales && <>
        <div className="rd-report-period">بازه گزارش: {dateLabel(sales.from)} تا {dateLabel(sales.to)}</div>
        <div className="rd-kpis">
          <article><span className="rd-kpi-icon"><ShoppingBag /></span><small>سفارش‌های فعال</small><strong>{fa(sales.summary.order_count)}</strong><em>{fa(sales.summary.cancelled_count)} سفارش لغوشده</em></article>
          <article><span className="rd-kpi-icon"><Package /></span><small>اقلام فروخته‌شده</small><strong>{fa(sales.summary.item_quantity)}</strong><em>مجموع تعداد اقلام</em></article>
          <article><span className="rd-kpi-icon"><BarChart3 /></span><small>فروش کالا</small><strong>{toman(num(sales.summary.revenue))}</strong><em>هزینه ارسال: {toman(num(sales.summary.shipping))}</em></article>
          <article><span className="rd-kpi-icon"><Wallet /></span><small>جمع کل</small><strong>{toman(num(sales.summary.total))}</strong><em>با احتساب هزینه ارسال</em></article>
        </div>
        {sales.products.length
          ? <div className="rd-table-wrap"><table className="rd-table">
            <thead><tr><th>محصول</th><th>بسته</th><th>تعداد سفارش</th><th>تعداد فروش</th><th>درآمد</th></tr></thead>
            <tbody>{sales.products.map(row => <tr key={row.variant_id}>
              <td><b>{row.product_name}</b></td>
              <td>{row.package_size}</td>
              <td>{fa(row.order_count)}</td>
              <td>{fa(row.quantity)}</td>
              <td>{toman(num(row.revenue))}</td>
            </tr>)}</tbody>
          </table></div>
          : <div className="rd-empty">در این بازه فروشی ثبت نشده است.</div>}
      </>}
    </section>}

    {tab === "inventory" && <section className="rd-card">
      <div className="rd-card-heading">
        <div><h3>گزارش موجودی</h3><p>موجودی فعلی بسته‌های فروش همراه با ارزش موجودی و وضعیت کمبود.</p></div>
      </div>
      <form className="rd-filter-bar" onSubmit={submitInventory}>
        <label>کمبود موجودی<select value={invLow} onChange={e => setInvLow(e.target.value)}>
          <option value="all">همه بسته‌ها</option>
          <option value="low">فقط کم‌موجودها</option>
          <option value="ok">فقط موجودی مناسب</option>
        </select></label>
        <label>جست‌وجو<input value={invSearch} onChange={e => setInvSearch(e.target.value)} placeholder="نام یا کد محصول" /></label>
        <label>حد کمبود (اختیاری)<input inputMode="numeric" value={invThreshold} onChange={e => setInvThreshold(e.target.value)} placeholder="پیش‌فرض ۵" /></label>
        <div className="rd-filter-actions">
          <button type="submit" className="rd-primary" disabled={invLoading}><RefreshCw size={15} /> {invLoading ? "در حال دریافت…" : "نمایش گزارش"}</button>
          <button type="button" className="rd-export-btn" disabled={exporting === "inventory-csv"} onClick={() => void exportReport("inventory", invExportParams, "csv")}><Download size={15} /> CSV</button>
          <button type="button" className="rd-export-btn" disabled={exporting === "inventory-xlsx"} onClick={() => void exportReport("inventory", invExportParams, "xlsx")}><Download size={15} /> Excel</button>
        </div>
      </form>
      {invError && <p className="rd-inline-error">{invError}</p>}
      {invLoading && !inv && <div className="rd-empty">در حال دریافت گزارش…</div>}
      {inv && <>
        <div className="rd-report-period">حد کمبود موجودی: {fa(inv.low_stock_threshold)} عدد</div>
        <div className="rd-kpis">
          <article><span className="rd-kpi-icon"><Boxes /></span><small>بسته‌های فروش</small><strong>{fa(inv.summary.variant_count)}</strong><em>مطابق فیلتر فعلی</em></article>
          <article><span className="rd-kpi-icon"><Package /></span><small>جمع تعداد موجودی</small><strong>{fa(inv.summary.total_units)}</strong><em>مجموع موجودی بسته‌ها</em></article>
          <article><span className="rd-kpi-icon"><ShoppingBag /></span><small>بسته‌های کم‌موجود</small><strong>{fa(inv.summary.low_stock_count)}</strong><em>موجودی برابر یا کمتر از حد</em></article>
          <article><span className="rd-kpi-icon"><Wallet /></span><small>ارزش موجودی</small><strong>{toman(num(inv.summary.stock_value))}</strong><em>قیمت × موجودی</em></article>
        </div>
        {inv.variants.length
          ? <div className="rd-table-wrap"><table className="rd-table">
            <thead><tr><th>محصول</th><th>بسته</th><th>موجودی</th><th>قیمت</th><th>ارزش موجودی</th><th>وضعیت</th></tr></thead>
            <tbody>{inv.variants.map(row => <tr key={row.variant_id}>
              <td><b>{row.product_name}</b><small>{row.product_code || "—"}</small></td>
              <td>{row.package_size}</td>
              <td>{fa(row.stock_quantity)}</td>
              <td>{toman(num(row.price))}</td>
              <td>{toman(num(row.stock_value))}</td>
              <td><span className={row.is_low_stock ? "rd-status low" : "rd-status active"}>{row.is_low_stock ? "کمبود" : "مناسب"}{!row.is_active ? " · غیرفعال" : ""}</span></td>
            </tr>)}</tbody>
          </table></div>
          : <div className="rd-empty">بسته‌ای با این فیلترها پیدا نشد.</div>}
      </>}
    </section>}

    {tab === "outstanding" && <>
      <section className="rd-card">
        <div className="rd-card-heading">
          <div><h3>گزارش مطالبات</h3><p>سفارش‌های لغونشده‌ای که هنوز پرداخت‌شده نیستند، به تفکیک خریدار.</p></div>
        </div>
        <div className="rd-filter-bar">
          <div className="rd-filter-actions">
            <button type="button" className="rd-primary" disabled={outstandingLoading} onClick={() => void runOutstanding()}><RefreshCw size={15} /> {outstandingLoading ? "در حال دریافت…" : "به‌روزرسانی گزارش"}</button>
            <button type="button" className="rd-export-btn" disabled={exporting === "outstanding-csv"} onClick={() => void exportReport("outstanding", {}, "csv")}><Download size={15} /> CSV</button>
            <button type="button" className="rd-export-btn" disabled={exporting === "outstanding-xlsx"} onClick={() => void exportReport("outstanding", {}, "xlsx")}><Download size={15} /> Excel</button>
          </div>
        </div>
        {outstandingError && <p className="rd-inline-error">{outstandingError}</p>}
        {outstandingLoading && !outstanding && <div className="rd-empty">در حال دریافت گزارش…</div>}
        {outstanding && <>
          <div className="rd-kpis">
            <article><span className="rd-kpi-icon"><ShoppingBag /></span><small>سفارش پرداخت‌نشده</small><strong>{fa(outstanding.summary.order_count)}</strong><em>سفارش‌های لغونشده</em></article>
            <article><span className="rd-kpi-icon"><Package /></span><small>خریدار بدهکار</small><strong>{fa(outstanding.summary.buyer_count)}</strong><em>کافه‌ها و مشتریان</em></article>
            <article><span className="rd-kpi-icon"><Wallet /></span><small>جمع مطالبات</small><strong>{toman(num(outstanding.summary.outstanding))}</strong><em>مبلغ قابل دریافت</em></article>
          </div>
          {outstanding.buyers.length
            ? <div className="rd-table-wrap"><table className="rd-table">
              <thead><tr><th>نوع خریدار</th><th>نام خریدار</th><th>تعداد سفارش</th><th>مانده</th></tr></thead>
              <tbody>{outstanding.buyers.map((row, index) => <tr key={`${row.buyer_type}-${row.buyer_id ?? row.buyer_name}-${index}`}>
                <td><span className="rd-status draft">{buyerTypeLabel(row.buyer_type)}</span></td>
                <td><b>{row.buyer_name || "—"}</b></td>
                <td>{fa(row.order_count)}</td>
                <td>{toman(num(row.outstanding))}</td>
              </tr>)}</tbody>
            </table></div>
            : <div className="rd-empty">در حال حاضر مطالبه پرداخت‌نشده‌ای وجود ندارد.</div>}
        </>}
      </section>
      {outstanding && outstanding.orders.length > 0 && <section className="rd-card">
        <div className="rd-card-heading">
          <div><h3>سفارش‌های پرداخت‌نشده</h3><p>جزئیات سفارش‌هایی که در جمع مطالبات محاسبه شده‌اند.</p></div>
        </div>
        <div className="rd-table-wrap"><table className="rd-table">
          <thead><tr><th>شماره سفارش</th><th>خریدار</th><th>وضعیت سفارش</th><th>وضعیت پرداخت</th><th>مبلغ</th><th>تاریخ ثبت</th></tr></thead>
          <tbody>{outstanding.orders.map((row, index) => <tr key={`${row.order_number}-${index}`}>
            <td><b>{row.order_number}</b></td>
            <td>{row.buyer_name || "—"}<small>{buyerTypeLabel(row.buyer_type)}</small></td>
            <td>{orderStatusLabel(row.order_status)}</td>
            <td>{paymentStatusLabel(row.payment_status)}</td>
            <td>{toman(num(row.total_price))}</td>
            <td><small>{dateLabel(row.created_at)}</small></td>
          </tr>)}</tbody>
        </table></div>
      </section>}
    </>}
  </div>;
}
