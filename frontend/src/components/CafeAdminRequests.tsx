import { useCallback, useEffect, useMemo, useState } from "react";
import { Bell, Check, RefreshCw, Store, X } from "lucide-react";
import {
  decidePartnershipRequest,
  fetchAdminPartnershipRequests,
  PARTNERSHIP_REQUESTS_EVENT,
  type PartnershipRequest
} from "../services/businessApplications";
import { confirmAction } from "../utils/alerts";
import "./CafeOnboarding.css";

const statusLabel = (status: PartnershipRequest["status"]) => status === "approved" ? "تأییدشده" : status === "rejected" ? "ردشده" : "در انتظار";

export default function CafeAdminRequests() {
  const [requests, setRequests] = useState<PartnershipRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [filter, setFilter] = useState<"all" | "pending" | "approved" | "rejected">("all");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRequests(await fetchAdminPartnershipRequests("cafe"));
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

  const pending = requests.filter(x => x.status === "pending").length;
  const visible = useMemo(() => requests.filter(x => filter === "all" || x.status === filter), [requests, filter]);

  // تأیید بدون ورودی: سرور حساب متقاضی همین درخواست را پیدا و کافه را به آن متصل می‌کند
  const approve = async (request: PartnershipRequest) => {
    setBusyId(request.id);
    setMessage("");
    try {
      await decidePartnershipRequest("cafe", request.id, "approve");
      setMessage("درخواست تأیید شد و کافه ساخته شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "تأیید درخواست ناموفق بود.");
    } finally {
      setBusyId(null);
    }
  };

  const reject = async (request: PartnershipRequest) => {
    const confirmed = await confirmAction({
      title: "رد درخواست همکاری کافه؟",
      text: "درخواست «" + request.name + "» رد می‌شود و کاربر می‌تواند بعداً دوباره درخواست بدهد.",
      confirmText: "بله، رد کن",
      danger: true
    });
    if (!confirmed) return;
    setBusyId(request.id);
    setMessage("");
    try {
      await decidePartnershipRequest("cafe", request.id, "reject");
      setMessage("درخواست رد شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "رد درخواست ناموفق بود.");
    } finally {
      setBusyId(null);
    }
  };

  return <section className="co-admin" dir="rtl">
    <div className="co-heading"><div><span className="co-eyebrow">CAFE PARTNERSHIPS</span><h2>درخواست‌های همکاری کافه</h2><p>درخواست‌های ثبت‌شده از صفحه اصلی را بررسی کن؛ تأیید یا رد فقط با یک دکمه انجام می‌شود و حساب متقاضی از خود درخواست خوانده می‌شود.</p></div><div className="co-pending"><Bell size={18}/><b>{pending.toLocaleString("fa-IR")}</b><span>در انتظار بررسی</span></div></div>
    <div className="co-stats"><article><small>کل درخواست‌ها</small><b>{requests.length.toLocaleString("fa-IR")}</b></article><article><small>در انتظار بررسی</small><b>{pending.toLocaleString("fa-IR")}</b></article><article><small>تأییدشده</small><b>{requests.filter(x => x.status === "approved").length.toLocaleString("fa-IR")}</b></article></div>
    <div className="co-toolbar"><div className="co-filter">{(["all","pending","approved","rejected"] as const).map(x=><button key={x} className={filter===x?"active":""} onClick={()=>setFilter(x)}>{({all:"همه",pending:"در انتظار",approved:"تأییدشده",rejected:"ردشده"})[x]}</button>)}</div><button className="co-button co-light" onClick={() => void load()} disabled={loading}><RefreshCw size={15}/> {loading ? "در حال دریافت…" : "تازه‌سازی"}</button></div>
    <div className="co-request-list">{visible.map(item=><article className="co-request-card" key={item.id}><div className="co-request-top"><div className="co-store-icon"><Store size={20}/></div><div className="co-request-title"><b>{item.name}</b><small>#{item.id} · {new Date(item.created_at).toLocaleString("fa-IR")}</small></div><span className={"co-status "+item.status}>{statusLabel(item.status)}</span></div><div className="co-request-details"><span><b>مسئول:</b> {item.manager_full_name}</span><span><b>تماس:</b> {item.phone}</span><span><b>شهر:</b> {item.city}</span><span><b>حساب متقاضی:</b> {item.applicant ? "@" + item.applicant : "—"}</span>{item.reviewed_by && <span><b>بررسی‌کننده:</b> {item.reviewed_by}</span>}</div>{item.status==="pending"&&<div className="co-actions"><button className="co-button co-primary" onClick={()=>void approve(item)} disabled={busyId===item.id}><Check size={16}/> تأیید و ساخت کافه</button><button className="co-button co-danger" onClick={()=>void reject(item)} disabled={busyId===item.id}><X size={16}/> رد درخواست</button></div>}</article>)}{!loading&&visible.length===0&&<div className="co-empty"><Bell size={25}/><b>درخواستی در این فیلتر وجود ندارد</b><span>درخواست‌های جدید ثبت‌شده در فرم همکاری اینجا نمایش داده می‌شوند.</span></div>}{loading&&!requests.length&&<div className="co-empty"><RefreshCw size={25}/><b>در حال دریافت درخواست‌ها از سرور…</b></div>}</div>
    {message&&<p className="co-message" role="status">{message}</p>}
  </section>;
}
