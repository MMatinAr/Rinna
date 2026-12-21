import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { AlertTriangle, CheckCircle2, FileText, RefreshCw, RotateCcw, Wallet, X } from "lucide-react";
import { confirmAction, notifyError, notifySuccess } from "../utils/alerts";
import {
  getDistributorInvoices,
  getDistributorPayments,
  getDistributorReturns,
  recordDistributorPayment,
  reviewDistributorReturn,
  type DistributorInvoice,
  type DistributorPayment,
  type DistributorPaymentMethod,
  type DistributorReturn,
} from "../services/distributorApi";

type FinanceTab = "invoices" | "payments" | "returns";

const PAYMENT_STATUS_LABELS: Record<string, string> = {
  unpaid: "پرداخت‌نشده",
  partial: "پرداخت ناقص",
  paid: "پرداخت‌شده",
};

const RETURN_STATUS_LABELS: Record<string, string> = {
  pending: "در انتظار بررسی",
  approved: "تأییدشده",
  rejected: "ردشده",
};

const METHOD_OPTIONS: { value: DistributorPaymentMethod; label: string }[] = [
  { value: "cash", label: "نقدی" },
  { value: "card", label: "کارت‌خوان" },
  { value: "transfer", label: "حواله/کارت‌به‌کارت" },
  { value: "cheque", label: "چک" },
  { value: "other", label: "سایر" },
];

const fa = (value: number) => new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 3 }).format(value);
const num = (value: string | number | null | undefined) => Number(value ?? 0);
const toman = (value: number) => fa(Math.round(value)) + " تومان";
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

