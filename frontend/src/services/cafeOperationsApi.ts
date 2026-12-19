import type { CafeAddon, CafeMenuItem } from "../data/cafeCatalog";
import { cafeApiFetch, cafeApiGetAll, cafeApiJson, cafeApiMutation, cafeMediaUrl } from "./cafeApiClient";

export type BackendTable = {
  id: number; name: string; table_number: number | string; is_active: boolean; capacity?: number | null;
  qr_token?: string; qr_url?: string;
};
export type BackendPaymentBreakdown = Record<string, { total: string | number; count: number }>;
export type BackendShift = {
  id: number; cashier: number; cashier_name: string; status: "open" | "closed" | "finalized";
  register_label?: string; opening_cash: string | number; started_at: string; closed_at: string | null;
  counted_cash: string | number | null; expected_cash: string | number | null; cash_variance: string | number | null;
  finalized_at: string | null;
  payment_summary: { payment_breakdown: BackendPaymentBreakdown; total_sales: string | number; invoice_count: number; refund_total: string | number };
};
export type BackendInvoiceAddon = { id: number; addon: number; addon_title: string; price: string | number };
export type BackendInvoiceItem = {
  id: number; order_item?: number | null; cafe_product: number | null; product_title: string;
  unit_price: string | number; quantity: number; refunded_quantity?: number; total_price: string | number;
  notes?: string; addons?: BackendInvoiceAddon[];
};
export type BackendOrderTable = { id: number; name: string; table_number: string | number };
export type BackendOrderItem = {
  id: number; cafe_product: number | null; product_title: string; unit_price: string | number;
  quantity: number; total_price: string | number; notes?: string; addons?: BackendInvoiceAddon[];
};
export type BackendOrder = {
  id: number; order_number: string; status: string; payment_status: string; subtotal: string | number;
  total_price: string | number; notes?: string; created_at: string; table?: BackendOrderTable | null; items: BackendOrderItem[];
};
export type BackendInvoice = {
  id: number; invoice_number: string; status: "pending_payment" | "paid" | "cancelled";
  payment_method: string | null; shift: number | null; subtotal: string | number;
  discount_type?: string; discount_value?: string | number; discount_total: string | number;
  tax_total?: string | number; total_price: string | number; notes?: string;
  created_by?: number | null; created_by_name?: string | null; item_count?: number;
  created_at: string; paid_at: string | null; order?: BackendOrder | null; items?: BackendInvoiceItem[];
};
export type BackendExpense = {
  id: number; category: number | null; category_name?: string | null; title: string;
  amount: string | number; spent_at: string; notes?: string; status: "active" | "voided"; created_at?: string;
};
export type BackendExpenseCategory = { id: number; name: string; is_active: boolean };

export type CafeTableRow = { id: string; number: string; name: string; backendId?: number };
export type CafeShiftRow = {
  id: string; cashierName: string; startedAt: string; endedAt?: string; status: "open" | "closed";
  invoiceCount: number; total: number; paymentTotals: Record<string, number>; invoiceIds: string[];
  expectedCash?: number; countedCash?: number; cashVariance?: number; finalClose?: boolean;
};
export type CafeExpenseRow = { id: string; title: string; category: string; amount: number; date: string; note: string };
export type CafeSaleRow = {
  id: string; title?: string; createdAt: string;
  items: { id: string; productId?: string; name: string; price: number; qty: number; note?: string; addons?: { id: string; name: string; price: number; qty: number }[] }[];
  subtotal: number; discount: number; discountType?: "amount" | "percent"; total: number;
  payment: string; orderType: string; table: string; customer: string; shiftId?: string; cashierName?: string;
  sourceOrderId?: number; sourceInvoiceId?: number;
};

const cafePath = (slug: string, path: string) => `/cafe/${encodeURIComponent(slug)}${path}`;

/** Maps the POS labels used by the workspace to the backend payment-method codes. */
export function toBackendPaymentMethod(value: string): string {
  switch (value) {
    case "pos": return "card";
    case "transfer": return "card_to_card";
    case "snapp": return "online";
    case "cash": return "cash";
    default: return value;
  }
}

