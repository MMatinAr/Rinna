import { cafeApiFetch, readApiError, type BackendUser } from "./cafeApiClient";

export type CustomerProfile = {
  id: number;
  description: string;
  province: string;
  city: string;
  postal_code: string;
  default_address: string;
  birth_date: string | null;
  latitude: string | null;
  longitude: string | null;
  created_at: string;
  updated_at: string;
};

export type AccountProfileInput = {
  first_name?: string;
  last_name?: string;
  email?: string;
  phone?: string;
};

export type CustomerProfileInput = {
  description?: string;
  province?: string;
  city?: string;
  postal_code?: string;
  default_address?: string;
  birth_date?: string | null;
  latitude?: string | null;
  longitude?: string | null;
};

const NETWORK_ERROR = "ارتباط با سرور برقرار نشد؛ اتصال شبکه یا سرور را بررسی کن.";
const INVALID_RESPONSE = "پاسخ سرور قابل خواندن نبود؛ دوباره تلاش کن.";
const hasPersian = (value: string) => /[\u0600-\u06FF]/.test(value);

async function sendRequest(path: string, init?: RequestInit): Promise<Response> {
  try {
    return await cafeApiFetch(path, init);
  } catch {
    throw new Error(NETWORK_ERROR);
  }
}

async function profileError(response: Response, fallback: string): Promise<string> {
  if (response.status === 401) {
    return "برای مشاهده و ویرایش پروفایل باید وارد حساب کاربری شوی.";
  }
  if (response.status === 403) {
    return "این حساب به پروفایل مشتری دسترسی ندارد.";
  }
  const detail = await readApiError(response, fallback);
  return detail && hasPersian(detail) ? detail : fallback;
}

async function readJson<T>(response: Response): Promise<T> {
  const text = await response.text();
  if (!text) throw new Error(INVALID_RESPONSE);
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new Error(INVALID_RESPONSE);
  }
}

async function profileRequest<T>(path: string, init: RequestInit = {}, fallback = "درخواست پروفایل ناموفق بود."): Promise<T> {
  const response = await sendRequest(path, init);
  if (!response.ok) throw new Error(await profileError(response, fallback));
  return readJson<T>(response);
}

/** GET /auth/me/ — the signed-in account's basic details. */
export function fetchAccountProfile(): Promise<BackendUser> {
  return profileRequest<BackendUser>("/auth/me/", {}, "دریافت اطلاعات حساب کاربری ناموفق بود.");
}

/** PATCH /auth/me/ — update name, email and phone of the signed-in account. */
export function updateAccountProfile(input: AccountProfileInput): Promise<BackendUser> {
  return profileRequest<BackendUser>(
    "/auth/me/",
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    },
    "ذخیره اطلاعات حساب کاربری ناموفق بود."
  );
}

/** GET /customer/profile/ — the buyer's delivery profile (created on first read). */
export function fetchCustomerProfile(): Promise<CustomerProfile> {
  return profileRequest<CustomerProfile>(
    "/customer/profile/",
    {},
    "دریافت پروفایل مشتری ناموفق بود."
  );
}

/** PATCH /customer/profile/ — update address, birth date and coordinates. */
export function updateCustomerProfile(input: CustomerProfileInput): Promise<CustomerProfile> {
  return profileRequest<CustomerProfile>(
    "/customer/profile/",
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    },
    "ذخیره پروفایل مشتری ناموفق بود."
  );
}
