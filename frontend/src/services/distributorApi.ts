import { cafeApiFetch, cafeApiUrl, readApiError } from "./cafeApiClient";

export type DistributorProfile = {
  id: number;
  name: string;
  slug: string;
  city: string;
  province: string;
  address: string;
  phone: string;
  status: string;
};

export type CatalogItem = {
  id: number;
  name: string;
  sku: string;
  barcode: string;
  kind: string;
  category: string;
  base_unit: string;
  description: string;
  is_active: boolean;
  created_at?: string;
};

export type DistributorProduct = {
  id: number;
  catalog_item: number;
  catalog_item_detail: CatalogItem | null;
  sku: string;
  package_label: string;
  base_quantity: string;
  price: string;
  stock_quantity: string;
  reserved_quantity: string;
  available_quantity: string;
  low_stock_threshold: string;
  minimum_order_quantity: string;
  is_active: boolean;
  updated_at: string;
};

export type DistributorOrderStatus = "pending" | "accepted" | "processing" | "shipped" | "delivered" | "cancelled";
export type DistributorPaymentStatus = "unpaid" | "partial" | "paid";

export type DistributorOrderItem = {
  id: number;
  product: number;
  product_name: string;
  sku: string;
  package_label: string;
  unit_price: string;
  quantity: string;
  line_total: string;
  received_quantity: string | null;
  rejected_quantity: string;
  shortfall_quantity: string | null;
  discrepancy_note: string;
};

export type DistributorOrderEvent = {
  id: number;
  from_status: string;
  to_status: string;
  actor_name: string | null;
  note: string;
  created_at: string;
};

export type DistributorOrder = {
  id: number;
  order_number: string;
  cafe: number;
  cafe_name: string;
  distributor: number;
  distributor_name: string;
  status: DistributorOrderStatus;
  payment_status: DistributorPaymentStatus;
  subtotal: string;
  shipping_fee: string;
  total: string;
  purchase_receipt: string | null;
  received_at: string | null;
  has_discrepancy: boolean;
  requested_delivery_date: string | null;
  delivery_address: string;
  notes: string;
  items: DistributorOrderItem[];
  events: DistributorOrderEvent[];
  accepted_at: string | null;
  shipped_at: string | null;
  delivered_at: string | null;
  cancelled_at: string | null;
  created_at: string;
};

export type StockMovement = {
  id: number;
  type: "opening" | "adjustment" | "reservation" | "release" | "shipment" | "return";
  stock_delta: string;
  reserved_delta: string;
  stock_after: string;
  reserved_after: string;
  reference: string;
  note: string;
  created_by: string | null;
  created_at: string;
};

export type PriceHistoryRow = {
  id: number;
  previous_price: string;
  new_price: string;
  effective_at: string;
  changed_by_name: string | null;
  note: string;
};

export type SalesReport = {
  from: string;
  to: string;
  summary: {
    order_count: number;
    cancelled_count: number;
    item_quantity: string;
    subtotal: string;
    shipping: string;
    total: string;
  };
  products: Array<{
    product_id: number;
    product_name: string;
    sku: string;
    package_label: string;
    order_count: number;
    quantity: string;
    revenue: string;
  }>;
  cafes: Array<{
    cafe_id: number;
    cafe_name: string;
    order_count: number;
    subtotal: string;
    total: string;
  }>;
};

export type InventoryReport = {
  summary: {
    product_count: number;
    low_stock_count: number;
    out_of_stock_count: number;
    total_available: string;
    stock_value: string;
  };
  products: Array<{
    product_id: number;
    product_name: string;
    sku: string;
    package_label: string;
    category: string;
    unit: string;
    price: string;
    stock_quantity: string;
    reserved_quantity: string;
    available_quantity: string;
    low_stock_threshold: string;
    is_low_stock: boolean;
    is_out_of_stock: boolean;
    is_active: boolean;
    stock_value: string;
  }>;
};

