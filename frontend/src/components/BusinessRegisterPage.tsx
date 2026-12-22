import { useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, Building2, CheckCircle2, Clock3, Coffee, Info, LogIn, Store, UserRound, XCircle } from "lucide-react";
import Navbar from "./Navbar";
import Footer from "./Footer";
import { submitBusinessApplication, getLatestApplicationForUser, type BusinessApplication } from "../services/businessApplications";

type BusinessType = "cafe" | "roastery";

type Profile = { username?: string; fullName?: string; email?: string; phone?: string } | null;

const readProfile = (): Profile => {
  try { return JSON.parse(localStorage.getItem("rinna-account-profile-v1") || "null"); } catch { return null; }
};

const readApplication = (): BusinessType | null => {
  try { return new URLSearchParams(window.location.search).get("type") as BusinessType | null; } catch { return null; }
};

const normalizeDigits = (value: string) => value
  .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
  .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));

export default function BusinessRegisterPage() {
  const [profile, setProfile] = useState<Profile>(() => readProfile());
  // آخرین درخواست ثبت‌شده همین حساب: تعیین می‌کند کاربر چه وضعیتی می‌بیند
  const [application, setApplication] = useState<BusinessApplication | null>(() => readProfile()?.username ? getLatestApplicationForUser(readProfile()!.username!) : null);
  const [type, setType] = useState<BusinessType | null>(() => readApplication());
  const [fullName, setFullName] = useState(() => readProfile()?.fullName || "");
  const [phone, setPhone] = useState(() => readProfile()?.phone || "");
  const [businessName, setBusinessName] = useState("");
  const [city, setCity] = useState("");
  const [address, setAddress] = useState("");
  const [cafeKind, setCafeKind] = useState("کافه");
  const [roastFocus, setRoastFocus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  // پس از رد درخواست، کاربر می‌تواند دوباره فرم را پر کند (retrying نسخه نمایشی را دور می‌زند)
  const [retrying, setRetrying] = useState(false);
  const effectiveApplication = retrying ? null : application;

  useEffect(() => { document.title = "ثبت‌نام کسب‌وکار | RINNA"; }, []);

  const choose = (selected: BusinessType) => {
    setType(selected);
    setError("");
    try { window.history.replaceState(null, "", "/business-register?type=" + selected); } catch { /* بی‌اهمیت */ }
  };

  const resetChoice = () => {
    setSubmitted(false);
    setType(null);
    setError("");
    setRetrying(true);
    try { window.history.replaceState(null, "", "/business-register"); } catch { /* بی‌اهمیت */ }
  };

  function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (fullName.trim().length < 3) { setError("نام و نام خانوادگی مدیر را کامل وارد کن."); return; }
    if (!/^(?:\+98|0098|98|0)?9\d{9}$/.test(normalizeDigits(phone).replace(/[\s()-]/g, ""))) { setError("شماره تماس معتبر وارد کن؛ مانند ۰۹۱۲۱۲۳۴۵۶۷."); return; }
    if (businessName.trim().length < 2) { setError(type === "cafe" ? "نام کافه یا رستوران را وارد کن." : "نام رستری را وارد کن."); return; }
    if (city.trim().length < 2) { setError("نام شهر را وارد کن."); return; }
    if (address.trim().length < 10) { setError("آدرس کامل کسب‌وکار را وارد کن."); return; }
    setBusy(true);
    // درخواست با شناسه و وضعیت ذخیره می‌شود تا در پنل ادمین بررسی و تأیید شود
    const saved = submitBusinessApplication({
      type: type!,
      businessName: businessName.trim(),
      city: city.trim(),
      address: address.trim(),
      cafeKind: type === "cafe" ? cafeKind : undefined,
      roastFocus: type === "roastery" ? roastFocus.trim() : undefined,
      managerName: fullName.trim(),
      phone: normalizeDigits(phone).replace(/[\s()-]/g, ""),
      username: profile?.username || "",
      email: profile?.email || ""
    });
    setApplication(saved);
    setBusy(false);
    setSubmitted(true);
    setRetrying(false);
  }

  const statusView = (state: "pending" | "approved" | "rejected") => <div className="br-status">
    {state === "approved"
      ? <>
        <span className="br-status-icon is-ok"><CheckCircle2 size={34} /></span>
        <h1>درخواست تو تأیید شد؛ پنل کسب‌وکارت آماده است.</h1>
        <p>{effectiveApplication?.businessName} برای حساب «@{effectiveApplication?.username}» تأیید شده و فضای کاری اختصاصی‌ات ساخته شده است.</p>
        <div className="br-success is-ok"><CheckCircle2 size={26} /><span>وضعیت: <b>تأییدشده</b></span></div>
        <a className="br-go-auth" href={effectiveApplication?.panelHref || "/"}><LogIn size={17} /> ورود به پنل</a>
      </>
      : state === "pending"
        ? <>
          <span className="br-status-icon is-wait"><Clock3 size={34} /></span>
          <h1>درخواست تکمیل هویت شما ثبت شد.</h1>
          <p>{effectiveApplication?.type === "cafe" ? "اطلاعات کافه یا رستوران‌ات ثبت شد؛ پس از بررسی و تأیید RINNA در پنل مدیریت، دکمه «ورود به پنل» همین‌جا فعال می‌شود." : "اطلاعات رستری‌ات ثبت شد؛ پس از بررسی و تأیید RINNA در پنل مدیریت، دکمه «ورود به پنل» همین‌جا فعال می‌شود."}</p>
          <div className="br-success"><Clock3 size={26} /><span>وضعیت فعلی: <b>در انتظار بررسی</b></span></div>
          <div className="br-status-meta">
            <span><b>کسب‌وکار:</b> {effectiveApplication?.businessName}</span>
            <span><b>نوع:</b> {effectiveApplication?.type === "cafe" ? "مدیر کافه / رستوران" : "مدیر رستری"}</span>
            <span><b>تاریخ ثبت:</b> {effectiveApplication ? new Date(effectiveApplication.createdAt).toLocaleDateString("fa-IR") : "—"}</span>
          </div>
          <a className="br-go-auth is-secondary" href="/"><ArrowRight size={16} /> بازگشت به صفحه اصلی</a>
        </>
        : <>
          <span className="br-status-icon is-bad"><XCircle size={34} /></span>
          <h1>درخواست قبلی تأیید نشد.</h1>
          <p>{effectiveApplication?.reviewNote ? effectiveApplication.reviewNote : "درخواست «" + (effectiveApplication?.businessName || "") + "» توسط تیم RINNA رد شد. می‌توانی اطلاعات را اصلاح کنی و دوباره درخواست بدهی."}</p>
          <div className="br-success is-bad"><XCircle size={26} /><span>وضعیت: <b>ردشده</b></span></div>
          <button type="button" className="br-go-auth" onClick={resetChoice}>ثبت درخواست جدید <ArrowLeft size={16} /></button>
        </>}
  </div>;

  return <div className="premium-shell auth-shell"><Navbar /><main className="rinna-route rinna-account-route" dir="rtl">
    <div className="premium-ambient" aria-hidden="true"><i /><i /><i /></div>
    <div className="rinna-account-card">
      {!profile ? <>
        <span className="eyebrow">ثبت‌نام کسب‌وکار RINNA</span>
        <h1>اول وارد حسابت شو.</h1>
        <p>تکمیل هویت کسب‌وکار بعد از ثبت‌نام اولیه انجام می‌شود؛ ابتدا با نام کاربری و رمز عبور وارد شو یا حسابت را بساز.</p>
        <div className="rinna-auth-form">
          <a className="br-go-auth" href="/login"><UserRound size={17} /> ورود به حساب</a>
          <a className="br-go-auth is-secondary" href="/register"><Building2 size={17} /> ساخت حساب جدید</a>
        </div>
        <a className="rinna-back-link" href="/"><ArrowRight size={16} /> بازگشت به صفحه اصلی</a>
      </>
      : (effectiveApplication && effectiveApplication.status !== "rejected") || submitted ? statusView(effectiveApplication && !submitted ? effectiveApplication.status : "pending")
      : effectiveApplication && effectiveApplication.status === "rejected" ? statusView("rejected")
      : !type ? <>
        <span className="eyebrow">تکمیل هویت کسب‌وکار</span>
        <h1>نوع تکمیل را انتخاب کن.</h1>
        <p>بسته به نقشی که انتخاب کنی، فیلدهای متناسب نمایش داده می‌شود؛ اطلاعات حسابت هم از قبل برایت پر شده است.</p>
        <div className="br-choices">
          <button type="button" className="br-choice" onClick={() => choose("cafe")} style={{ animationDelay: "0.3s" }}>
            <span className="br-choice-icon"><Store size={21} /></span>
            <div><b>تکمیل به‌عنوان مدیر کافه / رستوران</b><small>کافه یا رستوران داری؟ فضای مدیریتی انبار، هزینه‌ها و منوی دیجیتال فعال می‌شود.</small></div>
            <ArrowLeft size={17} />
          </button>
          <button type="button" className="br-choice" onClick={() => choose("roastery")} style={{ animationDelay: "0.4s" }}>
            <span className="br-choice-icon"><Coffee size={21} /></span>
            <div><b>تکمیل به‌عنوان مدیر رستری</b><small>رستری داری؟ پنل کاتالوگ قهوه، برشت‌ها و سفارش‌های عمده فعال می‌شود.</small></div>
            <ArrowLeft size={17} />
          </button>
        </div>
        <a className="rinna-back-link" href="/"><ArrowRight size={16} /> بازگشت به صفحه اصلی</a>
      </>
      : <>
        <span className="eyebrow">{type === "cafe" ? "تکمیل هویت مدیر کافه / رستوران" : "تکمیل هویت مدیر رستری"}</span>
        <h1>{type === "cafe" ? "اطلاعات کافه یا رستوران‌ات را کامل کن." : "اطلاعات رستری‌ات را کامل کن."}</h1>
        <p>نام مدیر و شماره تماس از اطلاعات ثبت‌نام اولیه‌ات پر شده است؛ در صورت نیاز می‌توانی تغییرش دهی.</p>
        <form className="rinna-auth-form" onSubmit={submit} noValidate>
          <label>نام و نام خانوادگی مدیر<input value={fullName} onChange={e => setFullName(e.target.value)} autoComplete="name" placeholder="مثلاً آرام رضایی" /></label>
          <label>شماره تماس<input dir="ltr" inputMode="tel" value={phone} onChange={e => setPhone(e.target.value)} autoComplete="tel" placeholder="0912 123 4567" /></label>
          <label>{type === "cafe" ? "نام کافه / رستوران" : "نام رستری"}<input value={businessName} onChange={e => setBusinessName(e.target.value)} placeholder={type === "cafe" ? "مثلاً کافه رزا" : "مثلاً رستری روست" } /></label>
          <label>شهر<input value={city} onChange={e => setCity(e.target.value)} placeholder="مثلاً تهران" /></label>
          <label>آدرس {type === "cafe" ? "کسب‌وکار" : "کارگاه"}<input value={address} onChange={e => setAddress(e.target.value)} placeholder="خیابان، پلاک" /></label>
          {type === "cafe"
            ? <label>نوع کسب‌وکار<select value={cafeKind} onChange={e => setCafeKind(e.target.value)}><option>کافه</option><option>رستوران</option><option>کافه‌رستوران</option></select></label>
            : <label>تخصص برشت (اختیاری)<input value={roastFocus} onChange={e => setRoastFocus(e.target.value)} placeholder="مثلاً اسپرسو، فیلتر، تک‌خاستگاه" /></label>}
          <button type="submit" disabled={busy}>{busy ? "در حال ثبت…" : "ثبت درخواست تکمیل هویت"} <ArrowLeft size={16} /></button>
          {error && <p className="rinna-auth-error" role="alert">{error}</p>}
        </form>
        <div className="rinna-account-note"><Info size={17} /><span>درخواست تو برای بررسی به پنل ادمین RINNA ارسال می‌شود؛ پس از تأیید، دکمه «ورود به پنل» در نوار بالا و همین صفحه فعال می‌شود.</span></div>
        <div className="rinna-account-switch">نوع کسب‌وکار را اشتباه انتخاب کرده‌ای؟ <a href="/business-register" onClick={e => { e.preventDefault(); resetChoice(); }}>بازگشت به انتخاب</a></div>
        <a className="rinna-back-link" href="/"><ArrowRight size={16} /> بازگشت به صفحه اصلی</a>
      </>}
    </div>
  </main><Footer /></div>;
}
