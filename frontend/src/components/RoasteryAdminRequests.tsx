import { useCallback, useEffect, useState } from "react";
import { Bean, Check, Clock3, RefreshCw, ShieldCheck, X } from "lucide-react";
import { cafeApiGetAll, cafeApiMutation } from "../services/cafeApiClient";

type AdminRoasteryRequest = {
  id: number;
  roastery_name: string;
  manager_full_name: string;
  phone: string;
  city: string;
  status: "pending" | "approved" | "rejected";
  roastery: number | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  decision_reason: string;
  created_at: string;
};

const statusLabel = (status: AdminRoasteryRequest["status"]) => status === "approved" ? "تأییدشده" : status === "rejected" ? "ردشده" : "در انتظار بررسی";
const notifyUpdated = () => window.dispatchEvent(new CustomEvent("rinna-admin-requests-updated"));

export default function RoasteryAdminRequests() {
  const [requests, setRequests] = useState<AdminRoasteryRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [approving, setApproving] = useState<AdminRoasteryRequest | null>(null);
  const [rejecting, setRejecting] = useState<AdminRoasteryRequest | null>(null);
  const [username, setUsername] = useState("");
  const [reason, setReason] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const rows = await cafeApiGetAll<AdminRoasteryRequest>("/admin/partnership-requests/");
      setRequests(rows);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "دریافت درخواست‌ها ناموفق بود.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const startApproval = (request: AdminRoasteryRequest) => { setApproving(request); setUsername(""); setReason(""); setMessage(""); };

  const approve = async () => {
    if (!approving) return;
    if (username.trim().length < 3) { setMessage("نام کاربری حساب مدیر رستری را وارد کن."); return; }
    setBusy(true); setMessage("");
    try {
      await cafeApiMutation<AdminRoasteryRequest>(`/admin/partnership-requests/${approving.id}/approve/`, "POST", { username: username.trim(), reason: reason.trim() }, "تأیید درخواست ناموفق بود.");
      setApproving(null); setReason("");
      await load();
      notifyUpdated();
      setMessage("درخواست رستری تأیید شد و رستری ساخته شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "تأیید درخواست ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const reject = async () => {
    if (!rejecting) return;
    setBusy(true); setMessage("");
    try {
      await cafeApiMutation<AdminRoasteryRequest>(`/admin/partnership-requests/${rejecting.id}/reject/`, "POST", { reason: reason.trim() }, "رد درخواست ناموفق بود.");
      setRejecting(null); setReason("");
      await load();
      notifyUpdated();
      setMessage("درخواست رستری رد شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "رد درخواست ناموفق بود.");
    } finally {
      setBusy(false);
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
      <thead><tr><th>رستری</th><th>مدیر</th><th>شماره تماس</th><th>شهر</th><th>تاریخ درخواست</th><th>وضعیت</th><th>عملیات</th></tr></thead>
      <tbody>{requests.slice().sort((a,b)=>b.created_at.localeCompare(a.created_at)).map(item=><tr key={item.id}>
        <td><b>{item.roastery_name || "—"}</b><small>#{item.id}{item.decision_reason ? ` · ${item.decision_reason}` : ""}</small></td>
        <td>{item.manager_full_name || "—"}</td>
        <td dir="ltr">{item.phone || "—"}</td>
        <td>{item.city || "—"}</td>
        <td>{new Date(item.created_at).toLocaleDateString("fa-IR")}</td>
        <td><span className={item.status === "approved" ? "admin-pill-ok" : "admin-pill-muted"}>{statusLabel(item.status)}</span></td>
        <td>{item.status === "pending" ? <div className="roastery-request-actions">
          <button className="admin-row-action" onClick={()=>startApproval(item)}><Check size={14}/> تأیید</button>
          <button className="admin-row-action danger" onClick={()=>{setRejecting(item);setReason("");}}><X size={14}/> رد درخواست</button>
        </div> : <span className="admin-muted"><Clock3 size={13}/> بررسی‌شده{item.reviewed_by ? ` توسط ${item.reviewed_by}` : ""}</span>}</td>
      </tr>)}</tbody>
    </table></div> : <div className="admin-empty"><Bean size={25}/><b>{loading ? "در حال دریافت درخواست‌ها…" : "هنوز درخواست همکاری رستری ثبت نشده است"}</b><span>درخواست‌های فرم همکاری رستری در این بخش نمایش داده می‌شوند.</span></div>}
    {approving && <div className="co-modal-backdrop"><div className="co-modal"><div className="co-modal-head"><div><h3>تأیید همکاری رستری</h3><p>{approving.roastery_name} · {approving.manager_full_name}</p></div><button className="co-icon" onClick={()=>setApproving(null)} aria-label="بستن"><X size={18}/></button></div><label>نام کاربری حساب مدیر رستری در RINNA<input dir="ltr" value={username} onChange={e=>setUsername(e.target.value)} placeholder="roastery.username"/></label><label>توضیح تأیید (اختیاری)<input value={reason} onChange={e=>setReason(e.target.value)}/></label><p className="co-security-note"><ShieldCheck size={16}/> حساب کاربری مدیر رستری باید قبلاً در RINNA ساخته شده باشد؛ با تأیید، رستری ساخته و به این حساب متصل می‌شود.</p><div className="co-actions"><button className="co-button co-primary" onClick={() => void approve()} disabled={busy}><Check size={16}/> تأیید و ساخت رستری</button><button className="co-button co-light" onClick={()=>setApproving(null)}>انصراف</button></div></div></div>}
    {rejecting && <div className="co-modal-backdrop"><div className="co-modal"><div className="co-modal-head"><div><h3>رد درخواست رستری</h3><p>{rejecting.roastery_name} · {rejecting.manager_full_name}</p></div><button className="co-icon" onClick={()=>setRejecting(null)} aria-label="بستن"><X size={18}/></button></div><label>دلیل رد درخواست (اختیاری)<textarea rows={3} value={reason} onChange={e=>setReason(e.target.value)}/></label><div className="co-actions"><button className="co-button co-danger" onClick={() => void reject()} disabled={busy}><X size={16}/> رد درخواست</button><button className="co-button co-light" onClick={()=>setRejecting(null)}>انصراف</button></div></div></div>}
    <div className="roastery-requests-note">این بخش داده‌ها را از سرور RINNA می‌خواند و تأیید یا رد درخواست در سرور ثبت می‌شود.</div>
  </section>;
}
