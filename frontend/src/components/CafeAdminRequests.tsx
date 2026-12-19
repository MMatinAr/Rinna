import { useCallback, useEffect, useMemo, useState } from "react";
import { Bell, Check, CheckCircle2, RefreshCw, ShieldCheck, Store, X } from "lucide-react";
import { cafeApiGetAll, cafeApiMutation } from "../services/cafeApiClient";
import "./CafeOnboarding.css";

type AdminCafeRequest = {
  id: number;
  cafe_name: string;
  manager_full_name: string;
  phone: string;
  city: string;
  status: "pending" | "approved" | "rejected";
  cafe: number | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  decision_reason: string;
  created_at: string;
};

const statusLabel = (status: AdminCafeRequest["status"]) => status === "approved" ? "تأییدشده" : status === "rejected" ? "ردشده" : "در انتظار";
const notifyUpdated = () => window.dispatchEvent(new CustomEvent("rinna-admin-requests-updated"));

export default function CafeAdminRequests() {
  const [requests, setRequests] = useState<AdminCafeRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<AdminCafeRequest | null>(null);
  const [rejecting, setRejecting] = useState<AdminCafeRequest | null>(null);
  const [username, setUsername] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [created, setCreated] = useState<AdminCafeRequest | null>(null);
  const [filter, setFilter] = useState<"all" | "pending" | "approved" | "rejected">("all");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const rows = await cafeApiGetAll<AdminCafeRequest>("/admin/cafe-partnership-requests/");
      setRequests(rows);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "دریافت درخواست‌ها ناموفق بود.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const pending = requests.filter(x => x.status === "pending").length;
  const visible = useMemo(() => requests.filter(x => filter === "all" || x.status === filter), [requests, filter]);

  const startApproval = (request: AdminCafeRequest) => { setSelected(request); setUsername(""); setReason(""); setCreated(null); setMessage(""); };

  const approve = async () => {
    if (!selected) return;
    if (username.trim().length < 3) { setMessage("نام کاربری حساب صاحب کافه را وارد کن."); return; }
    setBusy(true); setMessage("");
    try {
      await cafeApiMutation<AdminCafeRequest>(`/admin/cafe-partnership-requests/${selected.id}/approve/`, "POST", { username: username.trim(), reason: reason.trim() }, "تأیید درخواست ناموفق بود.");
      const approved = { ...selected, status: "approved" as const, reviewed_at: new Date().toISOString(), decision_reason: reason.trim() };
      setCreated(approved);
      setSelected(null);
      await load();
      notifyUpdated();
      setMessage("درخواست تأیید شد و کافه ساخته شد.");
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
      await cafeApiMutation<AdminCafeRequest>(`/admin/cafe-partnership-requests/${rejecting.id}/reject/`, "POST", { reason: reason.trim() }, "رد درخواست ناموفق بود.");
      setRejecting(null); setReason("");
      await load();
      notifyUpdated();
      setMessage("درخواست رد شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "رد درخواست ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  return <section className="co-admin" dir="rtl">
    <div className="co-heading"><div><span className="co-eyebrow">CAFE PARTNERSHIPS</span><h2>درخواست‌های همکاری کافه</h2><p>درخواست‌های ثبت‌شده از صفحه اصلی را بررسی کن؛ با تأیید، کافه ساخته و حساب صاحب کافه به مدیر آن متصل می‌شود.</p></div><div className="co-pending"><Bell size={18}/><b>{pending.toLocaleString("fa-IR")}</b><span>در انتظار بررسی</span></div></div>
    <div className="co-stats"><article><small>کل درخواست‌ها</small><b>{requests.length.toLocaleString("fa-IR")}</b></article><article><small>در انتظار بررسی</small><b>{pending.toLocaleString("fa-IR")}</b></article><article><small>تأییدشده</small><b>{requests.filter(x => x.status === "approved").length.toLocaleString("fa-IR")}</b></article></div>
    <div className="co-toolbar"><div className="co-filter">{(["all","pending","approved","rejected"] as const).map(x=><button key={x} className={filter===x?"active":""} onClick={()=>setFilter(x)}>{({all:"همه",pending:"در انتظار",approved:"تأییدشده",rejected:"ردشده"})[x]}</button>)}</div><button className="co-button co-light" onClick={() => void load()} disabled={loading}><RefreshCw size={15}/> {loading ? "در حال دریافت…" : "تازه‌سازی"}</button></div>
    <div className="co-request-list">{visible.map(item=><article className="co-request-card" key={item.id}><div className="co-request-top"><div className="co-store-icon"><Store size={20}/></div><div className="co-request-title"><b>{item.cafe_name}</b><small>#{item.id} · {new Date(item.created_at).toLocaleString("fa-IR")}</small></div><span className={"co-status "+item.status}>{statusLabel(item.status)}</span></div><div className="co-request-details"><span><b>مسئول:</b> {item.manager_full_name}</span><span><b>تماس:</b> {item.phone}</span><span><b>شهر:</b> {item.city}</span>{item.reviewed_by && <span><b>بررسی‌کننده:</b> {item.reviewed_by}</span>}{item.decision_reason && <span><b>توضیح:</b> {item.decision_reason}</span>}</div>{item.status==="pending"&&<div className="co-actions"><button className="co-button co-primary" onClick={()=>startApproval(item)}><Check size={16}/> تأیید و ساخت کافه</button><button className="co-button co-danger" onClick={()=>{setRejecting(item);setReason("");}}><X size={16}/> رد درخواست</button></div>}</article>)}{!loading&&visible.length===0&&<div className="co-empty"><Bell size={25}/><b>درخواستی در این فیلتر وجود ندارد</b><span>درخواست‌های جدید ثبت‌شده در فرم همکاری اینجا نمایش داده می‌شوند.</span></div>}{loading&&!requests.length&&<div className="co-empty"><RefreshCw size={25}/><b>در حال دریافت درخواست‌ها از سرور…</b></div>}</div>
    {selected&&<div className="co-modal-backdrop"><div className="co-modal"><div className="co-modal-head"><div><h3>تأیید همکاری کافه</h3><p>{selected.cafe_name} · {selected.manager_full_name}</p></div><button className="co-icon" onClick={()=>setSelected(null)} aria-label="بستن"><X size={18}/></button></div><label>نام کاربری حساب صاحب کافه در RINNA<input dir="ltr" value={username} onChange={e=>setUsername(e.target.value)} placeholder="owner.username"/></label><label>توضیح تأیید (اختیاری)<input value={reason} onChange={e=>setReason(e.target.value)} placeholder="مثلاً تأیید پس از تماس تلفنی"/></label><p className="co-security-note"><ShieldCheck size={16}/> حساب کاربری صاحب کافه باید قبلاً در RINNA ساخته شده باشد؛ با تأیید، کافه به این حساب متصل می‌شود.</p><div className="co-actions"><button className="co-button co-primary" onClick={() => void approve()} disabled={busy}><Check size={16}/> تأیید درخواست و ساخت کافه</button><button className="co-button co-light" onClick={()=>setSelected(null)}>انصراف</button></div></div></div>}
    {rejecting&&<div className="co-modal-backdrop"><div className="co-modal"><div className="co-modal-head"><div><h3>رد درخواست همکاری</h3><p>{rejecting.cafe_name} · {rejecting.manager_full_name}</p></div><button className="co-icon" onClick={()=>setRejecting(null)} aria-label="بستن"><X size={18}/></button></div><label>دلیل رد درخواست (اختیاری)<textarea rows={3} value={reason} onChange={e=>setReason(e.target.value)}/></label><div className="co-actions"><button className="co-button co-danger" onClick={() => void reject()} disabled={busy}><X size={16}/> رد درخواست</button><button className="co-button co-light" onClick={()=>setRejecting(null)}>انصراف</button></div></div></div>}
    {created&&<div className="co-created"><div><CheckCircle2 size={20}/><b>درخواست تأیید شد</b></div><p>کافه «{created.cafe_name}» ساخته شد و به حساب کاربری واردشده متصل شد.</p><button className="co-button co-light" onClick={()=>setCreated(null)}>بستن</button></div>}
    {message&&<p className="co-message" role="status">{message}</p>}
  </section>;
}