/** Maps backend payment-method codes back to the workspace POS labels. */
export function fromBackendPaymentMethod(value?: string | null): string {
  switch (value) {
    case "card": return "pos";
    case "card_to_card": return "transfer";
    case "online": return "snapp";
    case "cash": return "cash";
    default: return value || "cash";
  }
}

export function mapBackendTable(row: BackendTable): CafeTableRow {
  return { id: String(row.id), number: String(row.table_number ?? ""), name: row.name || "", backendId: row.id };
}

export function mapBackendShift(row: BackendShift): CafeShiftRow {
  const breakdown = row.payment_summary?.payment_breakdown || {};
  const paymentTotals: Record<string, number> = {};
  for (const [code, entry] of Object.entries(breakdown)) {
    paymentTotals[fromBackendPaymentMethod(code)] = Number(entry?.total || 0);
  }
  return {
    id: String(row.id),
    cashierName: row.cashier_name || "",
    startedAt: row.started_at,
    endedAt: row.closed_at || row.finalized_at || undefined,
    status: row.status === "open" ? "open" : "closed",
    invoiceCount: Number(row.payment_summary?.invoice_count || 0),
    total: Number(row.payment_summary?.total_sales || 0),
    paymentTotals,
    invoiceIds: [],
    expectedCash: row.expected_cash === null || row.expected_cash === undefined ? undefined : Number(row.expected_cash),
    countedCash: row.counted_cash === null || row.counted_cash === undefined ? undefined : Number(row.counted_cash),
    cashVariance: row.cash_variance === null || row.cash_variance === undefined ? undefined : Number(row.cash_variance),
    finalClose: row.status === "finalized"
  };
}

/** Turns an invoice (manual POS or guest-order invoice) into the shape used by the workspace. */
export function mapBackendInvoiceToSale(invoice: BackendInvoice, cashierFallback = ""): CafeSaleRow {
  const order = invoice.order || null;
  const items = (invoice.items || []).map(item => ({
    id: String(item.id),
    productId: item.cafe_product ? String(item.cafe_product) : undefined,
    name: item.product_title,
    price: Number(item.unit_price),
    qty: Number(item.quantity),
    note: item.notes || "",
    addons: (item.addons || []).map(addon => ({
      id: String(addon.addon), name: addon.addon_title, price: Number(addon.price), qty: Number(item.quantity)
    }))
  }));
  return {
    id: invoice.invoice_number,
    title: invoice.notes || `فاکتور ${invoice.invoice_number}`,
    createdAt: invoice.paid_at || invoice.created_at,
    items,
    subtotal: Number(invoice.subtotal),
    discount: Number(invoice.discount_total),
    discountType: invoice.discount_type === "percent" ? "percent" : "amount",
    total: Number(invoice.total_price),
    payment: invoice.status === "paid" ? fromBackendPaymentMethod(invoice.payment_method) : "pending",
    orderType: order ? (order.table ? "میز" : "سفارش آنلاین") : "صندوق",
    table: order?.table ? `میز ${order.table.table_number}${order.table.name ? " · " + order.table.name : ""}` : "",
    customer: "",
    shiftId: invoice.shift ? String(invoice.shift) : undefined,
    cashierName: invoice.created_by_name || cashierFallback,
    sourceOrderId: order?.id,
    sourceInvoiceId: invoice.id
  };
}

export function mapBackendExpense(row: BackendExpense): CafeExpenseRow {
  return {
    id: String(row.id),
    title: row.title,
    category: row.category_name || "سایر",
    amount: Number(row.amount),
    date: row.spent_at || row.created_at || new Date().toISOString(),
    note: row.notes || ""
  };
}

type BackendProductRow = {
  id: number; category?: number | null; category_name?: string | null; name: string; description?: string;
  image?: string | null; price: string | number; status: string;
  addons?: Array<{ addon: number; addon_name?: string; addon_price?: string | number; addon_status?: string }>;
};
type BackendAddonRow = { id: number; name: string; description?: string; price: string | number; status: string };

export type BackendMenuSnapshot = { items: CafeMenuItem[]; addons: CafeAddon[] };

