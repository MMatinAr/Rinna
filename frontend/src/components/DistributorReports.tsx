import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { AlertTriangle, BarChart3, Boxes, CalendarDays, CheckCircle2, Download, RefreshCw, Wallet } from "lucide-react";
import { notifyError, notifySuccess } from "../utils/alerts";
import {
  downloadDistributorReport,
  getDistributorInventoryReport,
  getDistributorOutstandingReport,
  getDistributorSalesReport,
  type InventoryReport,
  type OutstandingReport,
  type ReportKind,
  type SalesReport,
} from "../services/distributorApi";

type ReportTab = "sales" | "inventory" | "outstanding";

const UNIT_LABELS: Record<string, string> = {
  gram: "گرم",
  kilogram: "کیلوگرم",
  milliliter: "میلی‌لیتر",
  liter: "لیتر",
  piece: "عدد",
};

const ORDER_STATUS_LABELS: Record<string, string> = {
  pending: "در انتظار تأیید",
  accepted: "تأییدشده",
  processing: "در حال آماده‌سازی",
  shipped: "ارسال‌شده",
  delivered: "تحویل‌شده",
  cancelled: "لغوشده",
};

const PAYMENT_STATUS_LABELS: Record<string, string> = {
  unpaid: "پرداخت‌نشده",
  partial: "پرداخت ناقص",
  paid: "پرداخت‌شده",
};

const fa = (value: number) => new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 3 }).format(value);
const num = (value: string | number | null | undefined) => Number(value ?? 0);
const toman = (value: number) => fa(Math.round(value)) + " تومان";
const unitLabel = (unit?: string) => UNIT_LABELS[unit || ""] || unit || "";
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

