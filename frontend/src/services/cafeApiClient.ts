const AUTH_KEY = "rinna-backend-auth-v1";
const AUTH_EVENT = "rinna:backend-auth-updated";

export type BackendAuthSession = { access: string; refresh: string; savedAt?: string };

export type BackendUser = {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
};

type LoginResponse = { access?: string; refresh?: string; user?: BackendUser; detail?: string };

const rawBase = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
// Django mounts every app at its own root (/auth, /cafe, /commerce, ...).
// Both "http://host:8000" and the older ".../api/v1" form are accepted.
export const cafeApiBase = rawBase.endsWith("/api/v1") ? rawBase.slice(0, -7) : rawBase;
export const cafeApiUrl = (path: string) => `${cafeApiBase}${path.startsWith("/") ? path : `/${path}`}`;
export const cafeMediaUrl = (value?: string | null) => {
  if (!value) return undefined;
  if (/^(https?:)?\/\//.test(value) || value.startsWith("data:") || value.startsWith("blob:")) return value;
  return `${cafeApiBase}${value.startsWith("/") ? value : `/${value}`}`;
};

function announceAuth() {
  try {
    window.dispatchEvent(new CustomEvent(AUTH_EVENT));
  } catch {
    /* non-browser environments */
  }
}

export function saveBackendAuthSession(session: BackendAuthSession) {
  localStorage.setItem(AUTH_KEY, JSON.stringify({ access: session.access, refresh: session.refresh, savedAt: new Date().toISOString() }));
  announceAuth();
}

export function getBackendAuthSession(): BackendAuthSession | null {
  try {
    const value = JSON.parse(localStorage.getItem(AUTH_KEY) || "null") as BackendAuthSession | null;
    return value?.access && value?.refresh ? value : null;
  } catch {
    return null;
  }
}

export function clearBackendAuthSession() {
  localStorage.removeItem(AUTH_KEY);
  announceAuth();
}

/** Extract a readable message from a DRF error payload. */
export function apiErrorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") return typeof payload === "string" && payload.trim() ? payload : fallback;
  if (Array.isArray(payload)) return payload.length ? apiErrorMessage(payload[0], fallback) : fallback;
  const record = payload as Record<string, unknown>;
  for (const key of ["detail", "message", "error"]) {
    const value = record[key];
    if (typeof value === "string" && value.trim()) return value;
  }
  for (const value of Object.values(record)) {
    const message = apiErrorMessage(value, "");
    if (message) return message;
  }
  return fallback;
}

export async function readApiError(response: Response, fallback: string): Promise<string> {
  try {
    const text = await response.text();
    if (!text) return fallback;
    try {
      return apiErrorMessage(JSON.parse(text), fallback);
    } catch {
      return fallback;
    }
  } catch {
    return fallback;
  }
}

let refreshInFlight: Promise<BackendAuthSession | null> | null = null;

async function requestRefresh(session: BackendAuthSession): Promise<BackendAuthSession | null> {
  try {
    const response = await fetch(cafeApiUrl("/auth/refresh/"), {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ refresh: session.refresh })
    });
    if (!response.ok) {
      // A rotated or revoked refresh token cannot be reused: drop the stale session.
      if (response.status === 401 || response.status === 400) {
        const current = getBackendAuthSession();
        if (current?.refresh === session.refresh) clearBackendAuthSession();
      }
      return null;
    }
    const data = (await response.json()) as { access?: string; refresh?: string };
    if (!data.access) return null;
    const next = { access: data.access, refresh: data.refresh || session.refresh };
    saveBackendAuthSession(next);
    return next;
  } catch {
    return null;
  }
}

