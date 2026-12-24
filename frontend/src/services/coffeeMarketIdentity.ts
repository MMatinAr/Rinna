import {
  backendLogin,
  backendLogout,
  backendRegister,
  backendUserName,
  clearBackendAuthSession,
  fetchMyCafeWorkspaces,
  getBackendAuthSession,
  type BackendCafeWorkspace,
  type BackendUser
} from "./cafeApiClient";
import { syncProfileFromSession, clearAccountProfile } from "./accountSync";

export type CoffeeAccountRole = "buyer" | "cafe-owner";
export type CoffeeAuthSession = {
  role: CoffeeAccountRole;
  accountId: string;
  username: string;
  fullName: string;
  phone?: string;
  email?: string;
  cafeSlug?: string;
  cafeName?: string;
  signedInAt: string;
};

const SESSION_KEY = "rinna-coffee-auth-session-v1";
const normalizeDigits = (value: string) => value
  .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
  .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));

function read<T>(key: string, fallback: T): T {
  try { const raw = localStorage.getItem(key); return raw ? JSON.parse(raw) as T : fallback; }
  catch { return fallback; }
}
function write<T>(key: string, value: T) { localStorage.setItem(key, JSON.stringify(value)); }

export function saveCoffeeAuthSession(session: CoffeeAuthSession) {
  write(SESSION_KEY, session);
  // سینک هویت واحد: پروفایل نوار بالای سایت اصلی هم از همین نشست پر می‌شود
  syncProfileFromSession(session);
  window.dispatchEvent(new CustomEvent("rinna:coffee-auth-updated"));
}

export function clearCoffeeAuthSession() {
  localStorage.removeItem(SESSION_KEY);
  // خروج یکپارچه: پروفایل نمایشی سایت اصلی هم پاک می‌شود
  clearAccountProfile();
  // backendLogout reads the refresh token synchronously, then blacklists it in the background.
  const logout = backendLogout();
  clearBackendAuthSession();
  void logout;
  window.dispatchEvent(new CustomEvent("rinna:coffee-auth-updated"));
}

export function getCoffeeAuthSession(): CoffeeAuthSession | null {
  const session = read<CoffeeAuthSession | null>(SESSION_KEY, null);
  if (!session || !getBackendAuthSession()) return null;
  return session.role === "buyer" || session.role === "cafe-owner" ? session : null;
}

function sessionFromUser(role: CoffeeAccountRole, user: BackendUser | undefined, input: { username: string; fullName: string; phone?: string }): CoffeeAuthSession {
  return {
    role,
    accountId: user ? String(user.id) : input.username,
    username: user?.username || input.username,
    fullName: input.fullName.trim() || backendUserName(user) || input.username,
    phone: user?.phone || input.phone,
    signedInAt: new Date().toISOString()
  };
}

export type CoffeeRegistrationStart = {
  challengeId: string;
  maskedDestination: string;
  expiresIn: number;
  username: string;
  fullName: string;
  phone: string;
  email?: string;
};

/** Starts phone-verified buyer registration; the account exists only after /auth/register/verify/. */
export async function startCoffeeBuyerRegistration(input: { username: string; password: string; fullName: string; phone: string; email?: string }): Promise<CoffeeRegistrationStart> {
  const username = input.username.trim().toLowerCase();
  if (!/^[a-z0-9._-]{3,24}$/.test(username)) throw new Error("نام کاربری باید ۳ تا ۲۴ نویسه انگلیسی، عدد یا نقطه و خط تیره باشد.");
  if (input.password.length < 8) throw new Error("رمز عبور باید حداقل ۸ نویسه باشد.");
  if (input.fullName.trim().length < 3) throw new Error("نام و نام خانوادگی را کامل وارد کن.");
  const normalizedPhone = normalizeDigits(input.phone).replace(/[\s-]/g, "");
  if (!/^09\d{9}$/.test(normalizedPhone)) throw new Error("شماره موبایل معتبر وارد کن.");
  const challenge = await backendRegister({
    username,
    password: input.password,
    passwordConfirm: input.password,
    phone: normalizedPhone,
    email: input.email?.trim() || ""
  });
  return {
    challengeId: challenge.challenge_id,
    maskedDestination: challenge.masked_destination,
    expiresIn: challenge.expires_in,
    username,
    fullName: input.fullName.trim(),
    phone: normalizedPhone,
    email: input.email?.trim() || undefined
  };
}

/** Builds the local coffee session from the backend user returned by login or OTP verification. */
export function buildCoffeeAuthSession(role: CoffeeAccountRole, user: BackendUser | undefined, input: { username: string; fullName: string; phone?: string }): CoffeeAuthSession {
  return sessionFromUser(role, user, input);
}

function pickCafeWorkspace(workspaces: BackendCafeWorkspace[]): BackendCafeWorkspace | null {
  return workspaces.find(item => item.role === "manager") || workspaces[0] || null;
}

export async function loginCoffeeAccount(input: { role: CoffeeAccountRole; username: string; password: string }): Promise<CoffeeAuthSession> {
  const username = input.username.trim().toLowerCase();
  if (!username || !input.password) throw new Error("نام کاربری و رمز عبور را وارد کن.");
  const result = await backendLogin(username, input.password);
  const session = sessionFromUser(input.role, result.user, { username, fullName: "" });
  if (input.role === "cafe-owner") {
    const cafe = pickCafeWorkspace(await fetchMyCafeWorkspaces().catch(() => []));
    if (!cafe) {
      clearBackendAuthSession();
      throw new Error("این حساب عضو فعال هیچ کافه‌ای نیست.");
    }
    return { ...session, role: "cafe-owner", cafeSlug: cafe.slug, cafeName: cafe.name };
  }
  return session;
}

/** Main-site login: a cafe manager is linked to their cafe so coffee purchases reach the cafe panel. */
export async function promoteManagerCoffeeSession(session: CoffeeAuthSession): Promise<CoffeeAuthSession> {
  try {
    const cafe = pickCafeWorkspace(await fetchMyCafeWorkspaces());
    if (cafe && cafe.role === "manager") {
      return { ...session, role: "cafe-owner", cafeSlug: cafe.slug, cafeName: cafe.name };
    }
  } catch {
    /* keep the buyer session when the lookup fails */
  }
  return session;
}

export function needsCafeWorkspaceRepair(): boolean {
  const session = getCoffeeAuthSession();
  return Boolean(session && session.role === "cafe-owner" && !session.cafeSlug);
}

/** Older cafe-owner sessions had no cafe slug; fill it from the server before cart/order calls. */
export async function repairCoffeeCafeSession(): Promise<CoffeeAuthSession | null> {
  const session = getCoffeeAuthSession();
  if (!session) return null;
  if (session.role === "cafe-owner" && !session.cafeSlug) {
    let cafe: BackendCafeWorkspace | null = null;
    try {
      cafe = pickCafeWorkspace(await fetchMyCafeWorkspaces());
    } catch {
      // خطای شبکه/سرور: نشست فعلی دست‌نخورده می‌ماند تا بعداً دوباره تلاش شود.
      return session;
    }
    if (cafe) {
      const next = { ...session, cafeSlug: cafe.slug, cafeName: cafe.name };
      saveCoffeeAuthSession(next);
      return next;
    }
    // سرور هیچ کافه‌ای برنگرداند: این حساب عضو کافه نیست؛ به خریدار عادی برمی‌گردد تا نشست بدون نشانی نماند.
    const next: CoffeeAuthSession = { ...session, role: "buyer" };
    delete next.cafeSlug;
    delete next.cafeName;
    saveCoffeeAuthSession(next);
    return next;
  }
  return session;
}
