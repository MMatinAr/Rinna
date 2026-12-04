export type CafeRequestStatus = "pending" | "approved" | "rejected";
export type CafeRequest = {
  id: string; cafeName: string; ownerName: string; phone: string; city: string;
  createdAt: string; status: CafeRequestStatus; reviewedAt?: string; reviewNote?: string;
};
export type CafeStaffAccount = {
  id: string; name: string; role: "accountant" | "cashier"; username: string;
  password: string; active: boolean; createdAt: string;
};
export type CafeAccount = {
  id: string; requestId: string; cafeName: string; ownerName: string; phone: string; city: string;
  slug: string; username: string; password: string; active: boolean; verified: boolean; verificationStatus: "not-submitted" | "pending" | "verified";
  createdAt: string; staff: CafeStaffAccount[];
  identitySubmission?: { fullName: string; phone: string; nationalIdLast4: string; submittedAt: string };
};
const REQUESTS_KEY = "rinna-cafe-cooperation-requests-v1";
const ACCOUNTS_KEY = "rinna-cafe-accounts-v1";
const EVENT_NAME = "rinna-cafe-onboarding-updated";
function read<T>(key: string): T[] { try { const value = JSON.parse(localStorage.getItem(key) || "[]"); return Array.isArray(value) ? value as T[] : []; } catch { return []; } }
function write<T>(key: string, value: T[]) { localStorage.setItem(key, JSON.stringify(value)); window.dispatchEvent(new CustomEvent(EVENT_NAME)); }
export const readCafeRequests = () => read<CafeRequest>(REQUESTS_KEY);
export const saveCafeRequests = (items: CafeRequest[]) => write(REQUESTS_KEY, items);
export const submitCafeRequest = (input: Omit<CafeRequest, "id" | "createdAt" | "status">) => {
  const request: CafeRequest = { ...input, id: "CR-" + Date.now().toString(36).toUpperCase(), createdAt: new Date().toISOString(), status: "pending" };
  saveCafeRequests([request, ...readCafeRequests()]);
  return request;
};
export const readCafeAccounts = () => read<CafeAccount>(ACCOUNTS_KEY).map(account => ({ ...account, staff: Array.isArray(account.staff) ? account.staff : [] }));
export const saveCafeAccounts = (items: CafeAccount[]) => write(ACCOUNTS_KEY, items.map(account => ({ ...account, staff: Array.isArray(account.staff) ? account.staff : [] })));
export const ONBOARDING_EVENT = EVENT_NAME;