/** Reads the cafe's real menu (products with linked add-ons) so POS and menu screens use server ids. */
export async function fetchBackendMenu(slug: string): Promise<BackendMenuSnapshot> {
  const [products, addonRows] = await Promise.all([
    cafeApiGetAll<BackendProductRow>(cafePath(slug, "/menu/products/")),
    cafeApiGetAll<BackendAddonRow>(cafePath(slug, "/menu/addons/"))
  ]);
  const addons: CafeAddon[] = addonRows.map(row => ({
    id: `backend-addon-${row.id}`,
    backendId: row.id,
    name: row.name,
    price: Number(row.price),
    ingredients: [],
    active: row.status === "active"
  }));
  const addonByBackendId = new Map(addons.map(addon => [addon.backendId as number, addon]));
  const items: CafeMenuItem[] = products.map(row => ({
    id: `backend-product-${row.id}`,
    backendId: row.id,
    name: row.name,
    category: row.category_name || "",
    price: Number(row.price),
    cost: 0,
    description: row.description || "",
    active: row.status === "published",
    imageUrl: cafeMediaUrl(row.image) || undefined,
    ingredients: [],
    addons: (row.addons || []).map(link => addonByBackendId.get(link.addon)).filter((addon): addon is CafeAddon => Boolean(addon)),
    source: "custom"
  }));
  return { items, addons };
}

// ---- Tables ----

export const fetchCafeTables = (slug: string) => cafeApiGetAll<BackendTable>(cafePath(slug, "/tables/"));

export const createCafeTable = (slug: string, input: { table_number: string; name: string }) =>
  cafeApiMutation<BackendTable>(cafePath(slug, "/tables/"), "POST", { ...input, is_active: true }, "ثبت میز جدید در سرور ناموفق بود.");

export const deleteCafeTable = (slug: string, id: number) =>
  cafeApiMutation<void>(cafePath(slug, `/tables/${id}/`), "DELETE", undefined, "حذف میز از سرور ناموفق بود.");

// ---- Shifts ----

export const fetchCafeShifts = (slug: string) => cafeApiGetAll<BackendShift>(cafePath(slug, "/shifts/"));

export const openCafeShift = (slug: string, openingCash = 0, registerLabel = "") =>
  cafeApiMutation<BackendShift>(cafePath(slug, "/shifts/"), "POST", { opening_cash: String(openingCash), register_label: registerLabel }, "شروع شیفت جدید در سرور ناموفق بود.");

export const closeCafeShift = (slug: string, id: number, input: { counted_cash: number; card_batch_total?: number; transfer_total?: number; notes?: string }) =>
  cafeApiMutation<BackendShift>(cafePath(slug, `/shifts/${id}/close/`), "POST", {
    counted_cash: String(input.counted_cash),
    ...(input.card_batch_total !== undefined ? { card_batch_total: String(input.card_batch_total) } : {}),
    ...(input.transfer_total !== undefined ? { transfer_total: String(input.transfer_total) } : {}),
    notes: input.notes || ""
  }, "بستن شیفت در سرور ناموفق بود.");

export const finalizeCafeShift = (slug: string, id: number) =>
  cafeApiMutation<BackendShift>(cafePath(slug, `/shifts/${id}/finalize/`), "POST", {}, "تأیید نهایی شیفت در سرور ناموفق بود.");

// ---- Invoices (POS) ----

export const fetchCafeInvoices = (slug: string, status?: "pending_payment" | "paid" | "cancelled") =>
  cafeApiGetAll<BackendInvoice>(cafePath(slug, `/invoices/${status ? `?status=${status}` : ""}`));

export const fetchCafeInvoice = (slug: string, id: number) =>
  cafeApiJson<BackendInvoice>(cafePath(slug, `/invoices/${id}/`), {}, "دریافت فاکتور از سرور ناموفق بود.");

export const createCafeInvoice = (slug: string, input: { discount_type: "none" | "percent" | "amount"; discount_value: string | number; notes?: string }) =>
  cafeApiMutation<BackendInvoice>(cafePath(slug, "/invoices/"), "POST", input, "ایجاد فاکتور جدید در سرور ناموفق بود.");

export const updateCafeInvoice = (slug: string, id: number, input: { discount_type?: "none" | "percent" | "amount"; discount_value?: string | number; notes?: string }) =>
  cafeApiMutation<BackendInvoice>(cafePath(slug, `/invoices/${id}/`), "PATCH", input, "ویرایش فاکتور در سرور ناموفق بود.");

