import { useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, Building2, ShieldCheck, Store, ShoppingBag, Truck } from "lucide-react";
import Navbar from "./Navbar";
import Footer from "./Footer";
import ContactCTA from "./ContactCTA";
import { beginRegistrationVerification } from "../services/authVerification";
import { backendLogin, cafeApiFetch, clearBackendAuthSession, readApiError } from "../services/cafeApiClient";
import { loginCoffeeAccount, promoteManagerCoffeeSession, saveCoffeeAuthSession, startCoffeeBuyerRegistration } from "../services/coffeeMarketIdentity";
import { mergeGuestCartIntoServerCart } from "../services/coffeeMarketCart";
import { isSignedIn } from "../services/accountSync";

export function ContactPage() {
  return <div className="premium-shell contact-shell"><Navbar /><main className="rinna-route rinna-contact-route" dir="rtl">
    <div className="premium-ambient" aria-hidden="true"><i /><i /><i /></div>
    <div className="rinna-route-intro"><span className="eyebrow">ارتباط با RINNA</span><h1>برای شروع یک همکاری<br />در دسترس هستیم.</h1><p>نوع همکاری را انتخاب کن و اطلاعات تماس را ثبت کن تا درخواستت پیگیری شود.</p></div><ContactCTA /></main><Footer /></div>;
}

const normalizeAuthDigits = (value: string) => value
  .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
  .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));