export type OutstandingReport = {
  as_of: string;
  term_days: number;
  summary: {
    order_count: number;
    cafe_count: number;
    net_total: string;
    paid_amount: string;
    outstanding: string;
    overdue_count: number;
    overdue_amount: string;
  };
  cafes: Array<{
    cafe_id: number;
    cafe_name: string;
    order_count: number;
    net_total: string;
    paid_amount: string;
    balance: string;
    overdue_amount: string;
  }>;
  orders: Array<{
    order_id: number;
    order_number: string;
    cafe_id: number;
    cafe_name: string;
    status: string;
    payment_status: string;
    invoice_number: string;
    total: string;
    return_credit: string;
    net_total: string;
    paid_amount: string;
    balance: string;
    delivered_at: string | null;
    due_date: string | null;
    days_overdue: number;
    is_overdue: boolean;
  }>;
};

export type DistributorPaymentMethod = "cash" | "card" | "transfer" | "cheque" | "other";

export type DistributorPayment = {
  id: number;
  order: number;
  order_number: string;
  distributor: number;
  distributor_name: string;
  cafe: number;
  cafe_name: string;
  amount: string;
  method: DistributorPaymentMethod;
  method_display: string;
  reference: string;
  note: string;
  paid_at: string;
  recorded_by: number | null;
  recorded_by_name: string;
  created_at: string;
};

export type DistributorInvoice = {
  id: number;
  invoice_number: string;
  order: number;
  order_number: string;
  order_status: DistributorOrderStatus;
  payment_status: DistributorPaymentStatus;
  distributor: number;
  distributor_name: string;
  cafe: number;
  cafe_name: string;
  issued_by: number | null;
  issued_by_name: string | null;
  issued_at: string;
  note: string;
  created_at: string;
  subtotal: string;
  shipping_fee: string;
  total: string;
  return_credit: string;
  net_total: string;
  paid_amount: string;
  balance: string;
  credit_amount: string;
  items: DistributorOrderItem[];
  payments: DistributorPayment[];
};

export type DistributorReturnStatus = "pending" | "approved" | "rejected";

export type DistributorReturnItem = {
  id: number;
  order_item: number;
  product_name: string;
  package_label: string;
  quantity: string;
  unit_price: string;
  line_total: string;
};

export type DistributorReturn = {
  id: number;
  order: number;
  order_number: string;
  cafe: number;
  cafe_name: string;
  distributor: number;
  distributor_name: string;
  status: DistributorReturnStatus;
  status_display: string;
  reason: string;
  requested_by_name: string | null;
  requested_at: string;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  review_note: string;
  items: DistributorReturnItem[];
  created_at: string;
  updated_at: string;
};

export type DistributorPaymentPayload = {
  amount: number;
  method: DistributorPaymentMethod;
  reference?: string;
  note?: string;
};

export type ProductPayload = {
  catalog_item: number;
  sku: string;
  package_label: string;
  base_quantity: number;
  price: number;
  minimum_order_quantity: number;
  low_stock_threshold: number;
  stock_quantity?: number;
  is_active?: boolean;
};

export type ProfilePayload = {
  name: string;
  city: string;
  province: string;
  address: string;
  phone: string;
};

export type ReportKind = "sales" | "inventory" | "outstanding";

const REPORT_PATHS: Record<ReportKind, string> = {
  sales: "/commerce/distributor/reports/sales/",
  inventory: "/commerce/distributor/reports/inventory/",
  outstanding: "/commerce/distributor/reports/outstanding/",
};

const hasPersian = (value: string) => /[\u0600-\u06FF]/.test(value);

async function distributorError(response: Response, fallback: string): Promise<string> {
  if (response.status === 401) {
    return "برای استفاده از پنل شرکت پخش باید وارد حساب کاربری شوی.";
  }
  if (response.status === 403) {
    const detail = await readApiError(response, "");
    return detail && hasPersian(detail) ? detail : "این حساب به پنل شرکت پخش دسترسی ندارد.";
  }
  if (response.status === 404) {
    return "مورد درخواستی روی سرور پیدا نشد.";
  }
  const detail = await readApiError(response, fallback);
  return detail && hasPersian(detail) ? detail : fallback;
}

const NETWORK_ERROR = "ارتباط با سرور برقرار نشد؛ اتصال شبکه یا سرور را بررسی کن.";
const INVALID_RESPONSE = "پاسخ سرور قابل خواندن نبود؛ دوباره تلاش کن.";