export default function DistributorFinance() {
  const [tab, setTab] = useState<FinanceTab>("invoices");

  const [invoices, setInvoices] = useState<DistributorInvoice[]>([]);
  const [invoiceLoading, setInvoiceLoading] = useState(false);
  const [invoiceError, setInvoiceError] = useState("");
  const [invSearch, setInvSearch] = useState("");
  const [invStatus, setInvStatus] = useState("all");
  const [invApplied, setInvApplied] = useState({ search: "", status: "all" });

  const [payments, setPayments] = useState<DistributorPayment[]>([]);
  const [paymentLoading, setPaymentLoading] = useState(false);
  const [paymentError, setPaymentError] = useState("");
  const [payMethodFilter, setPayMethodFilter] = useState("all");

  const [returns, setReturns] = useState<DistributorReturn[]>([]);
  const [returnLoading, setReturnLoading] = useState(false);
  const [returnError, setReturnError] = useState("");
  const [reviewNotes, setReviewNotes] = useState<Record<number, string>>({});
  const [reviewBusy, setReviewBusy] = useState<number | null>(null);

  const [payTarget, setPayTarget] = useState<DistributorInvoice | null>(null);
  const [payAmount, setPayAmount] = useState("");
  const [payMethod, setPayMethod] = useState<DistributorPaymentMethod>("cash");
  const [payReference, setPayReference] = useState("");
  const [payNote, setPayNote] = useState("");
  const [paySaving, setPaySaving] = useState(false);
  const [payFormError, setPayFormError] = useState("");

  const loadInvoices = async (search = invSearch, status = invStatus) => {
    if (invoiceLoading) return;
    setInvoiceLoading(true);
    setInvoiceError("");
    try {
      const rows = await getDistributorInvoices({
        search: search.trim() || undefined,
        payment_status: status === "all" ? undefined : status,
      });
      rows.sort((a, b) => new Date(b.issued_at).getTime() - new Date(a.issued_at).getTime());
      setInvoices(rows);
      setInvApplied({ search: search.trim(), status });
    } catch (error) {
      setInvoiceError(error instanceof Error ? error.message : "دریافت فهرست صورت‌حساب‌ها ناموفق بود.");
    } finally {
      setInvoiceLoading(false);
    }
  };

  const loadPayments = async (method = payMethodFilter) => {
    if (paymentLoading) return;
    setPaymentLoading(true);
    setPaymentError("");
    try {
      const rows = await getDistributorPayments({ method: method === "all" ? undefined : method });
      rows.sort((a, b) => new Date(b.paid_at || b.created_at).getTime() - new Date(a.paid_at || a.created_at).getTime());
      setPayments(rows);
    } catch (error) {
      setPaymentError(error instanceof Error ? error.message : "دریافت فهرست پرداخت‌ها ناموفق بود.");
    } finally {
      setPaymentLoading(false);
    }
  };

  const loadReturns = async () => {
    if (returnLoading) return;
    setReturnLoading(true);
    setReturnError("");
    try {
      const rows = await getDistributorReturns();
      rows.sort((a, b) => new Date(b.requested_at).getTime() - new Date(a.requested_at).getTime());
      setReturns(rows);
    } catch (error) {
      setReturnError(error instanceof Error ? error.message : "دریافت فهرست درخواست‌های مرجوعی ناموفق بود.");
    } finally {
      setReturnLoading(false);
    }
  };

  useEffect(() => {
    void loadInvoices("", "all");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const switchTab = (next: FinanceTab) => {
    setTab(next);
    if (next === "invoices") void loadInvoices(invApplied.search, invApplied.status);
    else if (next === "payments") void loadPayments(payMethodFilter);
    else void loadReturns();
  };

  const submitInvoices = (event: FormEvent) => {
    event.preventDefault();
    void loadInvoices();
  };

  const submitPayments = (event: FormEvent) => {
    event.preventDefault();
    void loadPayments();
  };

  const openPayment = (invoice: DistributorInvoice) => {
    setPayTarget(invoice);
    setPayAmount(num(invoice.balance) > 0 ? String(num(invoice.balance)) : "");
    setPayMethod("cash");
    setPayReference("");
    setPayNote("");
    setPayFormError("");
  };

  const closePayment = () => {
    if (paySaving) return;
    setPayTarget(null);
    setPayFormError("");
  };

  const submitPayment = async (event: FormEvent) => {
    event.preventDefault();
    if (!payTarget || paySaving) return;
    const normalized = toEnglishDigits(payAmount).replace(/[^0-9.]/g, "");
    const amount = Number(normalized);
    if (!normalized || !Number.isFinite(amount) || amount <= 0) {
      setPayFormError("مبلغ پرداخت باید عددی بیشتر از صفر باشد.");
      return;
    }
    if (amount > num(payTarget.balance)) {
      setPayFormError("مبلغ پرداخت از مانده بدهی این صورت‌حساب بیشتر است.");
      return;
    }
    setPaySaving(true);
    setPayFormError("");
    try {
      await recordDistributorPayment(payTarget.order, {
        amount,
        method: payMethod,
        reference: payReference.trim(),
        note: payNote.trim(),
      });
      notifySuccess(`پرداخت ${toman(amount)} برای سفارش ${payTarget.order_number} ثبت شد.`);
      setPayTarget(null);
      setPayAmount("");
      setPayReference("");
      setPayNote("");
      await Promise.all([loadInvoices(invApplied.search, invApplied.status), loadPayments(payMethodFilter)]);
    } catch (error) {
      setPayFormError(error instanceof Error ? error.message : "ثبت پرداخت ناموفق بود.");
    } finally {
      setPaySaving(false);
    }
  };

  const reviewReturn = async (row: DistributorReturn, action: "approved" | "rejected") => {
    if (reviewBusy !== null) return;
    const note = (reviewNotes[row.id] || "").trim();
    const confirmed = await confirmAction({
      title: action === "approved" ? "تأیید درخواست مرجوعی؟" : "رد درخواست مرجوعی؟",
      text:
        action === "approved"
          ? `با تأیید مرجوعی سفارش ${row.order_number}، کالاها به موجودی کافه برمی‌گردند و از مبلغ صورت‌حساب کسر می‌شود.`
          : `درخواست مرجوعی سفارش ${row.order_number} رد می‌شود و تغییری در موجودی و حساب ایجاد نمی‌شود.`,
      confirmText: action === "approved" ? "بله، تأیید مرجوعی" : "بله، رد درخواست",
      danger: action === "rejected",
    });
    if (!confirmed) return;
    setReviewBusy(row.id);
    try {
      const updated = await reviewDistributorReturn(row.id, action, note);
      setReturns((current) => current.map((item) => (item.id === row.id ? updated : item)));
      setReviewNotes((current) => ({ ...current, [row.id]: "" }));
      notifySuccess(action === "approved" ? "درخواست مرجوعی تأیید شد." : "درخواست مرجوعی رد شد.");
      void loadInvoices(invApplied.search, invApplied.status);
    } catch (error) {
      notifyError(error instanceof Error ? error.message : "بررسی درخواست مرجوعی ناموفق بود.");
    } finally {
      setReviewBusy(null);
    }
  };

  return (
    <div className="dist-reports-workspace dist-finance-workspace">
      <div className="dist-report-tabs">
        <button type="button" className={tab === "invoices" ? "active" : ""} onClick={() => switchTab("invoices")}><FileText size={16} /> صورت‌حساب‌ها</button>
        <button type="button" className={tab === "payments" ? "active" : ""} onClick={() => switchTab("payments")}><Wallet size={16} /> پرداخت‌ها</button>
        <button type="button" className={tab === "returns" ? "active" : ""} onClick={() => switchTab("returns")}><RotateCcw size={16} /> مرجوعی‌ها</button>
      </div>

      {tab === "invoices" && (
        <>
          <form className="dist-report-filters" onSubmit={submitInvoices}>
            <label>جست‌وجوی صورت‌حساب<input value={invSearch} onChange={(event) => setInvSearch(event.target.value)} placeholder="شماره فاکتور، سفارش یا کافه..." /></label>
            <label>وضعیت پرداخت
              <select value={invStatus} onChange={(event) => setInvStatus(event.target.value)}>
                <option value="all">همه وضعیت‌ها</option>
                {Object.entries(PAYMENT_STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
            <button type="submit" className="dist-btn dist-btn-primary" disabled={invoiceLoading}><RefreshCw size={15} /> {invoiceLoading ? "در حال دریافت..." : "نمایش صورت‌حساب‌ها"}</button>
          </form>
          {invoiceError && <div className="dist-report-error"><AlertTriangle size={16} />{invoiceError}</div>}
          <div className="dist-info-note"><CheckCircle2 size={16} /><span>برای صدور صورت‌حساب سفارش‌های بدون فاکتور، از جزئیات سفارش در بخش «سفارش‌ها» استفاده کن. صدور فاکتور و ثبت پرداخت فقط برای نقش مالک یا فروش مجاز است.</span></div>
          {invoiceLoading && invoices.length === 0 && <div className="dist-empty"><b>در حال دریافت صورت‌حساب‌ها...</b></div>}
          {!invoiceLoading || invoices.length > 0 ? (
            <section className="dist-panel dist-table-panel">
              <div className="dist-table-scroll">
                <table className="dist-table">
                  <thead><tr><th>شماره فاکتور</th><th>سفارش</th><th>کافه</th><th>تاریخ صدور</th><th>مبلغ کل</th><th>اعتبار مرجوعی</th><th>مبلغ خالص</th><th>پرداخت‌شده</th><th>مانده</th><th>وضعیت پرداخت</th><th></th></tr></thead>
                  <tbody>
                    {invoices.map((row) => (
                      <tr key={row.id}>
                        <td data-label="شماره فاکتور"><b className="dist-order-code">{row.invoice_number}</b></td>
                        <td data-label="سفارش">{row.order_number}</td>
                        <td data-label="کافه"><b>{row.cafe_name}</b></td>
                        <td data-label="تاریخ صدور">{isoDateLabel(row.issued_at)}</td>
                        <td data-label="مبلغ کل">{toman(num(row.total))}</td>
                        <td data-label="اعتبار مرجوعی">{num(row.return_credit) > 0 ? toman(num(row.return_credit)) : "—"}</td>
                        <td data-label="مبلغ خالص">{toman(num(row.net_total))}</td>
                        <td data-label="پرداخت‌شده">{toman(num(row.paid_amount))}</td>
                        <td data-label="مانده" className="dist-price-cell">{toman(num(row.balance))}</td>
                        <td data-label="وضعیت پرداخت">
                          <span className={"dist-status " + (row.payment_status === "paid" ? "success" : row.payment_status === "partial" ? "warning" : "neutral")}><i />{PAYMENT_STATUS_LABELS[row.payment_status] || row.payment_status}</span>
                        </td>
                        <td data-label="عملیات">
                          <button type="button" className="dist-row-action" disabled={num(row.balance) <= 0} onClick={() => openPayment(row)}>
                            {num(row.balance) > 0 ? "ثبت پرداخت" : "تسویه‌شده"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!invoiceLoading && invoices.length === 0 && <div className="dist-empty"><b>صورت‌حسابی پیدا نشد.</b><p>پس از صدور صورت‌حساب برای سفارش‌ها، اینجا نمایش داده می‌شود.</p></div>}
              </div>
            </section>
          ) : null}
          <p className="dist-footnote"><AlertTriangle size={13} /> مبلغ خالص پس از کسر اعتبار مرجوعی‌های تأییدشده محاسبه می‌شود؛ مبلغ پرداخت از مانده بدهی هر سفارش نمی‌تواند بیشتر باشد.</p>
        </>
      )}

      {tab === "payments" && (
        <>
          <form className="dist-report-filters" onSubmit={submitPayments}>
            <label>روش پرداخت
              <select value={payMethodFilter} onChange={(event) => setPayMethodFilter(event.target.value)}>
                <option value="all">همه روش‌ها</option>
                {METHOD_OPTIONS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
              </select>
            </label>
            <button type="submit" className="dist-btn dist-btn-primary" disabled={paymentLoading}><RefreshCw size={15} /> {paymentLoading ? "در حال دریافت..." : "نمایش پرداخت‌ها"}</button>
          </form>
          {paymentError && <div className="dist-report-error"><AlertTriangle size={16} />{paymentError}</div>}
          {paymentLoading && payments.length === 0 && <div className="dist-empty"><b>در حال دریافت پرداخت‌ها...</b></div>}
          {!paymentLoading || payments.length > 0 ? (
            <section className="dist-panel dist-table-panel">
              <div className="dist-table-scroll">
                <table className="dist-table">
                  <thead><tr><th>سفارش</th><th>کافه</th><th>مبلغ</th><th>روش پرداخت</th><th>کد پیگیری/مرجع</th><th>توضیح</th><th>ثبت‌کننده</th><th>تاریخ پرداخت</th></tr></thead>
                  <tbody>
                    {payments.map((row) => (
                      <tr key={row.id}>
                        <td data-label="سفارش"><b className="dist-order-code">{row.order_number}</b></td>
                        <td data-label="کافه">{row.cafe_name}</td>
                        <td data-label="مبلغ" className="dist-price-cell">{toman(num(row.amount))}</td>
                        <td data-label="روش پرداخت">{row.method_display || METHOD_OPTIONS.find((item) => item.value === row.method)?.label || row.method}</td>
                        <td data-label="کد پیگیری/مرجع">{row.reference || "—"}</td>
                        <td data-label="توضیح">{row.note || "—"}</td>
                        <td data-label="ثبت‌کننده">{row.recorded_by_name || "—"}</td>
                        <td data-label="تاریخ پرداخت">{dateTimeLabel(row.paid_at || row.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!paymentLoading && payments.length === 0 && <div className="dist-empty"><b>پرداختی ثبت نشده است.</b><p>پس از ثبت پرداخت روی صورت‌حساب‌ها، اینجا نمایش داده می‌شود.</p></div>}
              </div>
            </section>
          ) : null}
        </>
      )}

      {tab === "returns" && (
        <>
          <div className="dist-report-filters">
            <span className="dist-finance-hint">درخواست‌های مرجوعی ثبت‌شده توسط کافه‌ها؛ بررسی فقط برای نقش مالک، فروش یا انبار مجاز است.</span>
            <div className="dist-report-export">
              <button type="button" className="dist-btn dist-btn-primary" disabled={returnLoading} onClick={() => void loadReturns()}><RefreshCw size={15} /> {returnLoading ? "در حال دریافت..." : "به‌روزرسانی مرجوعی‌ها"}</button>
            </div>
          </div>
          {returnError && <div className="dist-report-error"><AlertTriangle size={16} />{returnError}</div>}
          {returnLoading && returns.length === 0 && <div className="dist-empty"><b>در حال دریافت درخواست‌های مرجوعی...</b></div>}
          {!returnLoading && returns.length === 0 && <div className="dist-empty"><b>درخواست مرجوعی وجود ندارد.</b><p>درخواست‌های مرجوعی کافه‌ها پس از ثبت، اینجا برای بررسی نمایش داده می‌شود.</p></div>}
          {returns.length > 0 && (
            <div className="dist-return-list">
              {returns.map((row) => (
                <article className="dist-panel dist-return-card" key={row.id}>
                  <div className="dist-return-head">
                    <div>
                      <span className="dist-eyebrow">RETURN REQUEST #{row.id}</span>
                      <h2>سفارش {row.order_number} · {row.cafe_name}</h2>
                      <small>ثبت توسط {row.requested_by_name || "—"} · {dateTimeLabel(row.requested_at)}</small>
                    </div>
                    <span className={"dist-status " + (row.status === "approved" ? "success" : row.status === "rejected" ? "danger" : "warning")}><i />{RETURN_STATUS_LABELS[row.status] || row.status_display || row.status}</span>
                  </div>
                  <div className="dist-return-items">
                    {row.items.map((item) => (
                      <div className="dist-order-item" key={item.id}>
                        <div>
                          <b>{item.product_name}</b>
                          <small>{item.package_label || "—"} · {fa(num(item.quantity))} × {toman(num(item.unit_price))}</small>
                        </div>
                        <strong>{toman(num(item.line_total))}</strong>
                      </div>
                    ))}
                  </div>
                  {row.reason && <p className="dist-return-reason">دلیل: {row.reason}</p>}
                  {row.status !== "pending" && (
                    <p className="dist-return-review">
                      بررسی توسط {row.reviewed_by_name || "—"} · {dateTimeLabel(row.reviewed_at)}
                      {row.review_note ? ` · یادداشت: ${row.review_note}` : ""}
                    </p>
                  )}
                  {row.status === "pending" && (
                    <div className="dist-return-actions">
                      <input
                        value={reviewNotes[row.id] || ""}
                        onChange={(event) => setReviewNotes((current) => ({ ...current, [row.id]: event.target.value }))}
                        placeholder="یادداشت بررسی (اختیاری)"
                      />
                      <button type="button" className="dist-btn dist-btn-primary" disabled={reviewBusy !== null} onClick={() => void reviewReturn(row, "approved")}>
                        {reviewBusy === row.id ? "در حال ثبت..." : "تأیید مرجوعی"}
                      </button>
                      <button type="button" className="dist-btn dist-btn-danger" disabled={reviewBusy !== null} onClick={() => void reviewReturn(row, "rejected")}>
                        رد درخواست
                      </button>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </>
      )}

      {payTarget && (
        <div className="dist-drawer-backdrop" onClick={closePayment}>
          <aside className="dist-order-drawer" onClick={(event) => event.stopPropagation()}>
            <div className="dist-drawer-head">
              <div><span className="dist-eyebrow">RECORD PAYMENT</span><h2>ثبت پرداخت</h2></div>
              <button type="button" onClick={closePayment} aria-label="بستن"><X size={19} /></button>
            </div>
            <div className="dist-drawer-customer">
              <span className="dist-customer-avatar"><Wallet size={19} /></span>
              <div><b>{payTarget.invoice_number}</b><small>سفارش {payTarget.order_number} · {payTarget.cafe_name}</small></div>
            </div>
            <div className="dist-drawer-total">
              <small>مانده قابل پرداخت</small>
              <b>{toman(num(payTarget.balance))}</b>
              <span>مبلغ خالص: {toman(num(payTarget.net_total))} · پرداخت‌شده: {toman(num(payTarget.paid_amount))}</span>
            </div>
            <form className="dist-payment-form" onSubmit={submitPayment}>
              <label className="dist-form-label">مبلغ پرداخت (تومان)
                <input value={payAmount} onChange={(event) => setPayAmount(event.target.value)} inputMode="decimal" dir="ltr" placeholder="مثلاً 500000" />
              </label>
              <label className="dist-form-label">روش پرداخت
                <select value={payMethod} onChange={(event) => setPayMethod(event.target.value as DistributorPaymentMethod)}>
                  {METHOD_OPTIONS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                </select>
              </label>
              <label className="dist-form-label">کد پیگیری یا مرجع
                <input value={payReference} onChange={(event) => setPayReference(event.target.value)} placeholder="شماره تراکنش، چک یا حواله" />
              </label>
              <label className="dist-form-label">توضیح
                <textarea rows={2} value={payNote} onChange={(event) => setPayNote(event.target.value)} placeholder="توضیح اختیاری" />
              </label>
              {payFormError && <div className="dist-inv-error">{payFormError}</div>}
              <div className="dist-drawer-actions">
                <button type="submit" className="dist-btn dist-btn-primary" disabled={paySaving}>{paySaving ? "در حال ثبت..." : "ثبت پرداخت"}</button>
                <button type="button" className="dist-btn dist-btn-outline" disabled={paySaving} onClick={closePayment}>انصراف</button>
              </div>
            </form>
          </aside>
        </div>
      )}
    </div>
  );
}