export function AccountPage({ mode = "login" }: { mode?: "login" | "register" }) {
  const isRegister = mode === "register";
  // پنل ورود اصلی RINNA: تنها پنل لاگین سامانه است؛ پس از ورود به مسیر next برمی‌گردد
  // (مثلاً /login?next=/coffeeMarket/orders → پس از تأیید کد، مستقیم به سفارش‌ها می‌رود)
  const nextParam = new URLSearchParams(window.location.search).get("next") || "";
  const safeNext = nextParam.startsWith("/") && !nextParam.startsWith("//") && !nextParam.includes("\\") ? nextParam : "/";
  const [signedIn, setSignedIn] = useState(() => isSignedIn());
  const [username, setUsername] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState(""); // ایمیل اختیاری است
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // سینک احراز هویت: کاربر واردشده نباید دوباره فرم ورود/ثبت‌نام ببیند
  useEffect(() => { if (signedIn && safeNext !== "/roastery") window.location.replace(safeNext); }, [signedIn, safeNext]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (username.trim().length < 3) { setError("نام کاربری باید حداقل ۳ کاراکتر باشد."); return; }
    if (isRegister && fullName.trim().length < 3) { setError("نام و نام خانوادگی را کامل وارد کن."); return; }
    if (email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) { setError("ایمیل واردشده معتبر نیست؛ مانند name@mail.com."); return; }
    if (isRegister && !/^(?:\+98|0098|98|0)?9\d{9}$/.test(normalizeAuthDigits(phone).replace(/[\s()-]/g, ""))) { setError("شماره موبایل معتبر وارد کن؛ مانند ۰۹۱۲۱۲۳۴۵۶۷."); return; }
    if (password.length < 8) { setError("رمز عبور باید حداقل ۸ کاراکتر باشد."); return; }
    setBusy(true);
    try {
      // ثبت‌نام با کد پیامکی سرور انجام می‌شود؛ ورود مستقیم توکن می‌گیرد.
      if (isRegister) {
        try {
          const started = await startCoffeeBuyerRegistration({ username, password, fullName, phone, email: email.trim() || undefined });
          beginRegistrationVerification({ ...started, destination: "coffee-market", returnTo: safeNext });
          window.location.href = "/verify-otp";
          return;
        } catch (registerError) {
          const message = registerError instanceof Error ? registerError.message : "";
          // پیام‌های سرور با «قبلا» یا «قبلاً» و با/بدون «است» می‌آیند.
          if (!/(قبلا|قبلاً)\s+ثبت\s+شده/.test(message)) throw registerError;
          // نام کاربری موجود است: اگر رمز درست بود همان حساب را ادامه می‌دهیم
          try {
            const session = await promoteManagerCoffeeSession(await loginCoffeeAccount({ role: "buyer", username, password }));
            saveCoffeeAuthSession(email.trim() ? { ...session, email: email.trim() } : session);
            await mergeGuestCartIntoServerCart();
            window.location.replace(safeNext);
            return;
          } catch { throw registerError; }
        }
      }
      if (safeNext === "/roastery") {
        await backendLogin(username, password);
        const response = await cafeApiFetch("/roastery/me/");
        if (!response.ok) {
          const message = await readApiError(response, "این حساب دسترسی به پنل رستری ندارد.");
          clearBackendAuthSession();
          throw new Error(message);
        }
        window.location.replace("/roastery");
        return;
      }
      let session;
      try {
        session = await promoteManagerCoffeeSession(await loginCoffeeAccount({ role: "buyer", username, password }));
      } catch (loginError) {
        const message = loginError instanceof Error ? loginError.message : "";
        // پیام سرور «نام کاربری یا گذرواژه نادرست است» است؛ حالت قدیمی «اشتباه است» هم پوشش داده می‌شود.
        if (!/(نادرست|اشتباه)/.test(message)) throw loginError;
        throw new Error("حسابی با این نام کاربری و رمز عبور پیدا نشد؛ اگر حساب نداری، ابتدا حساب بساز.");
      }
      saveCoffeeAuthSession(email.trim() ? { ...session, email: email.trim() } : session);
      await mergeGuestCartIntoServerCart();
      window.location.replace(safeNext);
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "ورود یا ثبت‌نام انجام نشد.");
    } finally {
      setBusy(false);
    }
  }

  return <div className="premium-shell auth-shell"><Navbar /><main className="rinna-route rinna-account-route" dir="rtl">
    <div className="premium-ambient" aria-hidden="true"><i /><i /><i /></div>
    <div className="rinna-account-card">
      <span className="eyebrow">{isRegister ? "ساخت حساب RINNA" : "ورود به حساب RINNA"}</span>
      <h1>{isRegister ? "حسابت را در RINNA بساز." : "به RINNA خوش آمدی."}</h1>
      <p>{isRegister ? "اطلاعات زیر را کامل کن تا کد تأیید به شماره همراهت ارسال شود و حساب ساخته شود." : "نام کاربری و رمز عبور حسابت را وارد کن."}</p>
      <form className="rinna-auth-form" onSubmit={submit} noValidate>
        <label>نام کاربری<input dir="ltr" value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" placeholder="username" /></label>
        {isRegister && <label>نام و نام خانوادگی<input value={fullName} onChange={e => setFullName(e.target.value)} autoComplete="name" placeholder="مثلاً آرام رضایی" /></label>}
        {isRegister && <label>ایمیل (اختیاری)<input dir="ltr" type="email" value={email} onChange={e => setEmail(e.target.value)} autoComplete="email" placeholder="you@example.com" /></label>}
        {isRegister && <label>شماره همراه<input dir="ltr" inputMode="tel" value={phone} onChange={e => setPhone(e.target.value)} autoComplete="tel" placeholder="0912 123 4567" /></label>}
        <label>رمز عبور<input dir="ltr" type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete={isRegister ? "new-password" : "current-password"} placeholder={isRegister ? "حداقل ۸ کاراکتر" : "رمز عبور"} /></label>
        <button type="submit" disabled={busy}>{busy ? "در حال بررسی…" : isRegister ? "ساخت حساب و دریافت کد" : "ورود به حساب"} <ArrowLeft size={16} /></button>
        {error && <p className="rinna-auth-error" role="alert">{error}</p>}
      </form>
      <div className="rinna-account-note"><ShieldCheck size={17} /><span>در ثبت‌نام، کد تأیید چهاررقمی از طرف سرور برای شماره همراهت فرستاده می‌شود و حساب فقط پس از واردکردن آن ساخته می‌شود. این حساب مشترک است و با همان ورود در بازار قهوه هم شناخته می‌شود.</span></div>
      <div className="rinna-account-switch">{isRegister ? "قبلاً حساب داری؟" : "حساب کاربری نداری؟"} <a href={(isRegister ? "/login?next=" : "/register?next=") + encodeURIComponent(safeNext)}>{isRegister ? "ورود به حساب" : "ساخت حساب"}</a></div>
      <a className="rinna-back-link" href="/"><ArrowRight size={16} /> بازگشت به صفحه اصلی</a>
    </div>
  </main><Footer /></div>;
}
const pageContent = {
  about: {
    eyebrow: "درباره RINNA",
    title: "تأمین و توزیع، در یک جریان روشن‌تر.",
    intro: "RINNA برای ساده‌تر کردن ارتباط میان تولیدکنندگان، شبکه‌های توزیع و کسب‌وکارهای خریدار طراحی شده است.",
    sections: [
      ["چرا RINNA؟", "تغییر قیمت مواد اولیه، پیگیری سفارش‌ها و هماهنگی میان چند تأمین‌کننده می‌تواند زمان زیادی از کسب‌وکارها بگیرد. RINNA تلاش می‌کند اطلاعات محصول، قیمت، موجودی و سفارش را در یک مسیر منظم در دسترس قرار دهد."],
      ["یک شبکه، چند نقش", "تولیدکنندگان اطلاعات و قیمت پایه محصولات را مدیریت می‌کنند؛ توزیع‌کنندگان موجودی و محدوده خدمات خود را به‌روز نگه می‌دارند؛ و کسب‌وکارهای خریدار می‌توانند کالاها و شرایط تأمین را بررسی کنند."],
      ["مسیر توسعه", "امکانات نمایشی فعلی، نقطه شروع محصول هستند. اتصال کامل سفارش، حساب کاربری و ابزارهای مدیریت هزینه به سرویس‌های عملیاتی در مراحل توسعه تکمیل می‌شود."]
    ]
  },
  privacy: {
    eyebrow: "حریم خصوصی",
    title: "اطلاعات شما، فقط در مسیر ارائه خدمت.",
    intro: "این متن توضیح می‌دهد نسخه فعلی RINNA چه نوع اطلاعاتی را در جریان استفاده دریافت می‌کند و برای چه منظوری به کار می‌برد.",
    sections: [
      ["اطلاعاتی که ثبت می‌کنید", "در فرم درخواست همکاری، نام، شماره تماس و نوع همکاری انتخاب‌شده دریافت می‌شود تا امکان پیگیری درخواست فراهم باشد. اطلاعاتی که در محیط‌های نمایشی وارد می‌کنید ممکن است در حافظه محلی مرورگر ذخیره شود."],
      ["نحوه استفاده", "اطلاعات تماس برای پاسخ‌گویی و هماهنگی درباره درخواست همکاری استفاده می‌شود. اطلاعات نمایشی پنل‌ها برای نمایش و آزمایش جریان‌های محصول در همان مرورگر به کار می‌رود."],
      ["اشتراک‌گذاری و امنیت", "RINNA اطلاعات را بیش از حد لازم برای پیگیری درخواست یا ارائه قابلیت انتخاب‌شده استفاده نمی‌کند. دسترسی، نگهداری و حذف اطلاعات در نسخه عملیاتی باید مطابق سیاست نهایی و الزامات قانونی تکمیل شود."],
      ["درخواست اصلاح یا حذف", "برای درخواست اصلاح یا حذف اطلاعات ثبت‌شده، از صفحه تماس با ما درخواست خود را ارسال کنید."]
    ]
  },
  terms: {
    eyebrow: "قوانین استفاده",
    title: "شرایط استفاده از خدمات RINNA.",
    intro: "با استفاده از وب‌سایت و محیط‌های نمایشی RINNA، لطفاً شرایط زیر را در نظر داشته باشید.",
    sections: [
      ["نسخه نمایشی", "بخشی از اطلاعات، سفارش‌ها، قیمت‌ها و گزارش‌های پنل‌ها ممکن است نمونه و صرفاً برای نمایش جریان محصول باشند. تا زمان اعلام رسمی، این داده‌ها را پیشنهاد قطعی فروش یا تعهد تجاری تلقی نکنید."],
      ["قیمت و موجودی", "قیمت و موجودی نهایی باید پیش از هر معامله با تأمین‌کننده یا توزیع‌کننده مربوط تأیید شود. نمایش یک کالا در بازار به‌تنهایی به‌معنای تضمین موجودی یا امکان تحویل نیست."],
      ["مسئولیت حساب کاربری", "در نسخه عملیاتی، کاربر مسئول صحت اطلاعاتی است که در حساب خود ثبت می‌کند و باید از اطلاعات ورود خود محافظت کند. ورود واقعی و پرداخت آنلاین تا زمان اتصال سرویس‌های مربوط فعال نیست."],
      ["تغییر شرایط", "با توسعه خدمات ممکن است این شرایط به‌روزرسانی شود. نسخه منتشرشده در همین صفحه، مرجع اطلاع از آخرین تغییرات خواهد بود."]
    ]
  },
  support: {
    eyebrow: "راهنما و پشتیبانی",
    title: "برای ادامه مسیر کمکت می‌کنیم.",
    intro: "اگر در استفاده از بازار تأمین یا فضای همکاران پرسشی داری، درخواستت را از مسیر ارتباط با RINNA ثبت کن.",
    sections: [
      ["کسب‌وکارهای خریدار", "برای دسترسی به بازار، بررسی محصولات و شروع همکاری، فرم تماس را با نقش کسب‌وکار خریدار تکمیل کنید."],
      ["تولیدکنندگان", "برای مدیریت کاتالوگ، قیمت پایه و شبکه توزیع، از فضای تولیدکننده استفاده کنید."],
      ["توزیع‌کنندگان", "برای بررسی سفارش‌ها، مدیریت موجودی و محدوده ارسال، وارد فضای توزیع‌کننده شوید."]
    ]
  }
} as const;

