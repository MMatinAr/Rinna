import { useState, type FormEvent } from "react";
import { Eye, EyeOff, Link2, ShieldAlert } from "lucide-react";
import { apiErrorMessage, cafeApiUrl, type BackendAuthSession, type BackendUser } from "../services/cafeApiClient";
import { beginAuthVerification } from "../services/authVerification";

type AcceptInviteResponse = {
  access?: string;
  refresh?: string;
  user?: BackendUser;
  cafe?: { slug?: string; role?: string };
  detail?: string;
};

export default function InvitationLanding() {
  const token = window.location.pathname.split("/").filter(Boolean)[1] || "";
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const accept = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) { setError("شناسه دعوت در نشانی وجود ندارد."); return; }
    if (password && password.length < 8) { setError("رمز عبور باید حداقل ۸ کاراکتر باشد."); return; }
    setBusy(true); setError("");
    try {
      const response = await fetch(cafeApiUrl("/auth/accept-invite/"), {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(password ? { token, password } : { token })
      });
      const data = (await response.json().catch(() => ({}))) as AcceptInviteResponse;
      if (!response.ok || !data.access || !data.refresh) {
        throw new Error(apiErrorMessage(data, "پذیرش دعوت‌نامه ناموفق بود."));
      }
      // The tokens are carried by the verification challenge and stored by the OTP page on success.
      const session: BackendAuthSession = { access: data.access, refresh: data.refresh };
      const slug = data.cafe?.slug || "";
      const username = data.user?.username || "";
      beginAuthVerification({
        destination: "cafe-portal",
        backendAuth: session,
        cafePortal: slug ? { slug, username, role: data.cafe?.role === "manager" ? "owner" : "staff" } : undefined,
        returnTo: slug && username ? `/${encodeURIComponent(slug)}/${encodeURIComponent(username)}` : "/login"
      });
      window.location.href = "/verify-otp";
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "پذیرش دعوت‌نامه ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  return <main className="rinna-invitation-page" dir="rtl">
    <section>
      <span className="rinna-invitation-icon"><Link2 size={25}/></span>
      <small>RINNA SECURE INVITATION</small>
      <h1>دعوت به فضای کاری RINNA</h1>
      {token
        ? <p>برای فعال‌سازی عضویت در کافه و ورود به فضای کاری، دعوت را بپذیر.</p>
        : <p>شناسه دعوت در نشانی وجود ندارد. از لینک کامل ارسالی مدیر کافه استفاده کن.</p>}
      {token && <form className="rinna-invitation-form" onSubmit={accept}>
        <label htmlFor="rinna-invite-password">رمز عبور (برای حساب جدید)</label>
        <div className="rinna-invitation-password">
          <input id="rinna-invite-password" dir="ltr" type={showPassword ? "text" : "password"} value={password}
            onChange={event => setPassword(event.target.value)} autoComplete="new-password" placeholder="اگر حساب دارید خالی بگذارید"/>
          <button type="button" onClick={() => setShowPassword(value => !value)} aria-label="نمایش رمز">{showPassword ? <EyeOff size={16}/> : <Eye size={16}/>}</button>
        </div>
        <small className="rinna-invitation-hint">اگر با شماره موبایل دعوت شده‌اید و تاکنون حسابی نداشته‌اید، یک رمز عبور حداقل ۸ کاراکتری تعیین کنید.</small>
        <button type="submit" className="rinna-invitation-submit" disabled={busy}>{busy ? "در حال بررسی…" : "پذیرش دعوت و ورود"}</button>
        {error && <p className="rinna-invitation-error" role="alert">{error}</p>}
      </form>}
      {!token && <div className="rinna-invitation-warning"><ShieldAlert size={18}/><span>لینک دعوت باید شامل شناسه یک‌بارمصرف باشد که توسط مدیر کافه ساخته شده است.</span></div>}
      <a href="/">بازگشت به وب‌سایت</a>
    </section>
  </main>;
}
