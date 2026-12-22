import type { CoffeeAuthSession } from "./coffeeMarketIdentity";

// سرویس سینک هویت واحد RINNA
// یک هویت مشترک بین سایت اصلی، بازار قهوه و پنل‌ها:
// - نشست کافی‌مارکت (rinna-coffee-auth-session-v1) منبع اصلی لاگین است.
// - پروفایل نمایشی نوار بالا (rinna-account-profile-v1) از روی نشست سینک می‌شود.
// - هر تغییر ورود/خروج با رویداد «rinna:account-updated» به همه اجزای صفحه اعلام می‌شود.

export const ACCOUNT_UPDATED_EVENT = "rinna:account-updated";
const PROFILE_KEY = "rinna-account-profile-v1";

export type AccountProfile = {
  username: string;
  fullName: string;
  email?: string;
  phone?: string;
  savedAt: string;
};

function readRaw(): AccountProfile | null {
  try {
    const raw = localStorage.getItem(PROFILE_KEY);
    return raw ? JSON.parse(raw) as AccountProfile : null;
  } catch { return null; }
}

export function readAccountProfile(): AccountProfile | null {
  return readRaw();
}

export function writeAccountProfile(profile: AccountProfile) {
  try { localStorage.setItem(PROFILE_KEY, JSON.stringify(profile)); } catch { /* حافظه مرورگر در دسترس نیست */ }
  window.dispatchEvent(new CustomEvent(ACCOUNT_UPDATED_EVENT));
}

// پروفایل نمایشی را از روی نشست واحد به‌روز می‌کند
export function syncProfileFromSession(session: CoffeeAuthSession) {
  const previous = readRaw();
  writeAccountProfile({
    username: session.username,
    fullName: session.fullName || session.username,
    email: session.email || (previous?.username === session.username ? previous?.email : undefined),
    phone: session.phone || (previous?.username === session.username ? previous?.phone : undefined),
    savedAt: new Date().toISOString()
  });
}

export function clearAccountProfile() {
  try { localStorage.removeItem(PROFILE_KEY); } catch { /* noop */ }
  window.dispatchEvent(new CustomEvent(ACCOUNT_UPDATED_EVENT));
}

// نشست فعال کافی‌مارکت را برمی‌گرداند؛ import دایره‌ای نداریم پس session را جست‌وجو می‌کنیم
export function getActiveCoffeeSession(): CoffeeAuthSession | null {
  try {
    const raw = localStorage.getItem("rinna-coffee-auth-session-v1");
    if (!raw) return null;
    const session = JSON.parse(raw) as CoffeeAuthSession;
    return session?.accountId && session?.username ? session : null;
  } catch { return null; }
}

// آیا کاربر در هر نقطه‌ای از سامانه وارد شده است؟ (سینک شده یا میراث نسخه قبل)
export function isSignedIn(): boolean {
  return Boolean(getActiveCoffeeSession() || readAccountProfile());
}

// خروج کامل و یکپارچه از حساب: نشست کافی‌مارکت + پروفایل نوار بالا
export function signOutEverywhere() {
  try { localStorage.removeItem("rinna-coffee-auth-session-v1"); } catch { /* noop */ }
  try { localStorage.removeItem(PROFILE_KEY); } catch { /* noop */ }
  window.dispatchEvent(new CustomEvent("rinna:coffee-auth-updated"));
  window.dispatchEvent(new CustomEvent(ACCOUNT_UPDATED_EVENT));
}
