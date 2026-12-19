import { useEffect, useState, type CSSProperties, type MouseEvent as ReactMouseEvent } from "react";
import CafeWorkspace from "./CafeWorkspace";
import { ArrowRight, Check, ChevronDown, Eye, EyeOff, KeyRound, Plus, ShieldCheck, Store, Users } from "lucide-react";
import type { CafeAccount, CafeStaffAccount } from "../data/cafeOnboarding";
import { clearCoffeeAuthSession } from "../services/coffeeMarketIdentity";
import {
  backendLogin, backendLogout, backendUserName, cafeApiGetAll, cafeApiJson, cafeApiMutation,
  clearBackendAuthSession, getBackendAuthSession, getBackendMe, getCafeMembership,
  type BackendMembership, type BackendUser
} from "../services/cafeApiClient";
import { beginAuthVerification, clearCafePortalAccess } from "../services/authVerification";
import "./CafeOnboarding.css";

type ServerEmployee = {
  id: number;
  username: string;
  phone: string;
  role: "manager" | "accountant" | "cashier" | "employee";
  is_active: boolean;
  invitation_status: string | null;
  created_at: string;
  invitation_token?: string;
  invitation_expires_at?: string | null;
};

type EmployeeRole = ServerEmployee["role"];

const roleLabel = (role: string) =>
  role === "manager" ? "مدیر" : role === "accountant" ? "حسابدار" : role === "cashier" ? "صندوق‌دار" : "کارمند";
const employeeLabel = (employee: ServerEmployee) => employee.username || employee.phone || `کاربر #${employee.id}`;

type CoSelectOption = { label: string; value: string };
function CoSelect({ value, onChange, options }: { value: string; onChange: (value: string) => void; options: CoSelectOption[] }) {
  const [open, setOpen] = useState(false);
  const selected = options.find(option => option.value === value) || options[0];
  return <div className={`co-select${open ? " is-open" : ""}`}>
    <button type="button" className="co-select-trigger" aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen(current => !current)}>
      <span>{selected?.label || "انتخاب کنید"}</span><ChevronDown size={16}/>
    </button>
    {open && <>
      <button type="button" className="co-select-backdrop" aria-label="بستن فهرست انتخاب" onClick={() => setOpen(false)}/>
      <div className="co-select-menu" role="listbox" aria-label="انتخاب نقش">
        {options.map(option => <button type="button" role="option" aria-selected={value === option.value} className={`co-select-option${value === option.value ? " selected" : ""}`} key={option.value} onClick={() => { onChange(option.value); setOpen(false); }}>
          <span>{option.label}</span>{value === option.value && <Check size={15}/>}
        </button>)}
      </div>
    </>}
  </div>;
}

function buildAccount(slug: string, cafeName: string, ownerName: string, staff: CafeStaffAccount[]): CafeAccount {
  return {
    id: `server:${slug}`, requestId: "", cafeName, ownerName, phone: "", city: "", slug,
    username: ownerName, password: "", active: true, verified: true, verificationStatus: "verified",
    createdAt: new Date().toISOString(), staff
  };
}

