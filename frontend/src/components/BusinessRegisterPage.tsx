import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, Building2, CheckCircle2, Clock3, Coffee, Info, LogIn, Store, UserRound, XCircle } from "lucide-react";
import Navbar from "./Navbar";
import Footer from "./Footer";
import { getBackendAuthSession } from "../services/cafeApiClient";
import {
  fetchMyPartnershipRequests,
  panelHrefFor,
  submitPartnershipRequest,
  type PartnershipKind,
  type PartnershipRequest
} from "../services/businessApplications";

type Profile = { username?: string; fullName?: string; email?: string; phone?: string } | null;

const readProfile = (): Profile => {
  try { return JSON.parse(localStorage.getItem("rinna-account-profile-v1") || "null"); } catch { return null; }
};

const readTypeFromUrl = (): PartnershipKind | null => {
  try {
    const value = new URLSearchParams(window.location.search).get("type");
    return value === "cafe" || value === "roastery" ? value : null;
  } catch { return null; }
};

const normalizeDigits = (value: string) => value
  .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
  .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));

const kindLabel = (kind: PartnershipKind) => kind === "cafe" ? "مدیر کافه / رستوران" : "مدیر رستری";

export default function BusinessRegisterPage() {
  const [signedIn] = useState(() => Boolean(getBackendAuthSession()));
  const [profile] = useState<Profile>(() => readProfile());
  // آخرین درخواست سروری همین حساب (کافه یا رستری) وضعیت این صفحه را تعیین می‌کند
  const [application, setApplication] = useState<PartnershipRequest | null>(null);
  const [type, setType] = useState<PartnershipKind | null>(() => readTypeFromUrl());
  const [fullName, setFullName] = useState(() => readProfile()?.fullName || "");
  const [phone, setPhone] = useState(() => readProfile()?.phone || "");
  const [businessName, setBusinessName] = useState("");
  const [city, setCity] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(signedIn);
  const [submitted, setSubmitted] = useState(false);
  // پس از رد درخواست، کاربر می‌تواند دوباره فرم را پر کند
  const [retrying, setRetrying] = useState(false);
  const effectiveApplication = retrying ? null : application;

  useEffect(() => { document.title = "ثبت‌نام کسب‌وکار | RINNA"; }, []);

  const loadApplication = useCallback(async () => {
    if (!signedIn) { setLoading(false); return; }
    setLoading(true);
    try {
      const list = await fetchMyPartnershipRequests();
      setApplication(list[0] || null);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "دریافت وضعیت درخواست ناموفق بود.");
    } finally {
      setLoading(false);
    }
  }, [signedIn]);

  useEffect(() => { void loadApplication(); }, [loadApplication]);

  const choose = (selected: PartnershipKind) => {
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

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (fullName.trim().length < 3) { setError("نام و نام خانوادگی مدیر را کامل وارد کن."); return; }
    const cleanPhone = normalizeDigits(phone).replace(/[\s()-]/g, "");
    if (!/^(?:\+98|0098|98|0)?9\d{9}$/.test(cleanPhone)) { setError("شماره تماس معتبر وارد کن؛ مانند ۰۹۱۲۱۲۳۴۵۶۷."); return; }
    if (businessName.trim().length < 2) { setError(type === "cafe" ? "نام کافه یا رستوران را وارد کن." : "نام رستری را وارد کن."); return; }
    if (city.trim().length < 2) { setError("نام شهر را وارد کن."); return; }
    if (!type) return;
    setBusy(true);
    try {
      const saved = await submitPartnershipRequest(type, {
        businessName: businessName.trim(),
        managerName: fullName.trim(),
        phone: cleanPhone,
        city: city.trim()
      });
      let latest: PartnershipRequest | null = null;
      try {
        const list = await fetchMyPartnershipRequests();
        latest = list.find(row => row.kind === type && row.id === saved.request_id) || list[0] || null;
      } catch { /* نمایش وضعیت در انتظار حتی اگر بازخوانی ناموفق باشد */ }
      if (!latest) {
        latest = {
          id: saved.request_id,
          kind: type,
          name: businessName.trim(),
          manager_full_name: fullName.trim(),
          phone: cleanPhone,
          city: city.trim(),
          status: saved.status || "pending",
          applicant: profile?.username || null,
          reviewed_by: null,
          reviewed_at: null,
          decision_reason: "",
          created_at: new Date().toISOString(),
          cafe: null,
          roastery: null,
          cafe_slug: null,
          roastery_slug: null
        };
      }
      setApplication(latest);
      setSubmitted(true);
      setRetrying(false);
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "ثبت درخواست انجام نشد. دوباره تلاش کن.");
    } finally {
      setBusy(false);
    }
  }

  const statusView = (state: "pending" | "approved" | "rejected") => <div className="br-status">
    {state === "approved"
      ? <>
        <span className="br-status-icon is-ok"><CheckCircle2 size={34} /></span>
        <h1>درخواست تو تأیید شد؛ پنل کسب‌وکارت آماده است.</h1>
        <p>{effectiveApplication?.name} برای حساب «@{effectiveApplication?.applicant || profile?.username}» تأیید شده و فضای کاری اختصاصی‌اش ساخته شده است.</p>
        <div className="br-success is-ok"><CheckCircle2 size={26} /><span>وضعیت: <b>تأییدشده</b></span></div>
        <a className="br-go-auth" href={(effectiveApplication && panelHrefFor(effectiveApplication)) || "/"}><LogIn size={17} /> ورود به پنل</a>
      </>
      : state === "pending"
        ? <>
          <span className="br-status-icon is-wait"><Clock3 size={34} /></span>
          <h1>درخواست تکمیل هویت شما ثبت شد.</h1>
          <p>{effectiveApplication?.kind === "cafe" ? "اطلاعات کافه یا رستوران‌ات ثبت شد؛ پس از بررسی و تأیید RINNA در پنل مدیریت، دکمه «ورود به پنل» همین‌جا فعال می‌شود." : "اطلاعات رستری‌ات ثبت شد؛ پس از بررسی و تأیید RINNA در پنل مدیریت، دکمه «ورود به پنل» همین‌جا فعال می‌شود."}</p>
          <div className="br-success"><Clock3 size={26} /><span>وضعیت فعلی: <b>در انتظار بررسی</b></span></div>
          <div className="br-status-meta">
            <span><b>کسب‌وکار:</b> {effectiveApplication?.name}</span>
            <span><b>نوع:</b> {effectiveApplication ? kindLabel(effectiveApplication.kind) : "—"}</span>
            <span><b>تاریخ ثبت:</b> {effectiveApplication?.created_at ? new Date(effectiveApplication.created_at).toLocaleDateString("fa-IR") : "—"}</span>
          </div>
          <a className="br-go-auth is-secondary" href="/"><ArrowRight size={16} /> بازگشت به صفحه اصلی</a>
        </>
        : <>
          <span className="br-status-icon is-bad"><XCircle size={34} /></span>
          <h1>درخواست قبلی تأیید نشد.</h1>
          <p>{effectiveApplication?.decision_reason || "درخواست «" + (effectiveApplication?.name || "") + "» توسط تیم RINNA رد شد. می‌توانی اطلاعات را اصلاح کنی و دوباره درخواست بدهی."}</p>
          <div className="br-success is-bad"><XCircle size={26} /><span>وضعیت: <b>ردشده</b></span></div>
          <button type="button" className="br-go-auth" onClick={resetChoice}>ثبت درخواست جدید <ArrowLeft size={16} /></button>
        </>}
  </div>;

  return <div className="premium-shell auth-shell"><Navbar /><main className="rinna-route rinna-account-route" dir="rtl">
    <div className="premium-ambient" aria-hidden="true"><i /><i /><i /></div>
    <div className="rinna-account-card">
      {!signedIn ? <>
        <span className="eyebrow">ثبت‌نام کسب‌وکار RINNA</span>
        <h1>اول وارد حسابت شو.</h1>
        <p>تکمیل هویت کسب‌وکار بعد از ثبت‌نام اولیه انجام می‌شود؛ ابتدا با نام کاربری و رمز عبور وارد شو یا حسابت را بساز.</p>
        <div className="rinna-auth-form">
          <a className="br-go-auth" href="/login?next=/business-register"><UserRound size={17} /> ورود به حساب</a>
          <a className="br-go-auth is-secondary" href="/register?next=/business-register"><Building2 size={17} /> ساخت حساب جدید</a>
        </div>
        <a className="rinna-back-link" href="/"><ArrowRight size={16} /> بازگشت به صفحه اصلی</a>
      </>
      : loading ? <>
        <span className="eyebrow">ثبت‌نام کسب‌وکار RINNA</span>
        <h1>در حال دریافت وضعیت درخواست…</h1>
        <p>وضعیت درخواست همکاری‌ات از سرور RINNA خوانده می‌شود.</p>
      </>
      : (effectiveApplication && effectiveApplication.status !== "rejected") || submitted ? statusView(effectiveApplication && !submitted ? effectiveApplication.status : "pending")
      : effectiveApplication && effectiveApplication.status === "rejected" ? statusView("rejected")
      : !type ? <>
        <span className="eyebrow">تکمیل هویت کسب‌وکار</span>
        <h1>نوع تکمیل را انتخاب کن.</h1>
        <p>بسته به نقشی که انتخاب کنی، فرم متناسب نمایش داده می‌شود؛ اطلاعات حسابت هم از قبل برایت پر شده است.</p>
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
