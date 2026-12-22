import { useState, type FormEvent } from "react";
import { ArrowLeft, CheckCircle2, Info } from "lucide-react";
import { apiErrorMessage, cafeApiUrl, getBackendAuthSession } from "../services/cafeApiClient";
import { submitPartnershipRequest } from "../services/businessApplications";

const normalizePhone = (value: string) => value
  .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
  .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)))
  .replace(/[\s()-]/g, "");

export default function ContactCTA() {
  const [role] = useState<"cafe"|"buyer"|"distributor"|"supplier"|"roastery">(()=>{const requested=new URLSearchParams(window.location.search).get("role");return requested==="buyer"||requested==="distributor"||requested==="supplier"||requested==="roastery"?requested:"cafe";});
  const isCafeRequest=role==="cafe";
  const roleLabel=role==="roastery"?"رستری":role==="supplier"?"تأمین‌کننده":role==="distributor"?"پخش‌کننده":role==="buyer"?"خریدار":"صاحب کافه";
  const [cafeName, setCafeName] = useState("");
  const [ownerName, setOwnerName] = useState("");
  const [phone, setPhone] = useState("");
  const [city, setCity] = useState("");
  const [error, setError] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const [busy, setBusy] = useState(false);
  const isPartnershipRequest = isCafeRequest || role === "roastery";
  const signedIn = Boolean(getBackendAuthSession());

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setSubmitted(false);
    const cleanPhone = normalizePhone(phone);
    const iranianMobile = /^(?:\+98|0098|98|0)?9\d{9}$/;
    if (cafeName.trim().length < 2) { setError(isCafeRequest?"نام کافه را وارد کن.":"نام مجموعه را وارد کن."); return; }
    if (ownerName.trim().length < 3) { setError("نام و نام خانوادگی مسئول را کامل وارد کن."); return; }
    if (!iranianMobile.test(cleanPhone)) { setError("شماره موبایل معتبر وارد کن؛ مانند ۰۹۱۲۱۲۳۴۵۶۷."); return; }
    if (city.trim().length < 2) { setError("شهر محل فعالیت مجموعه را وارد کن."); return; }
    if (isPartnershipRequest && !getBackendAuthSession()) {
      setError("برای ثبت درخواست همکاری ابتدا وارد حساب کاربری شو.");
      return;
    }
    setBusy(true);
    try {
      if (isPartnershipRequest) {
        await submitPartnershipRequest(isCafeRequest ? "cafe" : "roastery", {
          businessName: cafeName.trim(),
          managerName: ownerName.trim(),
          phone: cleanPhone,
          city: city.trim()
        });
      } else {
        // Leads accept cafe, supplier and roastery; buyers and distributors are filed under the closest role.
        const body = { name: `${cafeName.trim()} — ${ownerName.trim()}`.slice(0, 150), phone: cleanPhone, role: role === "buyer" ? "cafe" : "supplier" };
        const response = await fetch(cafeApiUrl("/leads/"), {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify(body)
        });
        if (!response.ok) {
          let payload: unknown = null;
          try { payload = await response.json(); } catch { /* non-JSON error body */ }
          setError(apiErrorMessage(payload, "ثبت درخواست انجام نشد. دوباره تلاش کن."));
          return;
        }
      }
      setSubmitted(true);
      setCafeName(""); setOwnerName(""); setPhone(""); setCity("");
    } catch (submitError) {
      setError(submitError instanceof Error && submitError.message ? submitError.message : "ارتباط با سرور برقرار نشد. دوباره تلاش کن.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="section contact-section" id="contact">
      <div className="container contact-card">
        <div className="contact-copy">
          <span className="eyebrow">{isCafeRequest?"همکاری با کافه‌ها":"درخواست دسترسی · "+roleLabel}</span>
          <h2>{isCafeRequest?"کافه‌ات را به RINNA متصل کن.":"درخواست دسترسی "+roleLabel+" به RINNA را ثبت کن."}</h2>
          <p>{isCafeRequest?"اطلاعات کافه و راه ارتباطی‌ات را ثبت کن. درخواستت بررسی می‌شود و نتیجه از طریق تماس به تو اطلاع داده خواهد شد.":"اطلاعات مجموعه و راه ارتباطی‌ات را ثبت کن تا درخواست دسترسی "+roleLabel+" بررسی شود."}</p>
          <div className="contact-assurance"><CheckCircle2 size={17} /> ثبت درخواست رایگان است و به معنی تأیید قطعی همکاری نیست.</div>
        </div>
        <form className="lead-form" onSubmit={submit} noValidate>
          <label>{isCafeRequest?"نام کافه":role==="roastery"?"نام رستری":"نام مجموعه"}<input required value={cafeName} onChange={e=>setCafeName(e.target.value)} placeholder={isCafeRequest?"مثلاً کافه رُستا":role==="roastery"?"نام رستری":"نام کسب‌وکار یا مجموعه"} /></label>
          <label>{isCafeRequest?"نام و نام خانوادگی صاحب کافه":role==="roastery"?"نام و نام خانوادگی مدیر رستری":"نام و نام خانوادگی مسئول"}<input required autoComplete="name" value={ownerName} onChange={e=>setOwnerName(e.target.value)} placeholder={isCafeRequest?"نام صاحب کافه":role==="roastery"?"نام و نام خانوادگی مدیر رستری":"نام مسئول مجموعه"} /></label>
          <label>شماره تماس<input required type="tel" inputMode="tel" autoComplete="tel" dir="ltr" value={phone} onChange={e=>setPhone(e.target.value)} placeholder="0912 123 4567" /></label>
          <label>شهر<input required value={city} onChange={e=>setCity(e.target.value)} placeholder="مثلاً تهران" /></label>
          <button className="btn submit-btn" type="submit" disabled={busy}>{busy ? "در حال ثبت…" : `ثبت درخواست ${roleLabel}`} <ArrowLeft size={16} /></button>
          {error && <p className="form-error" role="alert">{error}</p>}
          {submitted && <p className="form-success" role="status">درخواست {roleLabel} در سرور ثبت شد. پس از بررسی، با شما تماس می‌گیریم.</p>}
          <p className="lead-form-note"><Info size={14} /> {isPartnershipRequest && !signedIn ? "برای ثبت درخواست همکاری کافه یا رستری باید وارد حساب کاربری RINNA باشی." : "درخواست شما در سرور RINNA ثبت می‌شود و کارشناسان ما پس از بررسی با شما تماس می‌گیرند."}</p>
        </form>
      </div>
    </section>
  );
}
