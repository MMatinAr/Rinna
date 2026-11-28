import { useEffect, useMemo, useState } from "react";
import { Bell, Check, CheckCircle2, Copy, RefreshCw, ShieldCheck, Store, X } from "lucide-react";
import { readCafeAccounts, readCafeRequests, saveCafeAccounts, saveCafeRequests, ONBOARDING_EVENT, type CafeAccount, type CafeRequest } from "../data/cafeOnboarding";
import "./CafeOnboarding.css";

const slugify = (value: string) => value.trim().toLowerCase().replace(/[^a-z0-9\u0600-\u06FF]+/g, "-").replace(/^-|-$/g, "");
const randomPassword = () => {
  const chars = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%";
  const bytes = new Uint32Array(16);
  if (globalThis.crypto?.getRandomValues) globalThis.crypto.getRandomValues(bytes);
  else for (let i = 0; i < bytes.length; i++) bytes[i] = Math.floor(Math.random() * 0xffffffff);
  return Array.from(bytes, n => chars[n % chars.length]).join("");
};
export default function CafeAdminRequests() {
  const [requests, setRequests] = useState<CafeRequest[]>(() => readCafeRequests());
  const [accounts, setAccounts] = useState<CafeAccount[]>(() => readCafeAccounts());
  const [selected, setSelected] = useState<CafeRequest | null>(null);
  const [slug, setSlug] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [created, setCreated] = useState<CafeAccount | null>(null);
  const [filter, setFilter] = useState<"all" | "pending" | "approved" | "rejected">("all");
  const [message, setMessage] = useState("");
  useEffect(() => { const sync = () => { setRequests(readCafeRequests()); setAccounts(readCafeAccounts()); }; window.addEventListener("storage", sync); window.addEventListener(ONBOARDING_EVENT, sync); return () => { window.removeEventListener("storage", sync); window.removeEventListener(ONBOARDING_EVENT, sync); }; }, []);
  const pending = requests.filter(x => x.status === "pending").length;
  const visible = useMemo(() => requests.filter(x => filter === "all" || x.status === filter), [requests, filter]);
  const reject = (request: CafeRequest) => { const next = requests.map(x => x.id === request.id ? { ...x, status: "rejected" as const, reviewedAt: new Date().toISOString() } : x); saveCafeRequests(next); setRequests(next); setMessage("درخواست رد شد."); };
  const startApproval = (request: CafeRequest) => { setSelected(request); setSlug(slugify(request.cafeName) || "cafe"); setUsername(slugify(request.ownerName) || "owner"); setPassword(randomPassword()); setCreated(null); };
  const createAccount = () => {
    if (!selected || !slug.trim() || !username.trim() || password.length < 10) { setMessage("آدرس، نام کاربری و رمز حداقل ۱۰ کاراکتری را کامل کن."); return; }
    const cleanSlug = slugify(slug), cleanUser = slugify(username);
    if (["admin","cafe","invite","business","manufacturer","distributor","products","sellers","marketplace","cart","checkout","orders","login","register","contact","about","privacy","terms","support"].includes(cleanSlug)) { setMessage("این نام برای مسیرهای اصلی RINNA رزرو شده است."); return; }
    if (accounts.some(x => x.slug === cleanSlug)) { setMessage("این آدرس کافه قبلاً استفاده شده است."); return; }
    if (accounts.some(x => x.username === cleanUser) || accounts.some(x => x.staff.some(s => s.username === cleanUser))) { setMessage("این نام کاربری قبلاً استفاده شده است."); return; }
    const account: CafeAccount = { id: "CA-" + Date.now().toString(36), requestId: selected.id, cafeName: selected.cafeName, ownerName: selected.ownerName, phone: selected.phone, city: selected.city, slug: cleanSlug, username: cleanUser, password, active: true, verified: false, verificationStatus: "not-submitted", createdAt: new Date().toISOString(), staff: [] };
    const nextAccounts = [account, ...accounts]; saveCafeAccounts(nextAccounts); setAccounts(nextAccounts);
    const nextRequests = requests.map(x => x.id === selected.id ? { ...x, status: "approved" as const, reviewedAt: new Date().toISOString() } : x); saveCafeRequests(nextRequests); setRequests(nextRequests);
    setCreated(account); setSelected(null); setMessage("حساب آزمایشی ساخته شد. اطلاعات ورود را فقط از مسیر امن به صاحب کافه بده.");
  };
  const approveIdentity = (account: CafeAccount) => { const next = accounts.map(x => x.id === account.id ? { ...x, verified: true, verificationStatus: "verified" as const } : x); saveCafeAccounts(next); setAccounts(next); setMessage("احراز هویت در پیش‌نمایش تأیید شد."); };
  const approveIdentity = (account: CafeAccount) => { const next = accounts.map(x => x.id === account.id ? { ...x, verified: true, verificationStatus: "verified" as const } : x); saveCafeAccounts(next); setAccounts(next); setMessage("احراز هویت در پیش‌نمایش تأیید شد."); };
  const copy = async (value: string) => { try { await navigator.clipboard.writeText(value); setMessage("کپی شد."); } catch { setMessage("کپی خودکار در دسترس نیست؛ متن را انتخاب و کپی کن."); } };
  return <section className="co-admin" dir="rtl">
    <div className="co-heading"><div><span className="co-eyebrow">CAFE PARTNERSHIPS</span><h2>درخواست‌های همکاری کافه</h2><p>درخواست‌های ثبت‌شده از صفحه اصلی را بررسی و پس از تأیید، حساب صاحب کافه را دستی بساز.</p></div><div className="co-pending"><Bell size={18}/><b>{pending}</b><span>در انتظار بررسی</span></div></div>
    <div className="co-stats"><article><small>کل درخواست‌ها</small><b>{requests.length}</b></article><article><small>در انتظار بررسی</small><b>{pending}</b></article><article><small>حساب‌های ساخته‌شده</small><b>{accounts.length}</b></article></div>
    <div className="co-toolbar"><div className="co-filter">{(["all","pending","approved","rejected"] as const).map(x=><button key={x} className={filter===x?"active":""} onClick={()=>setFilter(x)}>{({all:"همه",pending:"در انتظار",approved:"تأییدشده",rejected:"ردشده"})[x]}</button>)}</div><button className="co-button co-light" onClick={()=>{setRequests(readCafeRequests());setAccounts(readCafeAccounts());}}><RefreshCw size={15}/> تازه‌سازی</button></div>
    <div className="co-request-list">{visible.map(item=><article className="co-request-card" key={item.id}><div className="co-request-top"><div className="co-store-icon"><Store size={20}/></div><div className="co-request-title"><b>{item.cafeName}</b><small>{item.id} · {new Date(item.createdAt).toLocaleString("fa-IR")}</small></div><span className={"co-status "+item.status}>{({pending:"در انتظار",approved:"تأییدشده",rejected:"ردشده"})[item.status]}</span></div><div className="co-request-details"><span><b>مسئول:</b> {item.ownerName}</span><span><b>تماس:</b> {item.phone}</span><span><b>شهر:</b> {item.city}</span></div>{item.status==="pending"&&<div className="co-actions"><button className="co-button co-primary" onClick={()=>startApproval(item)}><Check size={16}/> تأیید و ساخت حساب</button><button className="co-button co-danger" onClick={()=>reject(item)}><X size={16}/> رد درخواست</button></div>}</article>)}{visible.length===0&&<div className="co-empty"><Bell size={25}/><b>درخواستی در این فیلتر وجود ندارد</b><span>درخواست‌های جدید پس از اتصال API در این قسمت نمایش داده می‌شوند.</span></div>}</div>
    {selected&&<div className="co-modal-backdrop"><div className="co-modal"><div className="co-modal-head"><div><h3>تأیید همکاری و ساخت حساب</h3><p>{selected.cafeName} · {selected.ownerName}</p></div><button className="co-icon" onClick={()=>setSelected(null)} aria-label="بستن"><X size={18}/></button></div><label>بخش اول آدرس اختصاصی<input dir="ltr" value={slug} onChange={e=>setSlug(e.target.value)} placeholder="cafe-slug"/></label><label>نام کاربری صاحب کافه<input dir="ltr" value={username} onChange={e=>setUsername(e.target.value)} placeholder="owner.username"/></label><label>رمز عبور موقت<div className="co-password-row"><input dir="ltr" value={password} onChange={e=>setPassword(e.target.value)} /><button className="co-button co-light" onClick={()=>setPassword(randomPassword())}><RefreshCw size={15}/> ساخت رمز</button></div></label><div className="co-preview-url" dir="ltr">{window.location.origin}/{slug || "cafe"}/{username || "owner"}</div><p className="co-security-note"><ShieldCheck size={16}/> این رمز فقط در پیش‌نمایش فرانت‌اند ذخیره می‌شود. در نسخه واقعی بک‌اند باید هش شود و از کانال امن تحویل شود.</p><div className="co-actions"><button className="co-button co-primary" onClick={createAccount}>تأیید درخواست و ساخت حساب</button><button className="co-button co-light" onClick={()=>setSelected(null)}>انصراف</button></div></div></div>}
    {created&&<div className="co-created"><div><CheckCircle2 size={20}/><b>حساب صاحب کافه ساخته شد</b></div><p>این اطلاعات در حال حاضر فقط در مرورگر ذخیره شده‌اند.</p><div className="co-credential"><small>لینک ورود</small><code dir="ltr">{window.location.origin}/{created.slug}/{created.username}</code><button onClick={()=>void copy(window.location.origin+"/"+created.slug+"/"+created.username)}><Copy size={15}/> کپی</button></div><div className="co-credential"><small>نام کاربری</small><code dir="ltr">{created.username}</code><button onClick={()=>void copy(created.username)}><Copy size={15}/> کپی</button></div><div className="co-credential"><small>رمز موقت</small><code dir="ltr">{created.password}</code><button onClick={()=>void copy(created.password)}><Copy size={15}/> کپی</button></div></div>}
    {accounts.length>0&&<div className="co-account-list"><h3>حساب‌های کافه ایجادشده</h3>{accounts.map(account=><div className="co-account-row" key={account.id}><div><b>{account.cafeName}</b><small>{account.ownerName} · {account.city}</small>{account.identitySubmission&&<small>احراز هویت: {account.identitySubmission.fullName} · {account.identitySubmission.phone} · کد ملی: ****{account.identitySubmission.nationalIdLast4}</small>}</div><code dir="ltr">/{account.slug}/{account.username}</code><span className={"co-status "+(account.verificationStatus==="verified"?"approved":account.verificationStatus==="pending"?"pending":"rejected")}>{account.verificationStatus==="verified"?"هویت تأییدشده":account.verificationStatus==="pending"?"در انتظار احراز":"فعال / تأییدنشده"}</span>{account.verificationStatus==="pending"&&<button className="co-button co-primary" onClick={()=>approveIdentity(account)}>تأیید هویت</button>}</div>)}</div>}
    {message&&<p className="co-message" role="status">{message}</p>}
  </section>;
}
