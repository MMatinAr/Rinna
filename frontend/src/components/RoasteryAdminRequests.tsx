import { useEffect, useState } from "react";
import { Bean, Check, Clock3, RefreshCw, X } from "lucide-react";

type RoasteryRequest = {
  id: string;
  role: string;
  companyName: string;
  ownerName: string;
  phone: string;
  city: string;
  createdAt: string;
  status: "pending" | "approved" | "rejected";
  reviewedAt?: string;
};

const STORAGE_KEY = "rinna-business-role-requests-v1";
const EVENT_NAME = "rinna-business-request-updated";

function readRequests(): RoasteryRequest[] {
  try {
    const value = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(value) ? value.filter((item: RoasteryRequest) => item?.role === "roastery") : [];
  } catch {
    return [];
  }
}

function persistRequests(nextRoasteryRequests: RoasteryRequest[]) {
  const all = (() => {
    try {
      const value = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
      return Array.isArray(value) ? value : [];
    } catch {
      return [];
    }
  })();
  const byId = new Map(nextRoasteryRequests.map(item => [item.id, item]));
  const next = all.map((item: RoasteryRequest) => item?.role === "roastery" && byId.has(item.id) ? byId.get(item.id) : item);
  localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  window.dispatchEvent(new CustomEvent(EVENT_NAME));
}

const statusLabel = (status: RoasteryRequest["status"]) =>
  status === "approved" ? "تأییدشده" : status === "rejected" ? "ردشده" : "در انتظار بررسی";

export default function RoasteryAdminRequests() {
  const [requests, setRequests] = useState(readRequests);
  const refresh = () => setRequests(readRequests());

  useEffect(() => {
    window.addEventListener("storage", refresh);
    window.addEventListener(EVENT_NAME, refresh);
    return () => {
      window.removeEventListener("storage", refresh);
      window.removeEventListener(EVENT_NAME, refresh);
    };
  }, []);

  const updateStatus = (request: RoasteryRequest, status: RoasteryRequest["status"]) => {
    const next = requests.map(item => item.id === request.id ? { ...item, status, reviewedAt: new Date().toISOString() } : item);
    persistRequests(next);
    setRequests(next);
  };

  const pending = requests.filter(item => item.status === "pending").length;

  return <section className="admin-panel admin-data-panel roastery-requests-panel">
    <div className="admin-panel-head">
      <div><h3>درخواست‌های همکاری رستری</h3><p>{pending.toLocaleString("fa-IR")} درخواست در انتظار بررسی · {requests.length.toLocaleString("fa-IR")} درخواست در مجموع</p></div>
      <button className="admin-export-btn" onClick={refresh}><RefreshCw size={14}/> به‌روزرسانی</button>
    </div>
    {requests.length ? <div className="admin-table-wrap"><table>
      <thead><tr><th>رستری</th><th>مدیر</th><th>شماره تماس</th><th>شهر</th><th>تاریخ درخواست</th><th>وضعیت</th><th>عملیات</th></tr></thead>
      <tbody>{requests.slice().sort((a,b)=>b.createdAt.localeCompare(a.createdAt)).map(item=><tr key={item.id}>
        <td><b>{item.companyName || "—"}</b><small>{item.id}</small></td>
        <td>{item.ownerName || "—"}</td>
        <td dir="ltr">{item.phone || "—"}</td>
        <td>{item.city || "—"}</td>
        <td>{new Date(item.createdAt).toLocaleDateString("fa-IR")}</td>
        <td><span className={item.status === "approved" ? "admin-pill-ok" : "admin-pill-muted"}>{statusLabel(item.status)}</span></td>
        <td>{item.status === "pending" ? <div className="roastery-request-actions">
          <button className="admin-row-action" onClick={()=>updateStatus(item,"approved")}><Check size={14}/> تأیید</button>
          <button className="admin-row-action danger" onClick={()=>updateStatus(item,"rejected")}><X size={14}/> رد درخواست</button>
        </div> : <span className="admin-muted"><Clock3 size={13}/> بررسی‌شده</span>}</td>
      </tr>)}</tbody>
    </table></div> : <div className="admin-empty"><Bean size={25}/><b>هنوز درخواست همکاری رستری ثبت نشده است</b><span>درخواست‌های فرم همکاری رستری در این بخش نمایش داده می‌شوند.</span></div>}
    <div className="roastery-requests-note">این بخش فعلاً داده‌های همین مرورگر را نمایش می‌دهد. ایجاد حساب مدیر رستری، ارسال اطلاعات ورود و تأیید امن دسترسی باید از طریق API بک‌اند انجام شود.</div>
  </section>;
}
