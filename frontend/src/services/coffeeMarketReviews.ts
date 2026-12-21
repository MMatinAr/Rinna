import { cafeApiFetch, cafeApiUrl, readApiError } from "./cafeApiClient";

export type CoffeeReviewStatus = "pending" | "approved" | "rejected";

export type CoffeeProductReview = {
  id: number;
  author: string;
  rating: number;
  comment: string;
  status: CoffeeReviewStatus;
  reply: string;
  replied_at: string | null;
  created_at: string;
  updated_at: string;
};

export type CoffeeReviewInput = {
  rating: number;
  comment: string;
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

async function reviewError(response: Response, fallback: string): Promise<string> {
  if (response.status === 401) {
    return "برای ثبت نظر ابتدا با حساب خریدار وارد شو.";
  }
  if (response.status === 403) {
    const detail = await readApiError(response, "");
    return detail && hasPersian(detail) ? detail : "این حساب اجازه ثبت نظر ندارد.";
  }
  if (response.status === 404) {
    return "این محصول پیدا نشد یا دیگر در کاتالوگ نیست.";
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

function reviewsPath(productId: string | number): string {
  const value = String(productId).trim();
  if (!/^\d+$/.test(value)) {
    throw new Error("این محصول از کاتالوگ نمونه است و نظر آن روی سرور ثبت نمی‌شود.");
  }
  return `/market/roastery-products/${value}/reviews/`;
}

async function apiRequest<T>(path: string, init: RequestInit = {}, fallback = "درخواست نظر ناموفق بود."): Promise<T> {
  const response = await sendRequest(path, init);
  if (!response.ok) throw new Error(await reviewError(response, fallback));
  return readJson<T>(response);
}

function jsonInit(method: "POST" | "PATCH", body: CoffeeReviewInput): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

/** GET /market/roastery-products/:id/reviews/ - approved reviews plus the caller's own. */
export async function fetchCoffeeReviews(productId: string | number): Promise<CoffeeProductReview[]> {
  const rows: CoffeeProductReview[] = [];
  const visited = new Set<string>();
  let current: string | null = reviewsPath(productId);
  while (current && !visited.has(current)) {
    visited.add(current);
    const response = await sendRequest(current);
    if (!response.ok) throw new Error(await reviewError(response, "دریافت نظرات این محصول ناموفق بود."));
    const payload = await readJson<{ results?: CoffeeProductReview[]; next?: string | null } | CoffeeProductReview[]>(response);
    if (Array.isArray(payload)) {
      rows.push(...payload);
      break;
    }
    if (Array.isArray(payload?.results)) rows.push(...payload.results);
    if (!payload?.next) break;
    const currentUrl = cafeApiUrl(current);
    const baseUrl = currentUrl.startsWith("http") ? currentUrl : window.location.origin + currentUrl;
    const nextUrl = new URL(payload.next, baseUrl);
    let nextPath = nextUrl.pathname + nextUrl.search;
    if (nextPath.startsWith("/api/v1/")) nextPath = nextPath.slice("/api/v1".length);
    current = nextPath;
  }
  return rows;
}

/** POST /market/roastery-products/:id/reviews/ - only a buyer with a delivered order. */
export function createCoffeeReview(productId: string | number, input: CoffeeReviewInput): Promise<CoffeeProductReview> {
  return apiRequest<CoffeeProductReview>(
    reviewsPath(productId),
    jsonInit("POST", input),
    "ثبت نظر ناموفق بود."
  );
}

/** PATCH /market/roastery-products/:id/reviews/:reviewId/ - an edited review returns to moderation. */
export function updateCoffeeReview(productId: string | number, reviewId: number, input: CoffeeReviewInput): Promise<CoffeeProductReview> {
  return apiRequest<CoffeeProductReview>(
    `${reviewsPath(productId)}${reviewId}/`,
    jsonInit("PATCH", input),
    "ویرایش نظر ناموفق بود."
  );
}
