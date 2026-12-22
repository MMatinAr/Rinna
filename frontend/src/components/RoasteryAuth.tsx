import { useState, type FormEvent } from "react";
import { ArrowLeft, Bean, KeyRound, ShieldCheck } from "lucide-react";
import Navbar from "./Navbar";
import Footer from "./Footer";
import { beginAuthVerification } from "../services/authVerification";
import { backendLogin, cafeApiFetch, clearBackendAuthSession, readApiError } from "../services/cafeApiClient";
import "./RoasteryAuth.css";

export default function RoasteryAuthPage() {
  const [username, setUsername] = useState(""), [password, setPassword] = useState(""), [message, setMessage] = useState(""), [busy, setBusy] = useState(false);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setMessage("");
    if (username.trim().length < 3 || password.length < 6) { setMessage("نام کاربری و رمز عبور معتبر را وارد کن."); return; }
    setBusy(true);
    try {
      const { session } = await backendLogin(username, password);
      const response = await cafeApiFetch("/roastery/me/");
      if (!response.ok) {
        const errorText = await readApiError(response, "این حساب دسترسی به پنل رستری ندارد.");
        clearBackendAuthSession();
        setMessage(errorText);
        return;
      }
      clearBackendAuthSession();
      beginAuthVerification({ destination: "roastery", backendAuth: session, roasteryUsername: username.trim(), returnTo: "/roastery" });
      window.location.href = "/verify-otp";
    } catch (error) {
      clearBackendAuthSession();
      setMessage(error instanceof Error ? error.message : "ورود ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };
  return <><Navbar /><main className="ra-page" dir="rtl"><section className="ra-card"><a className="ra-brand" href="/coffeeMarket"><span><Bean size={21} /></span><b>RINNA</b><small>ROASTERY PARTNER</small></a><div className="ra-icon"><KeyRound size={25} /></div><span className="ra-kicker">ROASTERY OWNER ACCESS</span><h1>ورود به پنل رستری</h1><p>برای مدیریت محصولات، موجودی و سفارش‌های عمده وارد فضای کاری رستری شو.</p><form onSubmit={submit}><label>نام کاربری<input dir="ltr" autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} placeholder="roastery.username" /></label><label>رمز عبور<input dir="ltr" type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} placeholder="رمز عبور" /></label><button type="submit" disabled={busy}>{busy ? "در حال ورود…" : "ادامه و دریافت کد تأیید"} <ArrowLeft size={16} /></button>{message && <small className="ra-error" role="alert">{message}</small>}</form><div className="ra-note"><ShieldCheck size={16} /><span>اعتبارسنجی حساب و رمز عبور از طریق سرور RINNA انجام می‌شود؛ فقط کاربران عضو رستری امکان ورود دارند.</span></div><a className="ra-join" href="/contact?role=roastery">هنوز همکار RINNA نیستی؟ ثبت درخواست همکاری رستری <ArrowLeft size={15} /></a></section></main><Footer /></>;
}