function refreshAccessToken(session: BackendAuthSession): Promise<BackendAuthSession | null> {
  // Several requests may hit 401 at once after the access token expires;
  // only one refresh call may rotate the token.
  if (!refreshInFlight) {
    refreshInFlight = requestRefresh(session).finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

export async function cafeApiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  let session = getBackendAuthSession();
  const send = (access?: string) => {
    const headers = new Headers(init.headers || {});
    if (!headers.has("Accept")) headers.set("Accept", "application/json");
    if (access) headers.set("Authorization", `Bearer ${access}`);
    return fetch(cafeApiUrl(path), { ...init, headers, credentials: "include" });
  };
  let response = await send(session?.access);
  if (response.status === 401 && session?.refresh) {
    const refreshed = await refreshAccessToken(session);
    if (refreshed) {
      session = refreshed;
      response = await send(session.access);
    }
  }
  return response;
}

/** Fetches a JSON endpoint and throws a readable Error for non-2xx responses. */
export async function cafeApiJson<T>(path: string, init: RequestInit = {}, fallbackError = "درخواست به سرور ناموفق بود."): Promise<T> {
  const response = await cafeApiFetch(path, init);
  if (!response.ok) throw new Error(await readApiError(response, fallbackError));
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

export async function cafeApiMutation<T>(path: string, method: "POST" | "PATCH" | "DELETE", body?: unknown, fallbackError = "ثبت اطلاعات در سرور ناموفق بود."): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  return cafeApiJson<T>(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) }, fallbackError);
}

export async function cafeApiGetAll<T>(path: string): Promise<T[]> {
  const rows: T[] = [];
  const visited = new Set<string>();
  let current = path;
  while (current && !visited.has(current)) {
    visited.add(current);
    const response = await cafeApiFetch(current);
    if (!response.ok) throw new Error(await readApiError(response, `دریافت فهرست از سرور ناموفق بود (${response.status}).`));
    const payload = await response.json();
    if (Array.isArray(payload)) {
      rows.push(...(payload as T[]));
      break;
    }
    if (Array.isArray(payload.results)) rows.push(...(payload.results as T[]));
    if (!payload.next) break;
    const currentUrl = cafeApiUrl(current);
    const baseUrl = currentUrl.startsWith("http") ? currentUrl : window.location.origin + currentUrl;
    const nextUrl = new URL(payload.next, baseUrl);
    let nextPath = nextUrl.pathname + nextUrl.search;
    if (nextPath.startsWith("/api/v1/")) nextPath = nextPath.slice("/api/v1".length);
    // Keep the path relative to the API host so the Vite proxy and CORS keep working.
    current = nextPath;
  }
  return rows;
}

export function backendUserName(user?: BackendUser | null): string {
  if (!user) return "";
  const full = `${user.first_name || ""} ${user.last_name || ""}`.trim();
  return full || user.username;
}

/** POST /auth/login/ with a username or phone number and store the JWT pair. */
export async function backendLogin(identifier: string, password: string): Promise<{ session: BackendAuthSession; user?: BackendUser }> {
  const response = await fetch(cafeApiUrl("/auth/login/"), {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ username: identifier.trim(), password })
  });
  const data = (await response.json().catch(() => ({}))) as LoginResponse;
  if (!response.ok || !data.access || !data.refresh) {
    throw new Error(apiErrorMessage(data, "نام کاربری یا رمز عبور اشتباه است."));
  }
  const session: BackendAuthSession = { access: data.access, refresh: data.refresh };
  saveBackendAuthSession(session);
  return { session, user: data.user };
}

export type RegistrationChallenge = {
  challenge_id: string;
  phone: string;
  masked_destination: string;
  expires_in: number;
  next_step: string;
  detail: string;
};

type RegisterVerifyResponse = LoginResponse & { detail?: string };

/** POST /auth/register/ - starts phone-verified sign-up and queues the SMS code. */
export async function backendRegister(input: { username: string; password: string; passwordConfirm: string; phone?: string; email?: string }): Promise<RegistrationChallenge> {
  const response = await fetch(cafeApiUrl("/auth/register/"), {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({
      username: input.username.trim(),
      password: input.password,
      password_confirm: input.passwordConfirm,
      phone: input.phone?.trim() || "",
      email: input.email?.trim() || ""
    })
  });
  const data = (await response.json().catch(() => ({}))) as Partial<RegistrationChallenge>;
  if (!response.ok || !data.challenge_id) {
    throw new Error(apiErrorMessage(data, "ثبت‌نام انجام نشد."));
  }
  return {
    challenge_id: data.challenge_id,
    phone: data.phone || "",
    masked_destination: data.masked_destination || "",
    expires_in: Number(data.expires_in) || 300,
    next_step: data.next_step || "otp",
    detail: data.detail || "کد تأیید به شماره موبایل شما ارسال شد."
  };
}

