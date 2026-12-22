// درخواست‌های «ثبت‌نام کسب‌وکار» (تکمیل هویت به‌عنوان مدیر کافه یا رستری)
// جریان: انتخاب نقش → تکمیل فرم → درخواست در پنل ادمین → تأیید ادمین → دکمه «ورود به پنل» برای کاربر
export type BusinessApplicationType = "cafe" | "roastery";
export type BusinessApplicationStatus = "pending" | "approved" | "rejected";
export type BusinessApplication = {
  id: string;
  type: BusinessApplicationType;
  businessName: string;
  city: string;
  address: string;
  cafeKind?: string;
  roastFocus?: string;
  managerName: string;
  phone: string;
  username: string;
  email?: string;
  status: BusinessApplicationStatus;
  createdAt: string;
  reviewedAt?: string;
  reviewNote?: string;
  // مسیر پنل اختصاصی کاربر که پس از تأیید ادمین ساخته می‌شود
  panelHref?: string;
  workspaceSlug?: string;
  workspaceUsername?: string;
};

const KEY = "rinna-business-applications-v1";
export const BUSINESS_APPLICATIONS_EVENT = "rinna:business-applications-updated";

export function readBusinessApplications(): BusinessApplication[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) || "[]");
    return Array.isArray(raw) ? raw as BusinessApplication[] : [];
  } catch { return []; }
}

function save(items: BusinessApplication[]) {
  localStorage.setItem(KEY, JSON.stringify(items));
  window.dispatchEvent(new CustomEvent(BUSINESS_APPLICATIONS_EVENT));
  window.dispatchEvent(new CustomEvent("rinna:coffee-auth-updated"));
}

export function submitBusinessApplication(input: Omit<BusinessApplication, "id" | "createdAt" | "status">): BusinessApplication {
  const application: BusinessApplication = {
    ...input,
    id: "BA-" + Date.now().toString(36).toUpperCase(),
    status: "pending",
    createdAt: new Date().toISOString()
  };
  save([application, ...readBusinessApplications()]);
  return application;
}

const normalizeUsername = (value: string) => (value || "").trim().toLowerCase();

// آخرین درخواست ثبت‌شده برای حساب کاربری فعلی
export function getApplicationsForUser(username: string): BusinessApplication[] {
  const user = normalizeUsername(username);
  if (!user) return [];
  return readBusinessApplications().filter(item => normalizeUsername(item.username) === user);
}

export function getLatestApplicationForUser(username: string): BusinessApplication | null {
  const items = getApplicationsForUser(username);
  return items.length ? items[0] : null;
}

// درخواست تأییدشده‌ای که پنل اختصاصی برایش ساخته شده است
export function getApprovedApplicationForUser(username: string): BusinessApplication | null {
  const user = normalizeUsername(username);
  if (!user) return null;
  return readBusinessApplications().find(item => normalizeUsername(item.username) === user && item.status === "approved") || null;
}

export function setBusinessApplicationStatus(id: string, status: BusinessApplicationStatus, extra?: Partial<BusinessApplication>): BusinessApplication[] {
  const next = readBusinessApplications().map(item => item.id === id
    ? { ...item, ...extra, status, reviewedAt: new Date().toISOString() }
    : item);
  save(next);
  return next;
}
