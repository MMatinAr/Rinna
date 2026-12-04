import { useState, type FormEvent } from "react";
import { ArrowLeft, CheckCircle2, Info } from "lucide-react";
import { submitCafeRequest } from "../data/cafeOnboarding";

const normalizePhone = (value: string) => value
  .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
  .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)))
  .replace(/[\s()-]/g, "");

export default function ContactCTA() {
  const [cafeName, setCafeName] = useState("");
  const [ownerName, setOwnerName] = useState("");
  const [phone, setPhone] = useState("");
  const [city, setCity] = useState("");
  const [error, setError] = useState("");
  const [submitted, setSubmitted] = useState(false);

  function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setSubmitted(false);
    const cleanPhone = normalizePhone(phone);
    const iranianMobile = /^(?:\+98|0098|98|0)?9\d{9}$/;
    if (cafeName.trim().length < 2) { setError("نام کافه را وارد کن."); return; }
    if (ownerName.trim().length < 3) { setError("نام و نام خانوادگی را کامل وارد کن."); return; }
    if (!iranianMobile.test(cleanPhone)) { setError("شماره موبایل معتبر وارد کن؛ مانند ۰۹۱۲۱۲۳۴۵۶۷."); return; }
    if (city.trim().length < 2) { setError("شهر محل فعالیت کافه را وارد کن."); return; }
    try {
      submitCafeRequest({ cafeName: cafeName.trim(), ownerName: ownerName.trim(), phone: cleanPhone, city: city.trim() });
      setSubmitted(true);
      setCafeName(""); setOwnerName(""); setPhone(""); setCity("");
    } catch {
      setError("ثبت درخواست انجام نشد. دوباره تلاش کن.");
    }
  }

  return (
    <section className="section contact-section" id="contact">
      <div className="container contact-card">
        <div className="contact-copy">
          <span className="eyebrow">همکاری با کافه‌ها</span>
          <h2>کافه‌ات را به RINNA متصل کن.</h2>
          <p>اطلاعات کافه و راه ارتباطی‌ات را ثبت کن. درخواستت بررسی می‌شود و نتیجه از طریق تماس به تو اطلاع داده خواهد شد.</p>
          <div className="contact-assurance"><CheckCircle2 size={17} /> ثبت درخواست رایگان است و به معنی تأیید قطعی همکاری نیست.</div>
        </div>
        <form className="lead-form" onSubmit={submit} noValidate>
          <label>نام کافه<input required value={cafeName} onChange={e=>setCafeName(e.target.value)} placeholder="مثلاً کافه رُستا" /></label>
          <label>نام و نام خانوادگی<input required autoComplete="name" value={ownerName} onChange={e=>setOwnerName(e.target.value)} placeholder="نام صاحب کافه" /></label>
          <label>شماره تماس<input required type="tel" inputMode="tel" autoComplete="tel" dir="ltr" value={phone} onChange={e=>setPhone(e.target.value)} placeholder="0912 123 4567" /></label>
          <label>شهر<input required value={city} onChange={e=>setCity(e.target.value)} placeholder="مثلاً تهران" /></label>
          <button className="btn submit-btn" type="submit">ثبت درخواست همکاری <ArrowLeft size={16} /></button>
          {error && <p className="form-error" role="alert">{error}</p>}
          {submitted && <p className="form-success" role="status">درخواست همکاری ثبت شد. پس از بررسی، با شما تماس می‌گیریم.</p>}
          <p className="lead-form-note"><Info size={14} /> در نسخه فعلی درخواست در مرورگر ذخیره می‌شود؛ برای دریافت واقعی و اعلان سراسری باید API بک‌اند متصل شود.</p>
        </form>
      </div>
    </section>
  );
}
