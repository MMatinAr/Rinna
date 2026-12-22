import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { RefreshCw, Trash2, UserPlus } from "lucide-react";
import { getBackendMe } from "../services/cafeApiClient";
import {
  addRoasteryEmployee,
  fetchRoasteryEmployees,
  removeRoasteryEmployee,
  updateRoasteryEmployee,
  type RoasteryEmployee,
} from "../services/roasteryOperationsApi";

const roleLabel = (role: string) => role === "admin" ? "مدیر" : "کارمند";
const joinedLabel = (value?: string | null) => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium" }).format(date);
};

export default function RoasteryEmployees() {
  const [employees, setEmployees] = useState<RoasteryEmployee[]>([]);
  const [myUsername, setMyUsername] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [username, setUsername] = useState("");
  const [role, setRole] = useState<"admin" | "employee">("employee");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [rows, me] = await Promise.all([
        fetchRoasteryEmployees(),
        getBackendMe().catch(() => null),
      ]);
      setEmployees(rows);
      setMyUsername(me?.username || "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "دریافت کارکنان رستری ناموفق بود.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const myMembership = useMemo(
    () => myUsername ? employees.find(row => row.username.toLowerCase() === myUsername.toLowerCase()) || null : null,
    [employees, myUsername]
  );
  const canManage = myMembership ? myMembership.role === "admin" : true;

  const addEmployee = async (event: FormEvent) => {
    event.preventDefault();
    const trimmed = username.trim();
    if (!trimmed) { setError("نام کاربری را وارد کن."); setNotice(""); return; }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const created = await addRoasteryEmployee({ username: trimmed, role });
      setEmployees(current => [...current, created]);
      setUsername("");
      setRole("employee");
      setNotice(`کاربر «${created.username}» به عنوان ${roleLabel(created.role)} افزوده شد.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "افزودن کارمند ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const changeRole = async (row: RoasteryEmployee) => {
    const nextRole = row.role === "admin" ? "employee" : "admin";
    if (!window.confirm(`نقش «${row.username}» به «${roleLabel(nextRole)}» تغییر کند؟`)) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await updateRoasteryEmployee(row.id, { role: nextRole });
      setEmployees(current => current.map(item => item.id === row.id ? updated : item));
      setNotice(`نقش «${row.username}» به ${roleLabel(updated.role)} تغییر کرد.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "تغییر نقش کارمند ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const toggleActive = async (row: RoasteryEmployee) => {
    if (row.is_active && !window.confirm(`دسترسی «${row.username}» به پنل رستری موقتاً غیرفعال شود؟`)) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await updateRoasteryEmployee(row.id, { is_active: !row.is_active });
      setEmployees(current => current.map(item => item.id === row.id ? updated : item));
      setNotice(updated.is_active ? `دسترسی «${row.username}» فعال شد.` : `دسترسی «${row.username}» غیرفعال شد.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "تغییر وضعیت کارمند ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const removeEmployee = async (row: RoasteryEmployee) => {
    if (!window.confirm(`عضویت «${row.username}» در این رستری حذف شود؟ دسترسی او به پنل رستری از بین می‌رود.`)) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await removeRoasteryEmployee(row.id);
      setEmployees(current => current.filter(item => item.id !== row.id));
      setNotice(`کاربر «${row.username}» از کارکنان رستری حذف شد.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "حذف کارمند ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  return <section className="rd-card">
    <div className="rd-card-heading">
      <div><h3>کارکنان رستری</h3><p>کاربران دارای دسترسی به پنل رستری؛ فقط کاربری که از قبل در RINNA ثبت‌نام کرده را می‌توان افزود.</p></div>
      <button type="button" className="rd-export-btn" onClick={() => void load()} disabled={loading}><RefreshCw size={14} /> به‌روزرسانی</button>
    </div>

    {canManage
      ? <form className="rd-employee-add" onSubmit={addEmployee}>
        <label>نام کاربری<input dir="ltr" value={username} onChange={e => setUsername(e.target.value)} placeholder="username" autoComplete="off" /></label>
        <label>نقش<select value={role} onChange={e => setRole(e.target.value as "admin" | "employee")}>
          <option value="employee">کارمند</option>
          <option value="admin">مدیر</option>
        </select></label>
        <button className="rd-primary" type="submit" disabled={busy || loading}><UserPlus size={16} /> افزودن کارمند</button>
      </form>
      : <div className="rd-section-note"><span><b>دسترسی محدود</b><small>فقط مدیر رستری می‌تواند کارکنان را اضافه، ویرایش یا حذف کند.</small></span></div>}

    {error && <p className="rd-inline-error" role="alert">{error}</p>}
    {notice && <p className="rd-inline-success" role="status">{notice}</p>}

    {loading
      ? <div className="rd-empty">در حال دریافت کارکنان…</div>
      : employees.length
        ? <div className="rd-table-wrap"><table className="rd-table">
          <thead><tr><th>نام کاربری</th><th>نقش</th><th>وضعیت</th><th>تاریخ عضویت</th>{canManage && <th>عملیات</th>}</tr></thead>
          <tbody>{employees.map(row => <tr key={row.id}>
            <td><b dir="ltr">{row.username}</b>{myMembership?.id === row.id && <small>حساب شما</small>}</td>
            <td><span className={row.role === "admin" ? "rd-status active" : "rd-status draft"}>{roleLabel(row.role)}</span></td>
            <td><span className={row.is_active ? "rd-status active" : "rd-status low"}>{row.is_active ? "فعال" : "غیرفعال"}</span></td>
            <td><small>{joinedLabel(row.created_at)}</small></td>
            {canManage && <td><div className="rd-row-actions">
              <button type="button" onClick={() => void changeRole(row)} disabled={busy}>{row.role === "admin" ? "تبدیل به کارمند" : "ارتقا به مدیر"}</button>
              <button type="button" onClick={() => void toggleActive(row)} disabled={busy}>{row.is_active ? "غیرفعال‌سازی" : "فعال‌سازی"}</button>
              <button type="button" className="danger" onClick={() => void removeEmployee(row)} disabled={busy} aria-label={`حذف ${row.username}`}><Trash2 size={15} /></button>
            </div></td>}
          </tr>)}</tbody>
        </table></div>
        : <div className="rd-empty">هنوز کارمندی برای این رستری ثبت نشده است.</div>}
  </section>;
}