export const addCafeInvoiceItem = (slug: string, invoiceId: number, input: { cafe_product: number; quantity: number; addon_ids?: number[]; notes?: string }) =>
  cafeApiMutation<BackendInvoiceItem>(cafePath(slug, `/invoices/${invoiceId}/items/`), "POST", {
    cafe_product: input.cafe_product, quantity: input.quantity, addon_ids: input.addon_ids || [], notes: input.notes || ""
  }, "افزودن قلم به فاکتور در سرور ناموفق بود.");

export const removeCafeInvoiceItem = (slug: string, invoiceId: number, itemId: number) =>
  cafeApiMutation<void>(cafePath(slug, `/invoices/${invoiceId}/items/${itemId}/`), "DELETE", undefined, "حذف قلم فاکتور از سرور ناموفق بود.");

export const checkoutCafeInvoice = (slug: string, invoiceId: number, paymentMethod: string) =>
  cafeApiMutation<BackendInvoice>(cafePath(slug, `/invoices/${invoiceId}/payments/`), "POST", { payment_method: toBackendPaymentMethod(paymentMethod) }, "ثبت پرداخت فاکتور در سرور ناموفق بود.");

export const payCafeOrder = (slug: string, orderId: number, paymentMethod: string) =>
  cafeApiMutation<BackendOrder>(cafePath(slug, `/orders/${orderId}/payment/`), "POST", { paid: true, payment_method: toBackendPaymentMethod(paymentMethod) }, "ثبت پرداخت سفارش آنلاین در سرور ناموفق بود.");

export const voidCafeInvoice = (slug: string, invoiceId: number, reason = "") =>
  cafeApiMutation<BackendInvoice>(cafePath(slug, `/invoices/${invoiceId}/void/`), "POST", { reason }, "لغو فاکتور در سرور ناموفق بود.");

// ---- Expenses ----

export const fetchCafeExpenses = (slug: string) => cafeApiGetAll<BackendExpense>(cafePath(slug, "/expenses/"));

export const fetchExpenseCategories = (slug: string) => cafeApiGetAll<BackendExpenseCategory>(cafePath(slug, "/expense-categories/?active=true"));

export const createExpenseCategory = (slug: string, name: string) =>
  cafeApiMutation<BackendExpenseCategory>(cafePath(slug, "/expense-categories/"), "POST", { name }, "ثبت دسته هزینه در سرور ناموفق بود.");

export const createCafeExpense = (slug: string, input: { title: string; amount: number; categoryId: number; notes?: string; spentAt?: string }) =>
  cafeApiMutation<BackendExpense>(cafePath(slug, "/expenses/"), "POST", {
    title: input.title, amount: String(input.amount), category: input.categoryId, notes: input.notes || "",
    ...(input.spentAt ? { spent_at: input.spentAt } : {})
  }, "ثبت هزینه در سرور ناموفق بود.");

export const voidCafeExpense = (slug: string, id: number) =>
  cafeApiMutation<BackendExpense>(cafePath(slug, `/expenses/${id}/void/`), "POST", {}, "ابطال هزینه در سرور ناموفق بود.");

// ---- Cafe profile ----

export const fetchCafeProfile = (slug: string) =>
  cafeApiJson<{ id: number; name: string; brand_color: string }>(cafePath(slug, "/me/"), {}, "دریافت پروفایل کافه از سرور ناموفق بود.");

export const patchCafeProfile = (slug: string, input: { name?: string; brand_color?: string }) =>
  cafeApiMutation<{ id: number; name: string; brand_color: string }>(cafePath(slug, "/me/"), "PATCH", input, "ذخیره تنظیمات کافه در سرور ناموفق بود.");

/** Small helper to swallow network errors while keeping response failure visible to callers. */
export async function safeResponse<T>(request: () => Promise<T>): Promise<{ ok: true; data: T } | { ok: false; error: unknown }> {
  try { return { ok: true, data: await request() }; }
  catch (error) { return { ok: false, error }; }
}

/** Returns the message of a thrown error, or the fallback. */
export function errorText(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

// Re-exported for components that only import this module.
export { cafeApiFetch };
