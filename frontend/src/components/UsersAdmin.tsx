import { useEffect, useState } from "react";
import { CheckCircle2, ShieldCheck, UserRound } from "lucide-react";
import { getCoffeeAuthSession } from "../services/coffeeMarketIdentity";
import { readAccountProfile, type AccountProfile } from "../services/accountSync";

// بخش مدیریت کاربران پنل ادمین: نشست فعال مرورگر و حساب همگام‌شده را نشان می‌دهد.
// فهرست و مدیریت حساب‌های خریدار و کافه به سرویس مدیریت کاربران در سرور نیاز دارد
// که هنوز پیاده‌سازی نشده است؛ این بخش فعلاً فقط وضعیت نشست جاری را نمایش می‌دهد.
export default function UsersAdmin() {
  const [profile, setProfile] = useState<AccountProfile | null>(() => readAccountProfile());
  const [role, setRole] = useState<string>("");

  const refresh = () => {
    setProfile(readAccountProfile());
    const session = getCoffeeAuthSession();
    setRole(session ? (session.role === "cafe-owner" ? "صاحب کافه" : "خریدار") : "");
  };

  useEffect(() => {
    refresh();
    window.addEventListener("storage", refresh);
    window.addEventListener("rinna:coffee-auth-updated", refresh);
    window.addEventListener("rinna:account-updated", refresh);
    return () => {
      window.removeEventListener("storage", refresh);
      window.removeEventListener("rinna:coffee-auth-updated", refresh);
      window.removeEventListener("rinna:account-updated", refresh);
    };
  }, []);

  return <section className="admin-users" dir="rtl">
    <div className="admin-stat-grid">
      <article>
        <span className="admin-stat-icon"><UserRound size={18} /></span>
        <small>حساب همگام‌شده</small>
        <strong>{profile ? "۱" : "۰"}</strong>
        <em>بین سایت اصلی و بازار قهوه</em>
      </article>
      <article>
        <span className="admin-stat-icon"><ShieldCheck size={18} /></span>
        <small>وضعیت نشست</small>
        <strong>{profile ? "فعال" : "بدون نشست"}</strong>
        <em>در همین مرورگر</em>
      </article>
    </div>

    <section className="admin-panel">
      <div className="admin-panel-head">
        <div><h3>نشست فعال این مرورگر</h3><p>سینک هویت واحد بین سایت اصلی و بازار قهوه</p></div>
        <CheckCircle2 size={18} />
      </div>
      {profile
        ? <div className="admin-health-row">
            <span>{role || "کاربر"} · {profile.username}</span>
            <b className="ok">{profile.fullName} وارد شده است</b>
          </div>
        : <div className="admin-health-row">
            <span>هیچ حسابی وارد نشده است</span>
            <b>بدون نشست فعال</b>
          </div>}
    </section>

    <section className="admin-panel admin-placeholder">
      <div className="admin-placeholder-icon"><UserRound size={28} /></div>
      <h3>مدیریت حساب‌های کاربران</h3>
      <p>فهرست کاربران خریدار و صاحبان کافه در پایگاه‌داده سرور نگهداری می‌شود؛ سرویس مدیریت کاربران در سرور هنوز پیاده‌سازی نشده است. پس از افزودن آن، مسدودسازی حساب، تغییر رمز عبور و بررسی کاربران از همین بخش انجام می‌شود.</p>
    </section>
  </section>;
}
