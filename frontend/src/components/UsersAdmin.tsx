import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw, ShieldCheck, UserRound, Users } from "lucide-react";
import { cafeApiGetAll } from "../services/cafeApiClient";

type AdminUser = {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
  role: "user" | "admin" | string;
};

const roleLabel = (role: string) => role === "admin" ? "مدیر سامانه" : "کاربر";
const fullName = (user: AdminUser) => `${user.first_name || ""} ${user.last_name || ""}`.trim() || "—";
const fa = (value: number) => value.toLocaleString("fa-IR");

// بخش مدیریت کاربران پنل ادمین: فهرست واقعی حساب‌ها را از GET /auth/ (فقط staff) می‌خواند.
export default function UsersAdmin() {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setUsers(await cafeApiGetAll<AdminUser>("/auth/"));
    } catch (loadError) {
      setUsers([]);
      setError(loadError instanceof Error ? loadError.message : "دریافت فهرست کاربران ناموفق بود.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const visible = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return users;
    return users.filter(user =>
      [user.username, user.first_name, user.last_name, user.email, user.phone, user.role]
        .some(value => (value || "").toLowerCase().includes(term))
    );
  }, [users, query]);

  const admins = users.filter(user => user.role === "admin").length;

  return <section className="admin-users" dir="rtl">
    <div className="admin-stat-grid">
      <article>
        <span className="admin-stat-icon"><Users size={18} /></span>
        <small>کل کاربران</small>
        <strong>{fa(users.length)}</strong>
        <em>ثبت‌شده در سرور RINNA</em>
      </article>
      <article>
        <span className="admin-stat-icon"><ShieldCheck size={18} /></span>
        <small>مدیران سامانه</small>
        <strong>{fa(admins)}</strong>
        <em>حساب‌های staff</em>
      </article>
      <article>
        <span className="admin-stat-icon"><UserRound size={18} /></span>
        <small>کاربران عادی</small>
        <strong>{fa(users.length - admins)}</strong>
        <em>خریدار، کافه و رستری</em>
      </article>
    </div>

    <section className="admin-panel admin-data-panel">
      <div className="admin-panel-head">
        <div><h3>فهرست کاربران</h3><p>حساب‌های ثبت‌شده از سرور؛ این فهرست فقط برای حساب مدیر سامانه قابل مشاهده است.</p></div>
        <div className="admin-row-action-group">
          <label className="admin-search"><input value={query} onChange={e => setQuery(e.target.value)} placeholder="جست‌وجوی نام کاربری، نام، موبایل یا رایانامه" /></label>
          <button className="admin-export-btn" onClick={() => void load()} disabled={loading}><RefreshCw size={14} /> تازه‌سازی</button>
        </div>
      </div>
      {error && <p className="co-message" role="alert">{error}</p>}
      <div className="admin-table-wrap"><table>
        <thead><tr><th>شناسه</th><th>نام کاربری</th><th>نام</th><th>رایانامه</th><th>موبایل</th><th>نقش</th></tr></thead>
        <tbody>
          {visible.map(user => <tr key={user.id}>
            <td>{user.id}</td>
            <td dir="ltr"><b>@{user.username}</b></td>
            <td>{fullName(user)}</td>
            <td dir="ltr">{user.email || "—"}</td>
            <td dir="ltr">{user.phone || "—"}</td>
            <td><span className={user.role === "admin" ? "admin-pill-ok" : "admin-pill-muted"}>{roleLabel(user.role)}</span></td>
          </tr>)}
        </tbody>
      </table></div>
      {loading && !users.length && <div className="admin-empty"><RefreshCw size={25} /><b>در حال دریافت کاربران از سرور…</b></div>}
      {!loading && !error && visible.length === 0 && <div className="admin-empty"><Users size={25} /><b>کاربری با این مشخصات پیدا نشد</b><span>عبارت جست‌وجو را تغییر بده یا فهرست را تازه کن.</span></div>}
    </section>
  </section>;
}