export default function DistributorReports() {
  const [tab, setTab] = useState<ReportTab>("sales");
  const [exporting, setExporting] = useState<string | null>(null);

  const [salesFrom, setSalesFrom] = useState("");
  const [salesTo, setSalesTo] = useState("");
  const [sales, setSales] = useState<SalesReport | null>(null);
  const [appliedSales, setAppliedSales] = useState<{ from?: string; to?: string }>({});
  const [salesLoading, setSalesLoading] = useState(false);
  const [salesError, setSalesError] = useState("");

  const [invLow, setInvLow] = useState("all");
  const [invSearch, setInvSearch] = useState("");
  const [inv, setInv] = useState<InventoryReport | null>(null);
  const [appliedInv, setAppliedInv] = useState({ low: "all", search: "" });
  const [invLoading, setInvLoading] = useState(false);
  const [invError, setInvError] = useState("");

  const [termDays, setTermDays] = useState("30");
  const [outstanding, setOutstanding] = useState<OutstandingReport | null>(null);
  const [appliedTerm, setAppliedTerm] = useState<number | undefined>(30);
  const [outstandingLoading, setOutstandingLoading] = useState(false);
  const [outstandingError, setOutstandingError] = useState("");

  const runSales = async (from = salesFrom, to = salesTo) => {
    if (salesLoading) return;
    setSalesLoading(true);
    setSalesError("");
    try {
      const report = await getDistributorSalesReport(from.trim() || undefined, to.trim() || undefined);
      setSales(report);
      setAppliedSales({ from: from.trim() || undefined, to: to.trim() || undefined });
    } catch (error) {
      setSalesError(error instanceof Error ? error.message : "دریافت گزارش فروش ناموفق بود.");
    } finally {
      setSalesLoading(false);
    }
  };

  const runInventory = async (low = invLow, search = invSearch) => {
    if (invLoading) return;
    setInvLoading(true);
    setInvError("");
    try {
      const lowStock = low === "low" ? true : low === "ok" ? false : undefined;
      const report = await getDistributorInventoryReport({ low_stock: lowStock, search });
      setInv(report);
      setAppliedInv({ low, search });
    } catch (error) {
      setInvError(error instanceof Error ? error.message : "دریافت گزارش موجودی ناموفق بود.");
    } finally {
      setInvLoading(false);
    }
  };

  const runOutstanding = async (rawTerm = termDays) => {
    if (outstandingLoading) return;
    const normalized = toEnglishDigits(rawTerm).trim();
    const parsed = normalized === "" ? 30 : Number(normalized);
    if (!Number.isInteger(parsed) || parsed < 0) {
      setOutstandingError("مهلت پرداخت باید عدد صحیح نامنفی باشد.");
      return;
    }
    setOutstandingLoading(true);
    setOutstandingError("");
    try {
      const report = await getDistributorOutstandingReport(parsed);
      setOutstanding(report);
      setAppliedTerm(parsed);
    } catch (error) {
      setOutstandingError(error instanceof Error ? error.message : "دریافت گزارش مطالبات ناموفق بود.");
    } finally {
      setOutstandingLoading(false);
    }
  };

  useEffect(() => {
    void runSales();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const switchTab = (next: ReportTab) => {
    setTab(next);
    if (next === "sales") void runSales();
    else if (next === "inventory") void runInventory();
    else void runOutstanding();
  };

  const submitSales = (event: FormEvent) => {
    event.preventDefault();
    void runSales();
  };
  const submitInventory = (event: FormEvent) => {
    event.preventDefault();
    void runInventory();
  };
  const submitOutstanding = (event: FormEvent) => {
    event.preventDefault();
    void runOutstanding();
  };

  const exportReport = async (kind: ReportKind, params: Record<string, string | number | boolean | undefined>, format: "csv" | "xlsx") => {
    const key = `${kind}-${format}`;
    setExporting(key);
    try {
      await downloadDistributorReport(kind, params, format);
      notifySuccess(`خروجی ${format === "csv" ? "CSV" : "Excel"} گزارش آماده شد.`);
    } catch (error) {
      notifyError(error instanceof Error ? error.message : "دریافت خروجی گزارش ناموفق بود.");
    } finally {
      setExporting(null);
    }
  };

  const salesExportParams = { from: appliedSales.from || undefined, to: appliedSales.to || undefined };
  const invExportParams = {
    low_stock: appliedInv.low === "low" ? true : appliedInv.low === "ok" ? false : undefined,
    search: appliedInv.search.trim() || undefined,
  };
  const outstandingExportParams = { term_days: appliedTerm };

  return (
    <div className="dist-reports-workspace">
      <div className="dist-report-tabs">
        <button type="button" className={tab === "sales" ? "active" : ""} onClick={() => switchTab("sales")}><BarChart3 size={16} /> گزارش فروش</button>
        <button type="button" className={tab === "inventory" ? "active" : ""} onClick={() => switchTab("inventory")}><Boxes size={16} /> گزارش موجودی</button>
        <button type="button" className={tab === "outstanding" ? "active" : ""} onClick={() => switchTab("outstanding")}><Wallet size={16} /> گزارش مطالبات</button>
      </div>

      {tab === "sales" && (
        <>
          <form className="dist-report-filters" onSubmit={submitSales}>
            <label>از تاریخ<input type="date" dir="ltr" value={salesFrom} onChange={(event) => setSalesFrom(event.target.value)} /></label>
            <label>تا تاریخ<input type="date" dir="ltr" value={salesTo} onChange={(event) => setSalesTo(event.target.value)} /></label>
            <button type="submit" className="dist-btn dist-btn-primary" disabled={salesLoading}><RefreshCw size={15} /> {salesLoading ? "در حال دریافت..." : "نمایش گزارش"}</button>
            <div className="dist-report-export">
              <button type="button" className="dist-btn dist-btn-outline" disabled={exporting === "sales-csv"} onClick={() => void exportReport("sales", salesExportParams, "csv")}><Download size={15} /> CSV</button>
              <button type="button" className="dist-btn dist-btn-outline" disabled={exporting === "sales-xlsx"} onClick={() => void exportReport("sales", salesExportParams, "xlsx")}><Download size={15} /> Excel</button>
            </div>
          </form>
          {salesError && <div className="dist-report-error"><AlertTriangle size={16} />{salesError}</div>}
          {salesLoading && !sales && <div className="dist-empty"><b>در حال دریافت گزارش فروش...</b></div>}
          {sales && (
            <>
              <div className="dist-report-range"><CalendarDays size={15} /> بازه گزارش: {isoDateLabel(sales.from)} تا {isoDateLabel(sales.to)}</div>
              <div className="dist-inventory-stats dist-report-stats">
                <div><small>سفارش‌های فعال بازه</small><b>{fa(sales.summary.order_count)}</b></div>
                <div><small>سفارش‌های لغوشده</small><b>{fa(sales.summary.cancelled_count)}</b></div>
                <div><small>مجموع فروش</small><b>{toman(num(sales.summary.total))}</b></div>
                <div><small>جمع اقلام فروش‌رفته</small><b>{fa(num(sales.summary.item_quantity))} <small>واحد</small></b></div>
              </div>
              <div className="dist-info-note"><CheckCircle2 size={16} /><span>جمع جزء سفارش‌ها: {toman(num(sales.summary.subtotal))} · هزینه ارسال: {toman(num(sales.summary.shipping))}</span></div>
              <section className="dist-panel dist-table-panel">
                <div className="dist-panel-head dist-panel-padded"><div><span className="dist-eyebrow">SALES BY PRODUCT</span><h2>فروش به تفکیک محصول</h2></div></div>
                <div className="dist-table-scroll">
                  <table className="dist-table">
                    <thead><tr><th>محصول</th><th>کد کالا</th><th>بسته</th><th>تعداد سفارش</th><th>مقدار فروش</th><th>درآمد</th></tr></thead>
                    <tbody>
                      {sales.products.map((row) => (
                        <tr key={row.product_id}>
                          <td data-label="محصول"><b>{row.product_name}</b></td>
                          <td data-label="کد کالا">{row.sku}</td>
                          <td data-label="بسته">{row.package_label || "—"}</td>
                          <td data-label="تعداد سفارش">{fa(row.order_count)}</td>
                          <td data-label="مقدار فروش">{fa(num(row.quantity))}</td>
                          <td data-label="درآمد" className="dist-price-cell">{toman(num(row.revenue))}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {sales.products.length === 0 && <div className="dist-empty"><b>در این بازه فروشی ثبت نشده است.</b><p>بازه تاریخ را تغییر بده یا پس از ثبت سفارش جدید دوباره گزارش را بگیر.</p></div>}
                </div>
              </section>
              <section className="dist-panel dist-table-panel">
                <div className="dist-panel-head dist-panel-padded"><div><span className="dist-eyebrow">SALES BY CAFE</span><h2>فروش به تفکیک کافه</h2></div></div>
                <div className="dist-table-scroll">
                  <table className="dist-table">
                    <thead><tr><th>کافه</th><th>تعداد سفارش</th><th>جمع جزء</th><th>مبلغ کل</th></tr></thead>
                    <tbody>
                      {sales.cafes.map((row) => (
                        <tr key={row.cafe_id}>
                          <td data-label="کافه"><b>{row.cafe_name}</b></td>
                          <td data-label="تعداد سفارش">{fa(row.order_count)}</td>
                          <td data-label="جمع جزء">{toman(num(row.subtotal))}</td>
                          <td data-label="مبلغ کل" className="dist-price-cell">{toman(num(row.total))}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {sales.cafes.length === 0 && <div className="dist-empty"><b>کافه‌ای در این بازه خرید ثبت نکرده است.</b></div>}
                </div>
              </section>
            </>
          )}
        </>
      )}

      {tab === "inventory" && (
        <>
          <form className="dist-report-filters" onSubmit={submitInventory}>
            <label>جست‌وجوی کالا<input value={invSearch} onChange={(event) => setInvSearch(event.target.value)} placeholder="نام، کد کالا یا دسته..." /></label>
            <label>وضعیت موجودی
              <select value={invLow} onChange={(event) => setInvLow(event.target.value)}>
                <option value="all">همه کالاها</option>
                <option value="low">فقط کم‌موجودها</option>
                <option value="ok">بدون کمبود</option>
              </select>
            </label>
            <button type="submit" className="dist-btn dist-btn-primary" disabled={invLoading}><RefreshCw size={15} /> {invLoading ? "در حال دریافت..." : "نمایش گزارش"}</button>
            <div className="dist-report-export">
              <button type="button" className="dist-btn dist-btn-outline" disabled={exporting === "inventory-csv"} onClick={() => void exportReport("inventory", invExportParams, "csv")}><Download size={15} /> CSV</button>
              <button type="button" className="dist-btn dist-btn-outline" disabled={exporting === "inventory-xlsx"} onClick={() => void exportReport("inventory", invExportParams, "xlsx")}><Download size={15} /> Excel</button>
            </div>
          </form>
          {invError && <div className="dist-report-error"><AlertTriangle size={16} />{invError}</div>}
          {invLoading && !inv && <div className="dist-empty"><b>در حال دریافت گزارش موجودی...</b></div>}
          {inv && (
            <>
              <div className="dist-inventory-stats dist-report-stats">
                <div><small>تعداد کالاها</small><b>{fa(inv.summary.product_count)}</b></div>
                <div><small>کم‌موجود</small><b className="dist-warn-number">{fa(inv.summary.low_stock_count)}</b></div>
                <div><small>ناموجود</small><b className="dist-warn-number">{fa(inv.summary.out_of_stock_count)}</b></div>
                <div><small>موجودی قابل فروش</small><b>{fa(num(inv.summary.total_available))} <small>واحد</small></b></div>
              </div>
              <div className="dist-info-note"><Wallet size={16} /><span>ارزش موجودی انبار بر اساس قیمت فروش: {toman(num(inv.summary.stock_value))}</span></div>
              <section className="dist-panel dist-table-panel">
                <div className="dist-panel-head dist-panel-padded"><div><span className="dist-eyebrow">INVENTORY STATUS</span><h2>وضعیت موجودی کالاها</h2></div></div>
                <div className="dist-table-scroll">
                  <table className="dist-table">
                    <thead><tr><th>محصول</th><th>دسته</th><th>قیمت</th><th>فیزیکی</th><th>رزرو</th><th>قابل فروش</th><th>آستانه هشدار</th><th>وضعیت</th><th>ارزش موجودی</th></tr></thead>
                    <tbody>
                      {inv.products.map((row) => (
                        <tr key={row.product_id}>
                          <td data-label="محصول">
                            <b>{row.product_name}</b>
                            <small className="dist-subcell">{row.sku} · {row.package_label || "—"}</small>
                          </td>
                          <td data-label="دسته">{row.category || "—"}</td>
                          <td data-label="قیمت">{toman(num(row.price))}<small className="dist-subcell">{unitLabel(row.unit)}</small></td>
                          <td data-label="فیزیکی">{fa(num(row.stock_quantity))}</td>
                          <td data-label="رزرو">{fa(num(row.reserved_quantity))}</td>
                          <td data-label="قابل فروش"><b className={row.is_low_stock ? "dist-inv-low" : "dist-inv-available"}>{fa(num(row.available_quantity))}</b></td>
                          <td data-label="آستانه هشدار">{fa(num(row.low_stock_threshold))}</td>
                          <td data-label="وضعیت">
                            {!row.is_active
                              ? <span className="dist-status neutral"><i />غیرفعال</span>
                              : row.is_out_of_stock
                                ? <span className="dist-status danger"><i />ناموجود</span>
                                : row.is_low_stock
                                  ? <span className="dist-status warning"><i />کم‌موجود</span>
                                  : <span className="dist-status success"><i />مناسب</span>}
                          </td>
                          <td data-label="ارزش موجودی" className="dist-price-cell">{toman(num(row.stock_value))}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {inv.products.length === 0 && <div className="dist-empty"><b>کالایی با این فیلتر پیدا نشد.</b><p>فیلتر موجودی یا عبارت جست‌وجو را تغییر بده.</p></div>}
                </div>
              </section>
            </>
          )}
        </>
      )}

      {tab === "outstanding" && (
        <>
          <form className="dist-report-filters" onSubmit={submitOutstanding}>
            <label>مهلت پرداخت (روز)<input type="text" inputMode="numeric" dir="ltr" value={termDays} onChange={(event) => setTermDays(toEnglishDigits(event.target.value).replace(/[^0-9]/g, ""))} placeholder="۳۰" /></label>
            <button type="submit" className="dist-btn dist-btn-primary" disabled={outstandingLoading}><RefreshCw size={15} /> {outstandingLoading ? "در حال دریافت..." : "نمایش گزارش"}</button>
            <div className="dist-report-export">
              <button type="button" className="dist-btn dist-btn-outline" disabled={exporting === "outstanding-csv"} onClick={() => void exportReport("outstanding", outstandingExportParams, "csv")}><Download size={15} /> CSV</button>
              <button type="button" className="dist-btn dist-btn-outline" disabled={exporting === "outstanding-xlsx"} onClick={() => void exportReport("outstanding", outstandingExportParams, "xlsx")}><Download size={15} /> Excel</button>
            </div>
          </form>
          {outstandingError && <div className="dist-report-error"><AlertTriangle size={16} />{outstandingError}</div>}
          {outstandingLoading && !outstanding && <div className="dist-empty"><b>در حال دریافت گزارش مطالبات...</b></div>}
          {outstanding && (
            <>
              <div className="dist-report-range"><CalendarDays size={15} /> وضعیت تا تاریخ {isoDateLabel(outstanding.as_of)} · مهلت پرداخت {fa(outstanding.term_days)} روز</div>
              <div className="dist-inventory-stats dist-report-stats">
                <div><small>مانده مطالبات</small><b className="dist-warn-number">{toman(num(outstanding.summary.outstanding))}</b></div>
                <div><small>مبلغ پرداخت‌شده</small><b>{toman(num(outstanding.summary.paid_amount))}</b></div>
                <div><small>سفارش‌های دارای مانده</small><b>{fa(outstanding.summary.order_count)} <small>سفارش</small></b></div>
                <div><small>مطالبات سررسیدگذشته</small><b className="dist-warn-number">{toman(num(outstanding.summary.overdue_amount))}</b></div>
              </div>
              <div className="dist-info-note"><Wallet size={16} /><span>مبلغ خالص {toman(num(outstanding.summary.net_total))} · تعداد کافه‌های بدهکار {fa(outstanding.summary.cafe_count)} · سفارش‌های معوق {fa(outstanding.summary.overdue_count)}</span></div>
              <section className="dist-panel dist-table-panel">
                <div className="dist-panel-head dist-panel-padded"><div><span className="dist-eyebrow">BALANCE BY CAFE</span><h2>مانده حساب کافه‌ها</h2></div></div>
                <div className="dist-table-scroll">
                  <table className="dist-table">
                    <thead><tr><th>کافه</th><th>تعداد سفارش</th><th>مبلغ خالص</th><th>پرداخت‌شده</th><th>مانده</th><th>مبلغ معوق</th></tr></thead>
                    <tbody>
                      {outstanding.cafes.map((row) => (
                        <tr key={row.cafe_id}>
                          <td data-label="کافه"><b>{row.cafe_name}</b></td>
                          <td data-label="تعداد سفارش">{fa(row.order_count)}</td>
                          <td data-label="مبلغ خالص">{toman(num(row.net_total))}</td>
                          <td data-label="پرداخت‌شده">{toman(num(row.paid_amount))}</td>
                          <td data-label="مانده" className="dist-price-cell">{toman(num(row.balance))}</td>
                          <td data-label="مبلغ معوق"><b className={num(row.overdue_amount) > 0 ? "dist-inv-low" : ""}>{toman(num(row.overdue_amount))}</b></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {outstanding.cafes.length === 0 && <div className="dist-empty"><b>مانده حسابی ثبت نشده است.</b><p>برای سفارش‌های دارای مانده، این بخش بدهی هر کافه را نشان می‌دهد.</p></div>}
                </div>
              </section>
              <section className="dist-panel dist-table-panel">
                <div className="dist-panel-head dist-panel-padded"><div><span className="dist-eyebrow">OUTSTANDING ORDERS</span><h2>جزئیات سفارش‌های دارای مانده</h2></div></div>
                <div className="dist-table-scroll">
                  <table className="dist-table">
                    <thead><tr><th>شماره سفارش</th><th>کافه</th><th>وضعیت سفارش</th><th>وضعیت پرداخت</th><th>شماره فاکتور</th><th>مبلغ خالص</th><th>پرداخت‌شده</th><th>مانده</th><th>سررسید</th><th>وضعیت سررسید</th></tr></thead>
                    <tbody>
                      {outstanding.orders.map((row) => (
                        <tr key={row.order_id}>
                          <td data-label="شماره سفارش"><b className="dist-order-code">{row.order_number}</b></td>
                          <td data-label="کافه">{row.cafe_name}</td>
                          <td data-label="وضعیت سفارش">{ORDER_STATUS_LABELS[row.status] || row.status}</td>
                          <td data-label="وضعیت پرداخت">{PAYMENT_STATUS_LABELS[row.payment_status] || row.payment_status}</td>
                          <td data-label="شماره فاکتور">{row.invoice_number || "—"}</td>
                          <td data-label="مبلغ خالص">{toman(num(row.net_total))}</td>
                          <td data-label="پرداخت‌شده">{toman(num(row.paid_amount))}</td>
                          <td data-label="مانده" className="dist-price-cell">{toman(num(row.balance))}</td>
                          <td data-label="سررسید">{isoDateLabel(row.due_date)}</td>
                          <td data-label="وضعیت سررسید">
                            {row.is_overdue
                              ? <span className="dist-status danger"><i />{fa(row.days_overdue)} روز تأخیر</span>
                              : <span className="dist-status success"><i />در مهلت</span>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {outstanding.orders.length === 0 && <div className="dist-empty"><b>سفارش دارای مانده‌ای وجود ندارد.</b></div>}
                </div>
              </section>
            </>
          )}
        </>
      )}
    </div>
  );
}
