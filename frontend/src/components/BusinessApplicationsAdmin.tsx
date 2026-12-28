import { useCallback, useEffect, useMemo, useState } from "react";
import { Building2, ClipboardList, RefreshCw, ShieldCheck } from "lucide-react";
import {
  decidePartnershipRequest,
  fetchAdminPartnershipRequests,
  PARTNERSHIP_REQUESTS_EVENT,
  panelHrefFor,
  type PartnershipRequest,
  type PartnershipStatus
} from "../services/businessApplications";
import { confirmAction } from "../utils/alerts";

const fa = (value: number) => value.toLocaleString("fa-IR");
const statusLabel = { pending: "در انتظار بررسی", approved: "تأییدشده", rejected: "ردشده" } as const;
const typeLabel = { cafe: "مدیر کافه / رستوران", roastery: "مدیر رستری" } as const;

// درخواست‌های «ثبت‌نام کسب‌وکار» از سرور خوانده می‌شوند: فقط تأیید یا رد؛ ورودی دیگری ندارد
export default function BusinessApplicationsAdmin() {
  const [applications, setApplications] = useState<PartnershipRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [filter, setFilter] = useState<"all" | PartnershipStatus>("all");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setApplications(await fetchAdminPartnershipRequests());
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "دریافت درخواست‌ها ناموفق بود.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const sync = () => { void load(); };
    window.addEventListener(PARTNERSHIP_REQUESTS_EVENT, sync);
    return () => window.removeEventListener(PARTNERSHIP_REQUESTS_EVENT, sync);
  }, [load]);

  const pending = applications.filter(x => x.status === "pending").length;
  const visible = useMemo(() => applications.filter(x => filter === "all" || x.status === filter), [applications, filter]);

  const approve = async (application: PartnershipRequest) => {
    setBusyId(application.id);
    setMessage("");
    try {
      await decidePartnershipRequest(application.kind, application.id, "approve");
      setMessage("درخواست «" + application.name + "» تأیید شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "تأیید درخواست ناموفق بود.");
    } finally {
      setBusyId(null);
    }
  };

  const reject = async (application: PartnershipRequest) => {
    const confirmed = await confirmAction({ title: "رد درخواست ثبت کسب‌وکار؟", text: "درخواست «" + application.name + "» رد می‌شود و کاربر می‌تواند بعداً دوباره ثبت‌نام کند.", confirmText: "بله، رد کن", danger: true });
    if (!confirmed) return;
    setBusyId(application.id);
    setMessage("");
    try {
      await decidePartnershipRequest(application.kind, application.id, "reject");
      setMessage("درخواست رد شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "رد درخواست ناموفق بود.");
    } finally {
      setBusyId(null);
    }
  };

  return <section className="admin-users" dir="rtl">
    <div className="admin-stat-grid">
      <article><span className="admin-stat-icon"><ClipboardList size={18} /></span><small>کل درخواست‌ها</small><strong>{fa(applications.length)}</strong><em>از صفحه ثبت‌نام کسب‌وکار</em></article>
      <article><span className="admin-stat-icon"><Building2 size={18} /></span><small>در انتظار بررسی</small><strong>{fa(pending)}</strong><em>نیازمند تأیید یا رد</em></article>
      <article><span className="admin-stat-icon"><ShieldCheck size={18} /></span><small>تأییدشده</small><strong>{fa(applications.filter(x => x.status === "approved").length)}</strong><em>دکمه «ورود به پنل» فعال شده</em></article>
    </div>

    <section className="admin-panel admin-data-panel">
      <div className="admin-panel-head"><div><h3>درخواست همکاری کافه و رستری</h3><p>فقط تأیید یا رد؛ با تأیید، دکمه «ورود به پنل» برای کاربر فعال می‌شود</p></div><div className="admin-row-action-group"><button className="admin-export-btn" onClick={() => void load()} disabled={loading}><RefreshCw size={14} /> تازه‌سازی</button></div></div>
      <div className="co-toolbar"><div className="co-filter">{(["all","pending","approved","rejected"] as const).map(x => <button key={x} className={filter === x ? "active" : ""} onClick={() => setFilter(x)}>{({ all: "همه", pending: "در انتظار", approved: "تأییدشده", rejected: "ردشده" })[x]}</button>)}</div></div>
      <div className="admin-table-wrap"><table>
        <thead><tr><th>شناسه</th><th>نوع</th><th>کسب‌وکار</th><th>مدیر</th><th>تماس</th><th>شهر</th><th>حساب کاربری</th><th>تاریخ</th><th>وضعیت</th><th>عملیات</th></tr></thead>
        <tbody>
          {visible.map(item => <tr key={item.kind + "-" + item.id}>
            <td>{item.id}</td>
            <td>{typeLabel[item.kind]}</td>
            <td><b>{item.name}</b></td>
            <td>{item.manager_full_name}</td>
            <td dir="ltr">{item.phone}</td>
            <td>{item.city}</td>
            <td dir="ltr">{item.applicant ? "@" + item.applicant : "—"}</td>
            <td>{item.created_at ? new Date(item.created_at).toLocaleDateString("fa-IR") : "—"}</td>
            <td><span className={item.status === "approved" ? "admin-pill-ok" : "admin-pill-muted"}>{statusLabel[item.status]}</span></td>
            <td><div className="admin-row-action-group">
              {item.status === "pending" && <>
                <button className="admin-row-action" onClick={() => void approve(item)} disabled={busyId === item.id}>تأیید</button>
                <button className="admin-row-action danger" onClick={() => void reject(item)} disabled={busyId === item.id}>رد</button>
              </>}
              {item.status === "approved" && panelHrefFor(item) && <a className="admin-row-action" href={panelHrefFor(item)}>مشاهده پنل</a>}
              {item.status === "rejected" && <span className="admin-muted">—</span>}
            </div></td>
          </tr>)}
        </tbody>
      </table></div>
      {!loading && visible.length === 0 && <div className="admin-empty"><ClipboardList size={25} /><b>درخواستی در این فیلتر نیست</b><span>وقتی کاربران از صفحه «ثبت‌نام کسب‌وکار» فرم را تکمیل کنند، درخواست‌ها اینجا نمایش داده می‌شوند.</span></div>}
    </section>

    {message && <p className="co-message" role="status">{message}</p>}
  </section>;
}