export default function CafePortal() {
  const parts = window.location.pathname.split("/").filter(Boolean);
  const slug = decodeURIComponent(parts[0] || "");
  const routeUsername = decodeURIComponent(parts[1] || "");
  const portalDark = localStorage.getItem(`rinna-cafe:${slug}:rinna-cafe-theme`) === "dark";
  const portalBrand = localStorage.getItem(`rinna-cafe:${slug}:rinna-cafe-brand`) || "#416b55";
  const portalStyle = { "--co-accent": portalBrand } as CSSProperties;

  const [phase, setPhase] = useState<"loading" | "login" | "ready">("loading");
  const [membership, setMembership] = useState<BackendMembership | null>(null);
  const [account, setAccount] = useState<CafeAccount | null>(null);
  const [me, setMe] = useState<BackendUser | null>(null);
  const [employees, setEmployees] = useState<ServerEmployee[]>([]);
  const [username, setUsername] = useState(routeUsername);
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [tab, setTab] = useState<"home" | "settings" | "staff">("home");
  const [newStaff, setNewStaff] = useState<{ mode: "username" | "phone"; identifier: string; role: "cashier" | "accountant" | "employee" }>({ mode: "username", identifier: "", role: "cashier" });
  const [editingEmployee, setEditingEmployee] = useState<ServerEmployee | null>(null);
  const [inviteLink, setInviteLink] = useState("");
  const [editCurrent, setEditCurrent] = useState("");
  const [editNew, setEditNew] = useState("");
  const [editConfirm, setEditConfirm] = useState("");

  const applyServerWorkspace = async (nextMembership: BackendMembership) => {
    const encodedSlug = encodeURIComponent(slug);
    const [rows, cafe, profile] = await Promise.all([
      cafeApiGetAll<ServerEmployee>(`/cafe/${encodedSlug}/employees/`).catch(() => [] as ServerEmployee[]),
      cafeApiJson<{ name?: string }>(`/cafe/${encodedSlug}/me/`).catch(() => ({} as { name?: string })),
      getBackendMe().catch(() => null)
    ]);
    const list: ServerEmployee[] = rows.length ? rows : [{
      id: 0, username: nextMembership.username, phone: nextMembership.phone, role: nextMembership.role,
      is_active: true, invitation_status: null, created_at: ""
    }];
    const manager = list.find(employee => employee.role === "manager");
    const ownerName = manager?.username || (profile ? backendUserName(profile) : nextMembership.username);
    const staff: CafeStaffAccount[] = list
      .filter(employee => employee.role !== "manager")
      .map(employee => ({
        id: String(employee.id), name: employeeLabel(employee),
        role: employee.role === "accountant" ? "accountant" : "cashier",
        username: employeeLabel(employee), password: "", active: employee.is_active, createdAt: employee.created_at
      }));
    setEmployees(list);
    setMembership(nextMembership);
    setMe(profile);
    setAccount(buildAccount(slug, cafe.name || nextMembership.cafeName || slug, ownerName, staff));
    setPhase("ready");
  };

  useEffect(() => {
    let active = true;
    (async () => {
      if (!slug || !getBackendAuthSession()) { setPhase("login"); return; }
      try {
        const nextMembership = await getCafeMembership(slug);
        if (!active) return;
        if (!nextMembership) { setPhase("login"); return; }
        await applyServerWorkspace(nextMembership);
      } catch {
        if (active) setPhase("login");
      }
    })();
    return () => { active = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug]);

  const login = async () => {
    if (!username.trim() || !password) { setMessage("نام کاربری و رمز عبور را وارد کن."); return; }
    setBusy(true); setMessage("");
    try {
      const { session } = await backendLogin(username, password);
      const nextMembership = await getCafeMembership(slug).catch(() => null);
      if (!nextMembership) {
        clearBackendAuthSession();
        setMessage("این حساب عضو فعال این کافه نیست.");
        return;
      }
      clearBackendAuthSession();
      beginAuthVerification({
        destination: "cafe-portal",
        backendAuth: session,
        cafePortal: { slug, username: nextMembership.username, role: nextMembership.role === "manager" ? "owner" : "staff" },
        returnTo: `/${encodeURIComponent(slug)}/${encodeURIComponent(nextMembership.username)}`
      });
      window.location.href = "/verify-otp";
    } catch (error) {
      clearBackendAuthSession();
      setMessage(error instanceof Error ? error.message : "ورود ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const logout = async () => {
    await backendLogout();
    clearCoffeeAuthSession();
    clearCafePortalAccess(slug, membership?.username || routeUsername);
    setAccount(null); setMembership(null); setEmployees([]); setPassword(""); setTab("home");
    setInviteLink(""); setEditingEmployee(null); setMessage(""); setPhase("login");
  };

  const refreshEmployees = async () => {
    try {
      const rows = await cafeApiGetAll<ServerEmployee>(`/cafe/${encodeURIComponent(slug)}/employees/`);
      if (rows.length) setEmployees(rows);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "دریافت فهرست کارکنان ناموفق بود.");
    }
  };

  const addStaff = async () => {
    const identifier = newStaff.identifier.trim();
    if (!identifier) { setMessage(newStaff.mode === "username" ? "نام کاربری کاربر را وارد کن." : "شماره موبایل را وارد کن."); return; }
    setBusy(true); setMessage(""); setInviteLink("");
    try {
      const body = newStaff.mode === "username"
        ? { username: identifier, role: newStaff.role }
        : { phone: identifier, role: newStaff.role };
      const created = await cafeApiMutation<ServerEmployee>(
        `/cafe/${encodeURIComponent(slug)}/employees/`, "POST", body, "افزودن کارمند ناموفق بود."
      );
      if (created?.invitation_token) setInviteLink(`${window.location.origin}/invite/${created.invitation_token}`);
      const mode = newStaff.mode;
      setNewStaff({ mode, identifier: "", role: "cashier" });
      await refreshEmployees();
      setMessage(mode === "phone" ? "دعوت‌نامه ساخته شد و لینک آن آماده است." : "کارمند به کافه اضافه شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "افزودن کارمند ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const toggleEmployee = async (employee: ServerEmployee) => {
    setBusy(true); setMessage("");
    try {
      await cafeApiMutation(
        `/cafe/${encodeURIComponent(slug)}/employees/${employee.id}/`, "PATCH",
        { is_active: !employee.is_active }, "تغییر وضعیت کارمند ناموفق بود."
      );
      await refreshEmployees();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "تغییر وضعیت کارمند ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const saveEmployeeEdit = async () => {
    if (!editingEmployee) return;
    setBusy(true); setMessage("");
    try {
      await cafeApiMutation(
        `/cafe/${encodeURIComponent(slug)}/employees/${editingEmployee.id}/`, "PATCH",
        { role: editingEmployee.role, is_active: editingEmployee.is_active }, "ویرایش کارمند ناموفق بود."
      );
      setEditingEmployee(null);
      await refreshEmployees();
      setMessage("اطلاعات کارمند ذخیره شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "ویرایش کارمند ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const resendInvite = async (employee: ServerEmployee) => {
    setBusy(true); setMessage(""); setInviteLink("");
    try {
      const data = await cafeApiMutation<{ invitation_token?: string }>(
        `/cafe/${encodeURIComponent(slug)}/employees/${employee.id}/resend-invite/`, "POST", {},
        "ارسال مجدد دعوت‌نامه ناموفق بود."
      );
      if (data?.invitation_token) setInviteLink(`${window.location.origin}/invite/${data.invitation_token}`);
      await refreshEmployees();
      setMessage("دعوت‌نامه جدید ساخته شد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "ارسال مجدد دعوت‌نامه ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const changePassword = async () => {
    if (!editCurrent || !editNew) { setMessage("رمز عبور فعلی و جدید را وارد کن."); return; }
    if (editNew.length < 8) { setMessage("رمز عبور جدید حداقل ۸ کاراکتر باشد."); return; }
    if (editNew !== editConfirm) { setMessage("تکرار رمز عبور مطابقت ندارد."); return; }
    setBusy(true); setMessage("");
    try {
      await cafeApiMutation(
        "/auth/change-password/", "POST",
        { current_password: editCurrent, new_password: editNew }, "تغییر رمز عبور ناموفق بود."
      );
      setEditCurrent(""); setEditNew(""); setEditConfirm("");
      setMessage("رمز عبور تغییر کرد.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "تغییر رمز عبور ناموفق بود.");
    } finally {
      setBusy(false);
    }
  };

  const copy = async (value: string) => {
    try { await navigator.clipboard.writeText(value); setMessage("کپی شد."); }
    catch { setMessage("متن را دستی انتخاب و کپی کن."); }
  };

  if (phase === "loading") return <main className="co-portal" dir="rtl" style={portalStyle}>
    <div className="co-login-card">
      <div className="co-login-brand"><span>R</span><div><b>RINNA</b><small>پنل اختصاصی کافه</small></div></div>
      <div className="co-login-icon"><ShieldCheck size={25}/></div>
      <h1>در حال بررسی حساب…</h1>
      <p>اطلاعات فضای کاری از سرور دریافت می‌شود.</p>
    </div>
  </main>;

  if (phase !== "ready" || !account || !membership) {
    if (!slug) return <main className="co-portal co-not-found" dir="rtl"><Store size={34}/><h1>این مسیر اختصاصی معتبر نیست</h1><p>آدرس کافه در نشانی مشخص نیست. از لینک ارسالی RINNA استفاده کن.</p><a href="/">بازگشت به سایت</a></main>;
    return <main className="co-portal" dir="rtl" style={portalStyle}>
      <div className="co-login-card">
        <div className="co-login-brand"><span>R</span><div><b>RINNA</b><small>پنل اختصاصی کافه</small></div></div>
        <div className="co-login-icon"><KeyRound size={25}/></div>
        <h1>ورود به پنل کافه</h1>
        <p>برای ادامه، نام کاربری و رمز عبور اختصاصی خود را وارد کن.</p>
        <form onSubmit={event => { event.preventDefault(); void login(); }}>
          <label>نام کاربری<input dir="ltr" value={username} onChange={e => setUsername(e.target.value)} autoComplete="username"/></label>
          <label>رمز عبور<div className="co-password-row"><input dir="ltr" type={showPassword ? "text" : "password"} value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password"/><button type="button" className="co-icon" onClick={() => setShowPassword(v => !v)} aria-label="نمایش رمز">{showPassword ? <EyeOff size={17}/> : <Eye size={17}/>}</button></div></label>
          <button type="submit" className="co-button co-primary co-full" disabled={busy}>{busy ? "در حال ورود…" : "ورود به پنل"} <ArrowRight size={16}/></button>
        </form>
        {message && <p className="co-message" role="alert">{message}</p>}
        <small className="co-login-foot">ورود با حساب کاربری ثبت‌شده در سرور RINNA انجام می‌شود.</small>
      </div>
    </main>;
  }

  const currentMember = employees.find(employee => employee.username.toLowerCase() === membership.username.toLowerCase()) || null;
  const currentRole = membership.role === "manager" ? "owner" : membership.role === "accountant" ? "accountant" : "cashier";
  const staffMember: CafeStaffAccount | undefined = currentRole === "owner" ? undefined : {
    id: String(currentMember?.id || 0),
    name: me ? (backendUserName(me) || membership.username) : membership.username,
    role: currentRole, username: membership.username, password: "", active: true, createdAt: ""
  };
  const managedEmployees = employees.filter(employee => employee.role !== "manager");
  const backdropless = (action: () => void) => (event: ReactMouseEvent) => { if (event.target === event.currentTarget) action(); };

  return <>
    <CafeWorkspace
      cafeAccount={account}
      staffMember={staffMember}
      onLogout={() => void logout()}
      onManageStaff={() => { setMessage(""); setInviteLink(""); setEditingEmployee(null); setTab("staff"); }}
      onManageCredentials={() => { setMessage(""); setTab("settings"); }}
    />
    {tab === "staff" && currentRole === "owner" && <div className={`co-modal-backdrop co-integrated-modal-backdrop${portalDark ? " co-dark" : ""}`} style={portalStyle} onMouseDown={backdropless(() => setTab("home"))}><div className="co-modal co-staff-integrated-modal" onMouseDown={event => event.stopPropagation()}>
      <div className="co-modal-head"><div><span className="co-eyebrow">CAFE TEAM</span><h2>مدیریت کارکنان</h2><p>کارکنان از حساب‌های واقعی سرور مدیریت می‌شوند.</p></div><button className="co-icon" onClick={() => setTab("home")} aria-label="بستن">×</button></div>
      <div className="co-integrated-staff-create">
        <h3>افزودن کارمند</h3>
        <div className="co-form-grid">
          <label>روش افزودن<CoSelect value={newStaff.mode} onChange={value => setNewStaff(state => ({ ...state, mode: value as "username" | "phone", identifier: "" }))} options={[{ label: "نام کاربری کاربر موجود", value: "username" }, { label: "شماره موبایل (دعوت‌نامه)", value: "phone" }]}/></label>
          <label>{newStaff.mode === "username" ? "نام کاربری" : "شماره موبایل"}<input dir="ltr" value={newStaff.identifier} onChange={e => setNewStaff(state => ({ ...state, identifier: e.target.value }))}/></label>
          <label>نقش<CoSelect value={newStaff.role} onChange={value => setNewStaff(state => ({ ...state, role: value as typeof state.role }))} options={[{ label: "صندوق‌دار", value: "cashier" }, { label: "حسابدار", value: "accountant" }, { label: "کارمند", value: "employee" }]}/></label>
        </div>
        <div className="co-actions"><button className="co-button co-primary" onClick={() => void addStaff()} disabled={busy}><Plus size={16}/> {newStaff.mode === "phone" ? "ساخت دعوت‌نامه" : "افزودن کارمند"}</button></div>
      </div>
      <div className="co-integrated-staff-list">
        <div className="co-integrated-section-head"><h3>کاربران این کافه</h3><span>{managedEmployees.length} حساب</span></div>
        {managedEmployees.map(employee => <div className="co-account-row" key={employee.id}>
          <div><b>{employeeLabel(employee)}</b><small>{roleLabel(employee.role)} · {employee.is_active ? "فعال" : "غیرفعال"}{employee.invitation_status === "pending" ? " · در انتظار پذیرش دعوت" : ""}</small></div>
          <code dir="ltr">{window.location.origin}/{slug}/{employeeLabel(employee)}</code>
          <button className="co-button co-light" onClick={() => void copy(`${window.location.origin}/${slug}/${employeeLabel(employee)}`)}>کپی لینک</button>
          <button className="co-button co-light" onClick={() => void toggleEmployee(employee)} disabled={busy}>{employee.is_active ? "غیرفعال‌کردن" : "فعال‌سازی"}</button>
          {employee.invitation_status === "pending" && <button className="co-button co-light" onClick={() => void resendInvite(employee)} disabled={busy}>ارسال مجدد دعوت</button>}
          <button className="co-button co-light" onClick={() => setEditingEmployee({ ...employee })}>ویرایش</button>
        </div>)}
        {!managedEmployees.length && <p className="co-empty-inline">هنوز حساب کارمندی ساخته نشده است.</p>}
      </div>
      {editingEmployee && <div className="co-integrated-edit">
        <div className="co-integrated-section-head"><h3>ویرایش {employeeLabel(editingEmployee)}</h3><button className="co-icon" onClick={() => setEditingEmployee(null)}>×</button></div>
        <div className="co-form-grid">
          <label>نقش<CoSelect value={editingEmployee.role} onChange={value => setEditingEmployee(state => state ? { ...state, role: value as EmployeeRole } : state)} options={[{ label: "صندوق‌دار", value: "cashier" }, { label: "حسابدار", value: "accountant" }, { label: "کارمند", value: "employee" }]}/></label>
        </div>
        <label className="co-integrated-active"><input type="checkbox" checked={editingEmployee.is_active} onChange={e => setEditingEmployee(state => state ? { ...state, is_active: e.target.checked } : state)}/> حساب فعال باشد</label>
        <div className="co-actions"><button className="co-button co-light" onClick={() => setEditingEmployee(null)}>انصراف</button><button className="co-button co-primary" onClick={() => void saveEmployeeEdit()} disabled={busy}>ذخیره تغییرات</button></div>
      </div>}
      {inviteLink && <div className="co-created">
        <b>لینک دعوت‌نامه</b>
        <p dir="ltr">{inviteLink}</p>
        <div className="co-actions"><button className="co-button co-light" onClick={() => void copy(inviteLink)}>کپی لینک</button><button className="co-button co-light" onClick={() => setInviteLink("")}>بستن</button></div>
      </div>}
      {message && <p className="co-message">{message}</p>}
    </div></div>}
    {tab === "settings" && currentRole === "owner" && <div className={`co-modal-backdrop co-integrated-modal-backdrop${portalDark ? " co-dark" : ""}`} style={portalStyle} onMouseDown={backdropless(() => setTab("home"))}><div className="co-modal co-credentials-integrated-modal" onMouseDown={event => event.stopPropagation()}>
      <div className="co-modal-head"><div><span className="co-eyebrow">ACCOUNT SECURITY</span><h2>تغییر رمز عبور</h2><p>رمز عبور حساب کاربری خود را عوض کن.</p></div><button className="co-icon" onClick={() => setTab("home")} aria-label="بستن">×</button></div>
      <label>رمز عبور فعلی<input dir="ltr" type="password" value={editCurrent} onChange={e => setEditCurrent(e.target.value)} autoComplete="current-password"/></label>
      <label>رمز عبور جدید<input dir="ltr" type="password" value={editNew} onChange={e => setEditNew(e.target.value)} placeholder="حداقل ۸ کاراکتر" autoComplete="new-password"/></label>
      <label>تکرار رمز عبور جدید<input dir="ltr" type="password" value={editConfirm} onChange={e => setEditConfirm(e.target.value)} autoComplete="new-password"/></label>
      <button className="co-button co-primary co-full" onClick={() => void changePassword()} disabled={busy}>تغییر رمز عبور</button>
      {message && <p className="co-message">{message}</p>}
    </div></div>}
  </>;
}
