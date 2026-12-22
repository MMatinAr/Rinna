import { useCallback, useEffect, useState } from "react";
import { Bean, Check, Clock3, RefreshCw, X } from "lucide-react";
import {
  decidePartnershipRequest,
  fetchAdminPartnershipRequests,
  PARTNERSHIP_REQUESTS_EVENT,
  type PartnershipRequest
} from "../services/businessApplications";
import { confirmAction } from "../utils/alerts";

const statusLabel = (status: PartnershipRequest["status"]) => status === "approved" ? "تأییدشده" : status === "rejected" ? "ردشده" : "در انتظار بررسی";

export default function RoasteryAdminRequests() {
  const [requests, setRequests] = useState<PartnershipRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRequests(await fetchAdminPartnershipRequests("roastery"));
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

  // تأیید بدون ورودی: سرور حساب متقاضی همین درخواست را پیدا و رستری را به آن متصل می‌کند
  const approve = async (request: PartnershipRequest) => {
    setBusyId(request.id);
    setMessage("");
    try {
      await decidePartnershipRequest("roastery", request.id, "approve");
      setMessage("درخواست رستری تأیید شد و رستری ساخته شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "تأیید درخواست ناموفق بود.");
    } finally {
      setBusyId(null);
    }
  };

  const reject = async (request: PartnershipRequest) => {
    const confirmed = await confirmAction({
      title: "رد درخواست همکاری رستری؟",
      text: "درخواست «" + request.name + "» رد می‌شود و کاربر می‌تواند بعداً دوباره درخواست بدهد.",
      confirmText: "بله، رد کن",
      danger: true
    });
    if (!confirmed) return;
    setBusyId(request.id);
    setMessage("");
    try {
      await decidePartnershipRequest("roastery", request.id, "reject");
      setMessage("درخواست رستری رد شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "رد درخواست ناموفق بود.");
    } finally {
      setBusyId(null);
    }
  };

  const pending = requests.filter(item => item.status === "pending").length;

  return <section className="admin-panel admin-data-panel roastery-requests-panel">
    <div className="admin-panel-head">
      <div><h3>درخواست‌های همکاری رستری</h3><p>{pending.toLocaleString("fa-IR")} درخواست در انتظار بررسی · {requests.length.toLocaleString("fa-IR")} درخواست در مجموع</p></div>
      <button className="admin-export-btn" onClick={() => void load()} disabled={loading}><RefreshCw size={14}/> به‌روزرسانی</button>
    </div>
    {message && <p className="co-message" role="status">{message}</p>}
    {requests.length ? <div className="admin-table-wrap"><table>
      <thead><tr><th>رستری</th><th>مدیر</th><th>شماره تماس</th><th>شهر</th><th>حساب متقاضی</th><th>تاریخ درخواست</th><th>وضعیت</th><th>عملیات</th></tr></thead>
      <tbody>{requests.slice().sort((a,b)=>b.created_at.localeCompare(a.created_at)).map(item=><tr key={item.id}>
        <td><b>{item.name || "—"}</b><small>#{item.id}</small></td>
        <td>{item.manager_full_name || "—"}</td>
        <td dir="ltr">{item.phone || "—"}</td>
        <td>{item.city || "—"}</td>
        <td dir="ltr">{item.applicant ? "@" + item.applicant : "—"}</td>
        <td>{item.created_at ? new Date(item.created_at).toLocaleDateString("fa-IR") : "—"}</td>
        <td><span className={item.status === "approved" ? "admin-pill-ok" : "admin-pill-muted"}>{statusLabel(item.status)}</span></td>
        <td>{item.status === "pending" ? <div className="roastery-request-actions">
          <button className="admin-row-action" onClick={()=>void approve(item)} disabled={busyId===item.id}><Check size={14}/> تأیید</button>
          <button className="admin-row-action danger" onClick={()=>void reject(item)} disabled={busyId===item.id}><X size={14}/> رد درخواست</button>
        </div> : <span className="admin-muted"><Clock3 size={13}/> بررسی‌شده{item.reviewed_by ? ` توسط ${item.reviewed_by}` : ""}</span>}</td>
      </tr>)}</tbody>
    </table></div> : <div className="admin-empty"><Bean size={25}/><b>{loading ? "در حال دریافت درخواست‌ها…" : "هنوز درخواست همکاری رستری ثبت نشده است"}</b><span>درخواست‌های فرم همکاری رستری در این بخش نمایش داده می‌شوند.</span></div>}
    <div className="roastery-requests-note">این بخش داده‌ها را از سرور RINNA می‌خواند و تأیید یا رد درخواست را بدون ورودی و بر اساس حساب متقاضی ثبت می‌کند.</div>
  </section>;
}
