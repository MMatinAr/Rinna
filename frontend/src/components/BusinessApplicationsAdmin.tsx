import { useEffect, useMemo, useState } from "react";
import { Building2, Check, ClipboardList, RefreshCw, ShieldCheck, X } from "lucide-react";
import {
  BUSINESS_APPLICATIONS_EVENT, readBusinessApplications, setBusinessApplicationStatus,
  type BusinessApplication, type BusinessApplicationStatus
} from "../services/businessApplications";
import { confirmAction } from "../utils/alerts";

const fa = (value: number) => value.toLocaleString("fa-IR");
const statusLabel = { pending: "در انتظار بررسی", approved: "تأییدشده", rejected: "ردشده" } as const;
const typeLabel = { cafe: "مدیر کافه / رستوران", roastery: "مدیر رستری" } as const;

// درخواست‌های «ثبت‌نام کسب‌وکار»: فقط تأیید و رد؛ با تأیید ادمین همان لحظه درخواست تأیید می‌شود و کار دیگری لازم نیست
export default function BusinessApplicationsAdmin() {
  const [applications, setApplications] = useState<BusinessApplication[]>(() => readBusinessApplications());
  const [filter, setFilter] = useState<"all" | BusinessApplicationStatus>("all");
  const [message, setMessage] = useState("");

  useEffect(() => {
    const sync = () => setApplications(readBusinessApplications());
    window.addEventListener("storage", sync);
    window.addEventListener(BUSINESS_APPLICATIONS_EVENT, sync);
    return () => { window.removeEventListener("storage", sync); window.removeEventListener(BUSINESS_APPLICATIONS_EVENT, sync); };
  }, []);

  const pending = applications.filter(x => x.status === "pending").length;
  const visible = useMemo(() => applications.filter(x => filter === "all" || x.status === filter), [applications, filter]);

  const approve = (application: BusinessApplication) => {
    // تأیید ساده: فقط وضعیت تأیید می‌شود و مسیر پنل متناسب با نوع کسب‌وکار برای دکمه «ورود به پنل» کاربر تنظیم می‌شود
    setApplications(setBusinessApplicationStatus(application.id, "approved", { panelHref: application.type === "cafe" ? "/cafe" : "/roastery" }));
    setMessage("درخواست «" + application.businessName + "» تأیید شد.");
  };

  const reject = async (application: BusinessApplication) => {
    const confirmed = await confirmAction({ title: "رد درخواست ثبت کسب‌وکار؟", text: "درخواست «" + application.businessName + "» رد می‌شود و کاربر می‌تواند بعداً دوباره ثبت‌نام کند.", confirmText: "بله، رد کن", danger: true });
    if (!confirmed) return;
    setApplications(setBusinessApplicationStatus(application.id, "rejected"));
    setMessage("درخواست رد شد.");
  };

  return <section className="admin-users" dir="rtl">
    <div className="admin-stat-grid">
      <article><span className="admin-stat-icon"><ClipboardList size={18} /></span><small>کل درخواست‌ها</small><strong>{fa(applications.length)}</strong><em>از صفحه ثبت‌نام کسب‌وکار</em></article>
      <article><span className="admin-stat-icon"><Building2 size={18} /></span><small>در انتظار بررسی</small><strong>{fa(pending)}</strong><em>نیازمند تأیید یا رد</em></article>
      <article><span className="admin-stat-icon"><ShieldCheck size={18} /></span><small>تأییدشده</small><strong>{fa(applications.filter(x => x.status === "approved").length)}</strong><em>دکمه «ورود به پنل» فعال شده</em></article>
    </div>

    <section className="admin-panel admin-data-panel">
      <div className="admin-panel-head"><div><h3>درخواست همکاری کافه و رستری</h3><p>فقط تأیید یا رد؛ با تأیید، دکمه «ورود به پنل» برای کاربر فعال می‌شود</p></div><div className="admin-row-action-group"><button className="admin-export-btn" onClick={() => setApplications(readBusinessApplications())}><RefreshCw size={14} /> تازه‌سازی</button></div></div>
      <div className="co-toolbar"><div className="co-filter">{(["all","pending","approved","rejected"] as const).map(x => <button key={x} className={filter === x ? "active" : ""} onClick={() => setFilter(x)}>{({ all: "همه", pending: "در انتظار", approved: "تأییدشده", rejected: "ردشده" })[x]}</button>)}</div></div>
      <div className="admin-table-wrap"><table>
        <thead><tr><th>شناسه</th><th>نوع</th><th>کسب‌وکار</th><th>مدیر</th><th>تماس</th><th>شهر</th><th>حساب کاربری</th><th>تاریخ</th><th>وضعیت</th><th>عملیات</th></tr></thead>
        <tbody>
          {visible.map(item => <tr key={item.id}>
            <td>{item.id}</td>
            <td>{typeLabel[item.type]}</td>
            <td><b>{item.businessName}</b></td>
            <td>{item.managerName}</td>
            <td dir="ltr">{item.phone}</td>
            <td>{item.city}</td>
            <td dir="ltr">{item.username ? "@" + item.username : "—"}</td>
            <td>{new Date(item.createdAt).toLocaleDateString("fa-IR")}</td>
            <td><span className={item.status === "approved" ? "admin-pill-ok" : "admin-pill-muted"}>{statusLabel[item.status]}</span></td>
            <td><div className="admin-row-action-group">
              {item.status === "pending" && <>
                <button className="admin-row-action" onClick={() => approve(item)}>تأیید</button>
                <button className="admin-row-action danger" onClick={() => void reject(item)}>رد</button>
              </>}
              {item.status === "approved" && item.panelHref && <a className="admin-row-action" href={item.panelHref}>مشاهده پنل</a>}
              {item.status === "rejected" && <span className="admin-muted">—</span>}
            </div></td>
          </tr>)}
        </tbody>
      </table></div>
      {visible.length === 0 && <div className="admin-empty"><ClipboardList size={25} /><b>درخواستی در این فیلتر نیست</b><span>وقتی کاربران از صفحه «ثبت‌نام کسب‌وکار» فرم را تکمیل کنند، درخواست‌ها اینجا نمایش داده می‌شوند.</span></div>}
    </section>

    {message && <p className="co-message" role="status">{message}</p>}
  </section>;
}