async function sendRequest(path: string, init?: RequestInit): Promise<Response> {
  try {
    return await cafeApiFetch(path, init);
  } catch {
    throw new Error(NETWORK_ERROR);
  }
}

async function readJson<T>(response: Response): Promise<T> {
  const text = await response.text();
  if (!text) return undefined as T;
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new Error(INVALID_RESPONSE);
  }
}

async function apiRequest<T>(path: string, init: RequestInit = {}, fallback = "درخواست به سرور ناموفق بود."): Promise<T> {
  const response = await sendRequest(path, init);
  if (!response.ok) throw new Error(await distributorError(response, fallback));
  if (response.status === 204) return undefined as T;
  return readJson<T>(response);
}

function jsonInit(method: "POST" | "PATCH" | "PUT", body?: unknown): RequestInit {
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
    if (!response.ok) throw new Error(await distributorError(response, fallback));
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

export function getDistributorProfile(): Promise<DistributorProfile> {
  return apiRequest<DistributorProfile>("/commerce/distributor/me/", {}, "دریافت پروفایل شرکت پخش ناموفق بود.");
}

export function updateDistributorProfile(payload: ProfilePayload): Promise<DistributorProfile> {
  return apiRequest<DistributorProfile>("/commerce/distributor/me/", jsonInit("PATCH", payload), "ذخیره پروفایل شرکت پخش ناموفق بود.");
}

export function getDistributorProducts(): Promise<DistributorProduct[]> {
  return apiGetAll<DistributorProduct>("/commerce/distributor/products/", "دریافت محصولات شرکت پخش ناموفق بود.");
}

export function createDistributorProduct(payload: ProductPayload): Promise<DistributorProduct> {
  return apiRequest<DistributorProduct>("/commerce/distributor/products/", jsonInit("POST", payload), "ثبت محصول ناموفق بود.");
}

export function updateDistributorProduct(id: number, payload: Omit<ProductPayload, "stock_quantity">): Promise<DistributorProduct> {
  return apiRequest<DistributorProduct>(`/commerce/distributor/products/${id}/`, jsonInit("PATCH", payload), "ویرایش محصول ناموفق بود.");
}

export function deactivateDistributorProduct(id: number): Promise<void> {
  return apiRequest<void>(`/commerce/distributor/products/${id}/`, { method: "DELETE" }, "غیرفعال‌سازی محصول ناموفق بود.");
}

export function adjustDistributorStock(id: number, delta: number, note: string): Promise<DistributorProduct> {
  return apiRequest<DistributorProduct>(
    `/commerce/distributor/products/${id}/adjust-stock/`,
    jsonInit("POST", { delta, note }),
    "اصلاح موجودی ناموفق بود."
  );
}

export function getDistributorPriceHistory(id: number): Promise<PriceHistoryRow[]> {
  return apiRequest<PriceHistoryRow[]>(
    `/commerce/distributor/products/${id}/price-history/`,
    {},
    "دریافت تاریخچه قیمت ناموفق بود."
  );
}

export function getDistributorStockMovements(id: number): Promise<StockMovement[]> {
  return apiRequest<StockMovement[]>(
    `/commerce/distributor/products/${id}/stock-movements/`,
    {},
    "دریافت گردش موجودی ناموفق بود."
  );
}

export function getDistributorCatalog(): Promise<CatalogItem[]> {
  return apiGetAll<CatalogItem>("/commerce/catalog/", "دریافت کاتالوگ رسمی ناموفق بود.");
}

export function getDistributorOrders(): Promise<DistributorOrder[]> {
  return apiGetAll<DistributorOrder>("/commerce/distributor/orders/", "دریافت سفارش‌های شرکت پخش ناموفق بود.");
}

export function updateDistributorOrderStatus(id: number, status: DistributorOrderStatus): Promise<DistributorOrder> {
  return apiRequest<DistributorOrder>(
    `/commerce/distributor/orders/${id}/status/`,
    jsonInit("POST", { status }),
    "تغییر وضعیت سفارش ناموفق بود."
  );
}

export function getDistributorSalesReport(from?: string, to?: string): Promise<SalesReport> {
  return apiRequest<SalesReport>(
    withQuery(REPORT_PATHS.sales, { from, to }),
    {},
    "دریافت گزارش فروش ناموفق بود."
  );
}

export function getDistributorInventoryReport(options: { low_stock?: boolean; search?: string } = {}): Promise<InventoryReport> {
  return apiRequest<InventoryReport>(
    withQuery(REPORT_PATHS.inventory, { low_stock: options.low_stock, search: options.search?.trim() }),
    {},
    "دریافت گزارش موجودی ناموفق بود."
  );
}

export function getDistributorOutstandingReport(termDays?: number): Promise<OutstandingReport> {
  return apiRequest<OutstandingReport>(
    withQuery(REPORT_PATHS.outstanding, { term_days: termDays }),
    {},
    "دریافت گزارش مطالبات ناموفق بود."
  );
}

export function getDistributorInvoices(filters: {
  cafe?: number;
  payment_status?: string;
  search?: string;
} = {}): Promise<DistributorInvoice[]> {
  return apiGetAll<DistributorInvoice>(
    withQuery("/commerce/distributor/invoices/", {
      cafe: filters.cafe,
      payment_status: filters.payment_status,
      search: filters.search?.trim(),
    }),
    "دریافت فهرست صورت‌حساب‌ها ناموفق بود."
  );
}

export async function getDistributorOrderInvoice(orderId: number): Promise<DistributorInvoice | null> {
  const response = await sendRequest(`/commerce/distributor/orders/${orderId}/invoice/`);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(await distributorError(response, "دریافت صورت‌حساب سفارش ناموفق بود."));
  return readJson<DistributorInvoice>(response);
}

export function issueDistributorInvoice(orderId: number, note = ""): Promise<DistributorInvoice> {
  return apiRequest<DistributorInvoice>(
    `/commerce/distributor/orders/${orderId}/invoice/`,
    jsonInit("POST", { note }),
    "صدور صورت‌حساب ناموفق بود."
  );
}

export function getDistributorPayments(filters: {
  cafe?: number;
  order?: number;
  method?: string;
} = {}): Promise<DistributorPayment[]> {
  return apiGetAll<DistributorPayment>(
    withQuery("/commerce/distributor/payments/", {
      cafe: filters.cafe,
      order: filters.order,
      method: filters.method,
    }),
    "دریافت فهرست پرداخت‌ها ناموفق بود."
  );
}

export function getDistributorOrderPayments(orderId: number): Promise<DistributorPayment[]> {
  return apiRequest<DistributorPayment[]>(
    `/commerce/distributor/orders/${orderId}/payments/`,
    {},
    "دریافت پرداخت‌های سفارش ناموفق بود."
  );
}

export function recordDistributorPayment(
  orderId: number,
  payload: DistributorPaymentPayload
): Promise<DistributorPayment> {
  return apiRequest<DistributorPayment>(
    `/commerce/distributor/orders/${orderId}/payments/`,
    jsonInit("POST", payload),
    "ثبت پرداخت ناموفق بود."
  );
}

export function getDistributorReturns(): Promise<DistributorReturn[]> {
  return apiGetAll<DistributorReturn>(
    "/commerce/distributor/returns/",
    "دریافت فهرست درخواست‌های مرجوعی ناموفق بود."
  );
}

export function reviewDistributorReturn(
  id: number,
  action: "approved" | "rejected",
  note = ""
): Promise<DistributorReturn> {
  return apiRequest<DistributorReturn>(
    `/commerce/distributor/returns/${id}/review/`,
    jsonInit("POST", { action, note }),
    "بررسی درخواست مرجوعی ناموفق بود."
  );
}

export async function downloadDistributorReport(
  kind: ReportKind,
  params: Record<string, string | number | boolean | undefined | null>,
  format: "csv" | "xlsx"
): Promise<void> {
  const path = withQuery(REPORT_PATHS[kind], { ...params, export: format });
  const response = await sendRequest(path);
  if (!response.ok) throw new Error(await distributorError(response, "دریافت خروجی گزارش ناموفق بود."));
  let blob: Blob;
  try {
    blob = await response.blob();
  } catch {
    throw new Error(INVALID_RESPONSE);
  }
  let filename = `distributor-${kind}-report.${format}`;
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