/** POST /auth/register/verify/ - checks the SMS code, creates the user and returns tokens. */
export async function backendVerifyRegistration(challengeId: string, code: string): Promise<{ session: BackendAuthSession; user?: BackendUser }> {
  const response = await fetch(cafeApiUrl("/auth/register/verify/"), {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ challenge_id: challengeId, code })
  });
  const data = (await response.json().catch(() => ({}))) as RegisterVerifyResponse;
  if (!response.ok || !data.access || !data.refresh) {
    throw new Error(apiErrorMessage(data, "تأیید کد ثبت‌نام انجام نشد."));
  }
  const session: BackendAuthSession = { access: data.access, refresh: data.refresh };
  saveBackendAuthSession(session);
  return { session, user: data.user };
}

/** POST /auth/register/resend/ - queues a fresh registration code for the challenge. */
export async function backendResendRegistration(challengeId: string): Promise<RegistrationChallenge> {
  const response = await fetch(cafeApiUrl("/auth/register/resend/"), {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ challenge_id: challengeId })
  });
  const data = (await response.json().catch(() => ({}))) as Partial<RegistrationChallenge>;
  if (!response.ok || !data.challenge_id) {
    throw new Error(apiErrorMessage(data, "ارسال دوباره کد تأیید انجام نشد."));
  }
  return {
    challenge_id: data.challenge_id,
    phone: data.phone || "",
    masked_destination: data.masked_destination || "",
    expires_in: Number(data.expires_in) || 300,
    next_step: data.next_step || "otp",
    detail: data.detail || "کد تأیید جدید به شماره موبایل شما ارسال شد."
  };
}

/** POST /auth/logout/ - blacklists the refresh token and clears local tokens. */
export async function backendLogout(): Promise<void> {
  const session = getBackendAuthSession();
  if (session?.refresh) {
    try {
      await fetch(cafeApiUrl("/auth/logout/"), {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ refresh: session.refresh })
      });
    } catch {
      /* the local session is cleared even when the server is unreachable */
    }
  }
  clearBackendAuthSession();
}

export async function getBackendMe(): Promise<BackendUser> {
  return cafeApiJson<BackendUser>("/auth/me/", {}, "دریافت اطلاعات حساب کاربری ناموفق بود.");
}

export type BackendCafeWorkspace = { slug: string; name: string; role: string };

/** Lists the active cafes the signed-in user belongs to (managers first). */
export async function fetchMyCafeWorkspaces(): Promise<BackendCafeWorkspace[]> {
  return cafeApiGetAll<BackendCafeWorkspace>("/cafe/workspaces/");
}

export type BackendMembership = { cafeSlug: string; cafeName: string; role: "manager" | "accountant" | "cashier" | "employee"; username: string; userId: number; phone: string };

type EmployeeRow = { id: number; username: string; phone?: string; role: string; is_active?: boolean };

/**
 * Resolves the signed-in user's role in a cafe. The cafe profile endpoint only
 * returns the cafe itself, so the role comes from the employees list, which
 * every active member of the cafe can read.
 */
export async function getCafeMembership(cafeSlug: string): Promise<BackendMembership | null> {
  const me = await getBackendMe();
  let employees: EmployeeRow[] = [];
  try {
    employees = await cafeApiGetAll<EmployeeRow>(`/cafe/${encodeURIComponent(cafeSlug)}/employees/`);
  } catch {
    return null;
  }
  const mine = employees.find(row => row.username?.toLowerCase() === me.username.toLowerCase());
  if (!mine) return null;
  const role = mine.role === "manager" ? "manager" : mine.role === "accountant" ? "accountant" : mine.role === "cashier" ? "cashier" : "employee";
  let cafeName = cafeSlug;
  try {
    const cafe = await cafeApiJson<{ name?: string }>(`/cafe/${encodeURIComponent(cafeSlug)}/me/`);
    cafeName = cafe.name || cafeSlug;
  } catch {
    /* the membership itself is enough to enter */
  }
  return { cafeSlug, cafeName, role, username: mine.username || me.username, userId: me.id, phone: mine.phone || me.phone || "" };
}

export { AUTH_EVENT as BACKEND_AUTH_EVENT };