type InfoPageKey = keyof typeof pageContent;
export function InfoPage({ page }: { page: InfoPageKey }) {
  const content = pageContent[page];
  return <><Navbar /><main className="rinna-route rinna-info-route" dir="rtl">
    <div className="rinna-info-hero"><span className="eyebrow">{content.eyebrow}</span><h1>{content.title}</h1><p>{content.intro}</p></div>
    <div className="rinna-info-content">{content.sections.map(([heading, body]) => <section className="rinna-info-section" key={heading}><h2>{heading}</h2><p>{body}</p></section>)}
      <div className="rinna-info-actions"><a className="btn" href="/contact">ارتباط با ما <ArrowLeft size={16}/></a><a className="rinna-back-link" href="/"><ArrowRight size={16}/> بازگشت به صفحه اصلی</a></div>
    </div>
  </main><Footer /></>;
}

export function NotFoundPage() {
  return <><Navbar /><main className="rinna-route rinna-not-found" dir="rtl"><span className="eyebrow">۴۰۴ · صفحه پیدا نشد</span><h1>این مسیر در RINNA وجود ندارد.</h1><p>ممکن است آدرس اشتباه باشد یا صفحه جابه‌جا شده باشد.</p><div><a className="btn" href="/">صفحه اصلی <ArrowLeft size={16}/></a><a className="rinna-back-link" href="/marketplace">رفتن به بازار تأمین</a></div></main><Footer /></>;
}
