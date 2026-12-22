import { cafeApiFetch, cafeApiUrl, readApiError } from "./cafeApiClient";

export type RoasterySalesReport = {
  from: string;
  to: string;
  summary: {
    order_count: number;
    cancelled_count: number;
    item_quantity: number;
    revenue: string;
    shipping: string;
    total: string;
  };
  products: Array<{
    variant_id: number;
    product_name: string;
    package_size: string;
    order_count: number;
    quantity: number;
    revenue: string;
  }>;
};

export type RoasteryInventoryReport = {
  low_stock_threshold: number;
  summary: {
    variant_count: number;
    total_units: number;
    low_stock_count: number;
    stock_value: string;
  };
  variants: Array<{
    variant_id: number;
    product_id: number;
    product_name: string;
    product_code: string;
    publication_status: string;
    package_size: string;
    unit: string;
    stock_quantity: number;
    is_low_stock: boolean;
    is_active: boolean;
    price: string;
    stock_value: string;
  }>;
};

export type RoasteryOutstandingReport = {
  summary: {
    order_count: number;
    buyer_count: number;
    outstanding: string;
  };
  buyers: Array<{
    buyer_type: "cafe" | "customer";
    buyer_id: number | null;
    buyer_name: string;
    order_count: number;
    outstanding: string;
  }>;
  orders: Array<{
    order_number: string;
    buyer_type: "cafe" | "customer";
    buyer_name: string;
    order_status: string;
    payment_status: string;
    total_price: string;
    created_at: string;
  }>;
};

export type RoasteryReportKind = "sales" | "inventory" | "outstanding";

export type RoasteryEmployee = {
  id: number;
  username: string;
  role: "admin" | "employee";
  is_active: boolean;
  created_at: string;
};

const REPORT_PATHS: Record<RoasteryReportKind, string> = {
  sales: "/roastery/reports/sales/",
  inventory: "/roastery/reports/inventory/",
  outstanding: "/roastery/reports/outstanding/",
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

async function apiError(response: Response, fallback: string): Promise<string> {
  if (response.status === 401) {
    return "برای استفاده از پنل رستری باید وارد حساب کاربری شوی.";
  }
  if (response.status === 403) {
    const detail = await readApiError(response, "");
    return detail && hasPersian(detail) ? detail : "این حساب به این بخش از پنل رستری دسترسی ندارد.";
  }
  if (response.status === 404) {
    return "مورد درخواستی روی سرور پیدا نشد.";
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

async function apiRequest<T>(path: string, init: RequestInit = {}, fallback = "درخواست به سرور ناموفق بود."): Promise<T> {
  const response = await sendRequest(path, init);
  if (!response.ok) throw new Error(await apiError(response, fallback));
  if (response.status === 204) return undefined as T;
  return readJson<T>(response);
}

function jsonInit(method: "POST" | "PATCH", body?: unknown): RequestInit {
  const init: RequestInit = { method };
  if (body !== undefined) {
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(body);
  }
  return init;
}

function withQuery(path: string, params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `${path}?${query}` : path;
}

async function apiGetAll<T>(path: string, fallback: string): Promise<T[]> {
  const rows: T[] = [];
  const visited = new Set<string>();
  let current: string | null = path;
  while (current && !visited.has(current)) {
    visited.add(current);
    const response = await sendRequest(current);
    if (!response.ok) throw new Error(await apiError(response, fallback));
    const payload = await readJson<{ results?: T[]; next?: string | null } | T[]>(response);
    if (Array.isArray(payload)) {
      rows.push(...(payload as T[]));
      break;
    }
    if (Array.isArray(payload?.results)) rows.push(...(payload.results as T[]));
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

export function getRoasterySalesReport(from?: string, to?: string): Promise<RoasterySalesReport> {
  return apiRequest<RoasterySalesReport>(
    withQuery(REPORT_PATHS.sales, { from, to }),
    {},
    "دریافت گزارش فروش ناموفق بود."
  );
}

export function getRoasteryInventoryReport(options: { low_stock?: boolean; search?: string; threshold?: number } = {}): Promise<RoasteryInventoryReport> {
  return apiRequest<RoasteryInventoryReport>(
    withQuery(REPORT_PATHS.inventory, {
      low_stock: options.low_stock,
      search: options.search?.trim(),
      threshold: options.threshold,
    }),
    {},
    "دریافت گزارش موجودی ناموفق بود."
  );
}

export function getRoasteryOutstandingReport(): Promise<RoasteryOutstandingReport> {
  return apiRequest<RoasteryOutstandingReport>(
    REPORT_PATHS.outstanding,
    {},
    "دریافت گزارش مطالبات ناموفق بود."
  );
}

export async function downloadRoasteryReport(
  kind: RoasteryReportKind,
  params: Record<string, string | number | boolean | undefined | null>,
  format: "csv" | "xlsx"
): Promise<void> {
  const path = withQuery(REPORT_PATHS[kind], { ...params, export: format });
  const response = await sendRequest(path);
  if (!response.ok) throw new Error(await apiError(response, "دریافت خروجی گزارش ناموفق بود."));
  let blob: Blob;
  try {
    blob = await response.blob();
  } catch {
    throw new Error(INVALID_RESPONSE);
  }
  let filename = `roastery-${kind}-report.${format}`;
  const disposition = response.headers.get("Content-Disposition") || "";
  const match = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition);
  if (match?.[1]) {
    try {
      filename = decodeURIComponent(match[1].trim());
    } catch {
      filename = match[1].trim();
    }
  }
  if (!filename.toLowerCase().endsWith(`.${format}`)) filename += `.${format}`;
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function fetchRoasteryEmployees(): Promise<RoasteryEmployee[]> {
  return apiGetAll<RoasteryEmployee>("/roastery/employees/", "دریافت کارکنان رستری ناموفق بود.");
}

export function addRoasteryEmployee(payload: { username: string; role: "admin" | "employee" }): Promise<RoasteryEmployee> {
  return apiRequest<RoasteryEmployee>(
    "/roastery/employees/",
    jsonInit("POST", payload),
    "افزودن کارمند ناموفق بود."
  );
}

export function updateRoasteryEmployee(id: number, payload: { role?: "admin" | "employee"; is_active?: boolean }): Promise<RoasteryEmployee> {
  return apiRequest<RoasteryEmployee>(
    `/roastery/employees/${id}/`,
    jsonInit("PATCH", payload),
    "ویرایش کارمند ناموفق بود."
  );
}

export function removeRoasteryEmployee(id: number): Promise<void> {
  return apiRequest<void>(
    `/roastery/employees/${id}/`,
    { method: "DELETE" },
    "حذف کارمند ناموفق بود."
  );
}
