import { useEffect, useState, type FormEvent } from "react";
import { Eye, EyeOff, Link2, ShieldAlert } from "lucide-react";
import { apiErrorMessage, cafeApiUrl, getBackendAuthSession, saveBackendAuthSession, type BackendUser } from "../services/cafeApiClient";
import { grantCafePortalAccess } from "../services/authVerification";
import {
  acceptInvitation,
  invitationRoleLabel,
  invitationStatusLabel,
  lookupInvitation,
  type InvitationLookup,
} from "../data/invitations";

type AcceptInviteResponse = {
  access?: string;
  refresh?: string;
  user?: BackendUser;
  cafe?: { slug?: string; role?: string };
  detail?: string;
};

type Phase = "checking" | "manufacturer" | "cafe" | "error";

export default function InvitationLanding() {
  const token = window.location.pathname.split("/").filter(Boolean)[1] || "";
  const [phase, setPhase] = useState<Phase>(token ? "checking" : "cafe");
  const [manufacturerInvite, setManufacturerInvite] = useState<InvitationLookup | null>(null);
  const [loadError, setLoadError] = useState("");
  const [acceptBusy, setAcceptBusy] = useState(false);
  const [acceptError, setAcceptError] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const signedIn = Boolean(getBackendAuthSession());

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    lookupInvitation(token)
      .then((result) => {
        if (cancelled) return;
        if (result) {
          setManufacturerInvite(result);
          setPhase("manufacturer");
        } else {
          setPhase("cafe");
        }
      })
      .catch((caught) => {
        if (cancelled) return;
        setLoadError(caught instanceof Error ? caught.message : "بررسی دعوت‌نامه ناموفق بود.");
        setPhase("error");
      });
    return () => { cancelled = true; };
  }, [token]);

  useEffect(() => {
    if (phase !== "manufacturer" || !manufacturerInvite || manufacturerInvite.status !== "pending") return;
    if (signedIn) return;
    window.location.replace("/login?next=" + encodeURIComponent("/invite/" + token));
  }, [phase, manufacturerInvite, signedIn, token]);

  const acceptManufacturerInvite = async () => {
    setAcceptBusy(true);
    setAcceptError("");
    try {
      const result = await acceptInvitation(token);
      window.location.href = result.target_type === "distributor" ? "/distributor" : "/business/";
    } catch (caught) {
      setAcceptError(caught instanceof Error ? caught.message : "پذیرش دعوت‌نامه ناموفق بود.");
      setAcceptBusy(false);
    }
  };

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
      saveBackendAuthSession({ access: data.access, refresh: data.refresh });
      const slug = data.cafe?.slug || "";
      const username = data.user?.username || "";
      if (slug && username) {
        grantCafePortalAccess(slug, username, data.cafe?.role === "manager" ? "owner" : "staff");
        window.location.href = `/${encodeURIComponent(slug)}/${encodeURIComponent(username)}`;
      } else {
        window.location.href = "/";
      }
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

      {!token && <p>شناسه دعوت در نشانی وجود ندارد. از لینک کامل ارسالی مدیر کافه یا تولیدکننده استفاده کن.</p>}

      {token && phase === "checking" && <p>در حال بررسی دعوت‌نامه…</p>}

      {token && phase === "error" && <>
        <p>بررسی دعوت‌نامه با خطا روبه‌رو شد.</p>
        <p className="rinna-invitation-error" role="alert">{loadError}</p>
      </>}

      {token && phase === "manufacturer" && manufacturerInvite && <>
        <p>
          {manufacturerInvite.target_name ? `دعوت برای «${manufacturerInvite.target_name}»` : "دعوت به عضویت در شبکهٔ تولیدکننده"}
          {" · "}{manufacturerInvite.target_type === "distributor" ? "پخش‌کننده" : "صاحب کسب‌وکار"}
          {" · "}نقش: {invitationRoleLabel(manufacturerInvite.role, manufacturerInvite.target_type)}
        </p>
        {manufacturerInvite.status !== "pending" ? (
          <div className="rinna-invitation-warning"><ShieldAlert size={18}/><span>وضعیت این دعوت‌نامه: {invitationStatusLabel(manufacturerInvite.status)}. استفاده از این لینک ممکن نیست.</span></div>
        ) : !signedIn ? (
          <div className="rinna-invitation-warning"><ShieldAlert size={18}/><span>برای پذیرش دعوت ابتدا وارد حساب خود شوید؛ در حال انتقال به صفحهٔ ورود…</span></div>
        ) : (
          <>
            <button type="button" className="rinna-invitation-submit" disabled={acceptBusy} onClick={() => void acceptManufacturerInvite()}>{acceptBusy ? "در حال پذیرش…" : "پذیرش دعوت"}</button>
            {acceptError && <p className="rinna-invitation-error" role="alert">{acceptError}</p>}
          </>
        )}
        <small className="rinna-invitation-hint">این دعوت‌نامه یک‌بارمصرف است و پس از پذیرش معتبر نخواهد بود.</small>
      </>}

      {token && phase === "cafe" && <>
        <p>برای فعال‌سازی عضویت در کافه و ورود به فضای کاری، دعوت را بپذیر.</p>
        <form className="rinna-invitation-form" onSubmit={accept}>
          <label htmlFor="rinna-invite-password">رمز عبور (برای حساب جدید)</label>
          <div className="rinna-invitation-password">
            <input id="rinna-invite-password" dir="ltr" type={showPassword ? "text" : "password"} value={password}
              onChange={event => setPassword(event.target.value)} autoComplete="new-password" placeholder="اگر حساب دارید خالی بگذارید"/>
            <button type="button" onClick={() => setShowPassword(value => !value)} aria-label="نمایش رمز">{showPassword ? <EyeOff size={16}/> : <Eye size={16}/>}</button>
          </div>
          <small className="rinna-invitation-hint">اگر با شماره موبایل دعوت شده‌اید و تاکنون حسابی نداشته‌اید، یک رمز عبور حداقل ۸ کاراکتری تعیین کنید.</small>
          <button type="submit" className="rinna-invitation-submit" disabled={busy}>{busy ? "در حال بررسی…" : "پذیرش دعوت و ورود"}</button>
          {error && <p className="rinna-invitation-error" role="alert">{error}</p>}
        </form>
      </>}

      {!token && <div className="rinna-invitation-warning"><ShieldAlert size={18}/><span>لینک دعوت باید شامل شناسه یک‌بارمصرف باشد که توسط مدیر کافه یا تولیدکننده ساخته شده است.</span></div>}
      <a href="/">بازگشت به وب‌سایت</a>
    </section>
  </main>;
}
