import type { CafeAddon, CafeIngredient, CafeMenuItem } from "../data/cafeCatalog";
import { cafeApiFetch, cafeApiGetAll, cafeApiJson, cafeApiMutation, cafeMediaUrl, readApiError } from "./cafeApiClient";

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
  id: string; cashierId?: number; cashierName: string; startedAt: string; endedAt?: string; status: "open" | "closed";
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
    cashierId: row.cashier,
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

export type BackendRecipeRow = {
  id: number; cafe_product?: number; addon?: number; ingredient: number;
  ingredient_name: string; ingredient_unit: string; quantity: string | number;
};

export const fetchProductRecipe = (slug: string, productId: number) =>
  cafeApiGetAll<BackendRecipeRow>(cafePath(slug, `/menu/products/${productId}/recipe/`));

export const fetchAddonRecipe = (slug: string, addonId: number) =>
  cafeApiGetAll<BackendRecipeRow>(cafePath(slug, `/menu/addons/${addonId}/recipe/`));

const BACKEND_UNIT_BASE_FACTOR: Record<string, number> = {
  gram: 1, kilogram: 1000, milliliter: 1, liter: 1000, piece: 1
};

/** How many grams, milliliters or pieces one recipe unit equals. */
function recipeUnitBaseFactor(unit: string): number {
  const value = unit.trim().toLocaleLowerCase("fa-IR");
  if (value === "کیلوگرم" || value === "کیلو" || value === "kg") return 1000;
  if (value === "لیتر" || value === "l" || value === "liter") return 1000;
  return 1;
}

/** Backend ingredient unit that matches a recipe unit when the material is created from the recipe editor. */
function backendUnitForRecipeUnit(unit: string): string {
  const value = unit.trim().toLocaleLowerCase("fa-IR");
  if (value === "ml" || value === "میلی‌لیتر" || value === "میلی لیتر") return "milliliter";
  if (value === "l" || value === "لیتر") return "liter";
  if (value === "گرم" || value === "g") return "gram";
  if (value === "کیلوگرم" || value === "کیلو" || value === "kg") return "kilogram";
  return "piece";
}

/** Recipe unit shown in the menu editor for a backend ingredient unit. */
function displayRecipeUnit(backendUnit: string): string {
  if (backendUnit === "kilogram" || backendUnit === "gram") return "g";
  if (backendUnit === "liter" || backendUnit === "milliliter") return "ml";
  if (backendUnit === "piece") return "عدد";
  return "g";
}

/** Converts a quantity from a recipe unit (g/ml/عدد/کیلوگرم/لیتر) into the ingredient's backend unit. */
export function toBackendRecipeQuantity(amount: number, recipeUnit: string, backendUnit: string): number {
  const base = amount * recipeUnitBaseFactor(recipeUnit);
  const ingredientFactor = BACKEND_UNIT_BASE_FACTOR[backendUnit] || 1;
  return Number((base / ingredientFactor).toFixed(3));
}

function mapBackendRecipeRow(row: BackendRecipeRow, ingredient?: BackendIngredient): CafeIngredient {
  const backendUnit = row.ingredient_unit || ingredient?.unit || "gram";
  const unit = displayRecipeUnit(backendUnit);
  const ingredientFactor = BACKEND_UNIT_BASE_FACTOR[backendUnit] || 1;
  const recipeFactor = recipeUnitBaseFactor(unit);
  const perRecipeUnit = ingredientFactor / recipeFactor;
  const averageCost = Number(ingredient?.average_cost || 0);
  return {
    name: row.ingredient_name,
    amount: Number(((Number(row.quantity) * ingredientFactor) / recipeFactor).toFixed(3)),
    unit,
    unitCost: averageCost / perRecipeUnit,
    backendId: row.ingredient,
    inventoryItemId: String(row.ingredient),
    inventoryUnit: fromBackendUnit(backendUnit)
  };
}

export type BackendMenuSnapshot = { items: CafeMenuItem[]; addons: CafeAddon[] };

/** Reads the cafe's real menu (products, linked add-ons and recipes) so POS and menu screens use server ids. */
export async function fetchBackendMenu(slug: string): Promise<BackendMenuSnapshot> {
  const [allProducts, addonRows, ingredientRows] = await Promise.all([
    cafeApiGetAll<BackendProductRow>(cafePath(slug, "/menu/products/")),
    cafeApiGetAll<BackendAddonRow>(cafePath(slug, "/menu/addons/")),
    fetchCafeIngredients(slug)
  ]);
  // Archived products stay on the server for old invoices but are removed from the menu workspace.
  const products = allProducts.filter(row => row.status !== "archived");
  const ingredientById = new Map(ingredientRows.map(row => [row.id, row]));
  const [productRecipes, addonRecipes] = await Promise.all([
    Promise.all(products.map(row => fetchProductRecipe(slug, row.id).catch(() => [] as BackendRecipeRow[]))),
    Promise.all(addonRows.map(row => fetchAddonRecipe(slug, row.id).catch(() => [] as BackendRecipeRow[])))
  ]);
  const addons: CafeAddon[] = addonRows.map((row, index) => ({
    id: `backend-addon-${row.id}`,
    backendId: row.id,
    name: row.name,
    price: Number(row.price),
    ingredients: (addonRecipes[index] || []).map(line => mapBackendRecipeRow(line, ingredientById.get(line.ingredient))),
    active: row.status === "active"
  }));
  const addonByBackendId = new Map(addons.map(addon => [addon.backendId as number, addon]));
  const items: CafeMenuItem[] = products.map((row, index) => {
    const ingredients = (productRecipes[index] || []).map(line => mapBackendRecipeRow(line, ingredientById.get(line.ingredient)));
    return {
      id: `backend-product-${row.id}`,
      backendId: row.id,
      name: row.name,
      category: row.category_name || "",
      price: Number(row.price),
      cost: ingredients.reduce((sum, entry) => sum + entry.amount * entry.unitCost, 0),
      description: row.description || "",
      active: row.status === "published",
      imageUrl: cafeMediaUrl(row.image) || undefined,
      ingredients,
      addons: (row.addons || []).map(link => addonByBackendId.get(link.addon)).filter((addon): addon is CafeAddon => Boolean(addon)),
      source: "custom"
    };
  });
  return { items, addons };
}

// ---- Menu categories and direct menu writes ----

export type BackendCategoryRow = { id: number; name: string; sort_order?: number; is_active?: boolean };

export const fetchCafeCategories = (slug: string) =>
  cafeApiGetAll<BackendCategoryRow>(cafePath(slug, "/menu/categories/"));

export const createCafeCategory = (slug: string, name: string, sortOrder = 0) =>
  cafeApiMutation<BackendCategoryRow>(cafePath(slug, "/menu/categories/"), "POST", { name, sort_order: sortOrder }, "ساخت دسته‌بندی در سرور ناموفق بود.");

export const updateCafeProductStatus = (slug: string, productId: number, status: "published" | "draft" | "unavailable") =>
  cafeApiMutation<unknown>(cafePath(slug, `/menu/products/${productId}/`), "PATCH", { status }, "تغییر وضعیت محصول در سرور ناموفق بود.");

export const archiveCafeProduct = (slug: string, productId: number) =>
  cafeApiMutation<void>(cafePath(slug, `/menu/products/${productId}/`), "DELETE", undefined, "حذف محصول از سرور ناموفق بود.");

export const bulkUpdateCafeProducts = (slug: string, payload: {
  product_ids: number[]; status?: "published" | "draft" | "unavailable"; category?: number | null;
  price_change_type?: "percent" | "amount"; price_change_value?: number;
}) => cafeApiMutation<{ updated_count: number }>(cafePath(slug, "/menu/products/bulk/"), "POST", payload, "عملیات گروهی روی محصولات ناموفق بود.");

export const updateCafeAddonStatus = (slug: string, addonId: number, status: "active" | "inactive") =>
  cafeApiMutation<unknown>(cafePath(slug, `/menu/addons/${addonId}/`), "PATCH", { status }, "تغییر وضعیت افزودنی در سرور ناموفق بود.");

export const archiveCafeAddon = (slug: string, addonId: number) =>
  cafeApiMutation<void>(cafePath(slug, `/menu/addons/${addonId}/`), "DELETE", undefined, "حذف افزودنی از سرور ناموفق بود.");

// ---- Tables ----

export const fetchCafeTables = (slug: string) => cafeApiGetAll<BackendTable>(cafePath(slug, "/tables/"));

export const createCafeTable = (slug: string, input: { table_number: string; name: string }) =>
  cafeApiMutation<BackendTable>(cafePath(slug, "/tables/"), "POST", { ...input, is_active: true }, "ثبت میز جدید در سرور ناموفق بود.");

export const deleteCafeTable = (slug: string, id: number) =>
  cafeApiMutation<void>(cafePath(slug, `/tables/${id}/`), "DELETE", undefined, "حذف میز از سرور ناموفق بود.");

// ---- Shifts ----

export const fetchCafeShifts = (slug: string) => cafeApiGetAll<BackendShift>(cafePath(slug, "/shifts/"));

/** The logged-in cashier's own open shift; null when they have none. */
export const fetchCurrentCafeShift = async (slug: string): Promise<BackendShift | null> => {
  const response = await cafeApiFetch(cafePath(slug, "/shifts/current/"));
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(await readApiError(response, "دریافت شیفت جاری از سرور ناموفق بود."));
  return response.json() as Promise<BackendShift>;
};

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

// ---- Employees ----

export type BackendEmployeeRole = "manager" | "accountant" | "cashier" | "employee";
export type BackendEmployee = {
  id: number; username: string; phone: string; role: BackendEmployeeRole; is_active: boolean;
  invitation_status: string | null; created_at: string;
  invitation_token?: string; invitation_expires_at?: string | null;
};

export const fetchCafeEmployees = (slug: string) =>
  cafeApiGetAll<BackendEmployee>(cafePath(slug, "/employees/"));

export const createCafeEmployee = (slug: string, input: { username?: string; phone?: string; role: BackendEmployeeRole }) =>
  cafeApiMutation<BackendEmployee>(cafePath(slug, "/employees/"), "POST", input, "افزودن کارمند در سرور ناموفق بود.");

export const updateCafeEmployee = (slug: string, id: number, input: { role?: BackendEmployeeRole; is_active?: boolean }) =>
  cafeApiMutation<BackendEmployee>(cafePath(slug, `/employees/${id}/`), "PATCH", input, "ویرایش کارمند در سرور ناموفق بود.");

export const resendCafeEmployeeInvite = (slug: string, id: number) =>
  cafeApiMutation<{ invitation_token?: string; expires_at?: string }>(cafePath(slug, `/employees/${id}/resend-invite/`), "POST", {}, "ارسال مجدد دعوت‌نامه ناموفق بود.");

export const revokeCafeEmployeeSessions = (slug: string, id: number) =>
  cafeApiMutation<{ revoked: number }>(cafePath(slug, `/employees/${id}/revoke-sessions/`), "POST", {}, "باطل کردن نشست‌های کارمند ناموفق بود.");

// ---- Inventory: ingredients & ledger ----

export type BackendIngredient = {
  id: number; name: string; catalog_item: number | null; unit: string;
  current_stock: string | number; low_stock_threshold: string | number;
  average_cost: string | number; is_low_stock: boolean; is_active: boolean;
};
export type CafeInventoryRow = {
  id?: string; backendId?: number; name: string; unit: string; qty: number; min: number; unitPrice?: number;
};

const UNIT_LABELS: Record<string, string> = {
  gram: "گرم", kilogram: "کیلوگرم", milliliter: "میلی‌لیتر", liter: "لیتر", piece: "عدد"
};
const UNIT_CODES: Record<string, string> = {
  "گرم": "gram", "کیلوگرم": "kilogram", "میلی‌لیتر": "milliliter", "لیتر": "liter", "عدد": "piece"
};

/** Persian inventory label for a backend unit code. */
export function fromBackendUnit(code?: string | null): string {
  return code ? UNIT_LABELS[code] || code : "";
}

/** Backend unit code for a Persian inventory label (falls back to "kilogram"). */
export function toBackendUnit(label: string): string {
  return UNIT_CODES[label.trim()] || "kilogram";
}

export const INVENTORY_UNIT_OPTIONS = ["کیلوگرم", "گرم", "لیتر", "میلی‌لیتر", "عدد"];

const roundQty = (value: number) => Number(Number(value).toFixed(3));

export function mapBackendIngredient(row: BackendIngredient): CafeInventoryRow {
  return {
    id: String(row.id), backendId: row.id, name: row.name, unit: fromBackendUnit(row.unit),
    qty: Number(row.current_stock), min: Number(row.low_stock_threshold), unitPrice: Number(row.average_cost)
  };
}

export const fetchCafeIngredients = (slug: string) =>
  cafeApiGetAll<BackendIngredient>(cafePath(slug, "/inventory/ingredients/?active=true"));

export const createCafeIngredient = (slug: string, input: { name: string; unit: string; min?: number }) =>
  cafeApiMutation<BackendIngredient>(cafePath(slug, "/inventory/ingredients/"), "POST", {
    name: input.name.trim(), unit: toBackendUnit(input.unit),
    low_stock_threshold: String(Math.max(0, Number(input.min || 0)))
  }, "ثبت ماده اولیه در سرور ناموفق بود.");

export const updateCafeIngredient = (slug: string, id: number, input: { name?: string; unit?: string; low_stock_threshold?: number }) =>
  cafeApiMutation<BackendIngredient>(cafePath(slug, `/inventory/ingredients/${id}/`), "PATCH", {
    ...(input.name !== undefined ? { name: input.name.trim() } : {}),
    ...(input.unit !== undefined ? { unit: toBackendUnit(input.unit) } : {}),
    ...(input.low_stock_threshold !== undefined ? { low_stock_threshold: String(input.low_stock_threshold) } : {})
  }, "ویرایش ماده اولیه در سرور ناموفق بود.");

export const deactivateCafeIngredient = (slug: string, id: number) =>
  cafeApiMutation<void>(cafePath(slug, `/inventory/ingredients/${id}/`), "DELETE", undefined, "حذف ماده اولیه از سرور ناموفق بود.");

export const createInventoryTransaction = (slug: string, input: { ingredient: number; type: "purchase" | "waste" | "adjustment"; quantity: number; notes?: string }) =>
  cafeApiMutation<unknown>(cafePath(slug, "/inventory/transactions/"), "POST", {
    ingredient: input.ingredient, transaction_type: input.type, quantity: String(roundQty(input.quantity)), notes: input.notes || ""
  }, "ثبت گردش انبار در سرور ناموفق بود.");

// ---- Suppliers & purchase receipts ----

export type BackendSupplier = { id: number; name: string; phone?: string; contact_name?: string; notes?: string; is_active: boolean };
export type BackendPurchaseReceiptItem = {
  id: number; ingredient: number; ingredient_name: string; unit: string;
  quantity: string | number; rejected_quantity?: string | number; discrepancy_note?: string;
  unit_cost: string | number; line_total: string | number; created_at?: string;
};
export type BackendPurchaseReceipt = {
  id: number; receipt_number: string; status: "active" | "voided"; supplier: number | null; supplier_name: string | null;
  purchased_at: string; due_date: string | null; notes: string; total_amount: string | number;
  items: BackendPurchaseReceiptItem[]; created_at: string; voided_at?: string | null; void_reason?: string;
};
export type CafePurchaseRecord = {
  id: string; backendId?: number; name: string; quantity: number; unit: string; unitPrice: number;
  supplier: string; createdAt: string; total?: number; status?: string; itemsText?: string;
};

export function mapBackendPurchaseReceipt(row: BackendPurchaseReceipt): CafePurchaseRecord {
  const items = row.items || [];
  const totalQty = items.reduce((sum, item) => sum + Number(item.quantity || 0), 0);
  return {
    id: row.receipt_number, backendId: row.id,
    name: items.map(item => item.ingredient_name).join("، ") || "رسید خرید",
    quantity: totalQty,
    unit: items[0] ? fromBackendUnit(items[0].unit) : "",
    unitPrice: totalQty > 0 ? Number(row.total_amount) / totalQty : 0,
    supplier: row.supplier_name || "",
    createdAt: row.purchased_at || row.created_at,
    total: Number(row.total_amount), status: row.status,
    itemsText: items.map(item => `${item.ingredient_name}: ${Number(item.quantity)} ${fromBackendUnit(item.unit)}`).join("، ")
  };
}

export const fetchCafeSuppliers = (slug: string) =>
  cafeApiGetAll<BackendSupplier>(cafePath(slug, "/suppliers/?active=true"));

export const createCafeSupplier = (slug: string, input: { name: string; phone?: string }) =>
  cafeApiMutation<BackendSupplier>(cafePath(slug, "/suppliers/"), "POST", {
    name: input.name.trim(), phone: input.phone || ""
  }, "ثبت تأمین‌کننده در سرور ناموفق بود.");

export const fetchPurchaseReceipts = (slug: string) =>
  cafeApiGetAll<BackendPurchaseReceipt>(cafePath(slug, "/purchase-receipts/"));

export const createPurchaseReceipt = (slug: string, input: { supplier_id?: number | null; notes?: string; lines: { ingredient: number; quantity: number; line_total: number }[] }) =>
  cafeApiMutation<BackendPurchaseReceipt>(cafePath(slug, "/purchase-receipts/"), "POST", {
    ...(input.supplier_id ? { supplier_id: input.supplier_id } : {}),
    notes: input.notes || "",
    lines: input.lines.map(line => ({
      ingredient: line.ingredient, quantity: String(roundQty(line.quantity)), line_total: String(Number(line.line_total.toFixed(2)))
    }))
  }, "ثبت رسید خرید در سرور ناموفق بود.");

export const voidPurchaseReceipt = (slug: string, id: number, reason = "") =>
  cafeApiMutation<BackendPurchaseReceipt>(cafePath(slug, `/purchase-receipts/${id}/void/`), "POST", { reason }, "ابطال رسید خرید در سرور ناموفق بود.");

// ---- Menu recipes ----

export type BackendRecipeTarget = { type: "product" | "addon"; id: number };

async function replaceBackendRecipe(slug: string, target: BackendRecipeTarget, quantities: Map<number, number>, label: string): Promise<void> {
  const base = target.type === "product" ? `/menu/products/${target.id}/recipe/` : `/menu/addons/${target.id}/recipe/`;
  const current = await cafeApiGetAll<BackendRecipeRow>(cafePath(slug, base));
  const existingByIngredient = new Map(current.map(row => [row.ingredient, row]));
  for (const row of current) {
    if (quantities.has(row.ingredient)) continue;
    await cafeApiMutation<unknown>(cafePath(slug, `${base}${row.id}/`), "DELETE", undefined, `حذف ماده از رسپی «${label}» ناموفق بود.`);
  }
  for (const [ingredientId, quantity] of quantities) {
    const rounded = roundQty(quantity);
    if (rounded <= 0) throw new Error(`مقدار مصرف یک ماده در رسپی «${label}» بسیار کم است و در سرور ذخیره نمی‌شود.`);
    const existing = existingByIngredient.get(ingredientId);
    if (existing) {
      if (roundQty(Number(existing.quantity)) === rounded) continue;
      await cafeApiMutation<BackendRecipeRow>(cafePath(slug, `${base}${existing.id}/`), "PATCH", { quantity: String(rounded) }, `ویرایش رسپی «${label}» در سرور ناموفق بود.`);
    } else {
      await cafeApiMutation<BackendRecipeRow>(cafePath(slug, base), "POST", { ingredient: ingredientId, quantity: String(rounded) }, `ثبت رسپی «${label}» در سرور ناموفق بود.`);
    }
  }
}

/** Sends product and add-on recipes to the server, creating missing ingredients (and their opening purchase) when needed. */
export async function syncCafeRecipes(
  slug: string,
  targets: { target: BackendRecipeTarget; label: string; ingredients: CafeIngredient[] }[]
): Promise<{ createdIngredients: number; syncedRecipes: number }> {
  if (!targets.length) return { createdIngredients: 0, syncedRecipes: 0 };
  const ingredientRows = await fetchCafeIngredients(slug);
  const byId = new Map(ingredientRows.map(row => [row.id, row]));
  const byName = new Map(ingredientRows.map(row => [row.name.trim().toLocaleLowerCase("fa-IR"), row]));
  let createdIngredients = 0;
  for (const { target, label, ingredients } of targets) {
    const quantities = new Map<number, number>();
    for (const entry of ingredients) {
      const name = entry.name.trim();
      const amount = Number(entry.amount);
      if (!name || !(amount > 0) || !Number.isFinite(amount)) continue;
      let ingredient = (entry.backendId ? byId.get(entry.backendId) : undefined) || byName.get(name.toLocaleLowerCase("fa-IR"));
      if (!ingredient) {
        const backendUnit = entry.inventoryUnit ? toBackendUnit(entry.inventoryUnit) : backendUnitForRecipeUnit(entry.unit);
        const created = await createCafeIngredient(slug, { name, unit: fromBackendUnit(backendUnit), min: 0 });
        createdIngredients += 1;
        ingredient = created;
        byId.set(created.id, created);
        byName.set(created.name.trim().toLocaleLowerCase("fa-IR"), created);
        const purchaseQty = Number(entry.inventoryPurchaseQty || 0);
        const purchaseTotal = Number(entry.inventoryPurchaseTotal || 0);
        if (purchaseQty > 0 && Number.isFinite(purchaseQty) && purchaseTotal >= 0 && Number.isFinite(purchaseTotal)) {
          await createPurchaseReceipt(slug, { notes: `موجودی اولیه ماده «${name}»`, lines: [{ ingredient: created.id, quantity: purchaseQty, line_total: purchaseTotal }] });
        }
      }
      const backendQuantity = toBackendRecipeQuantity(amount, entry.unit, ingredient.unit);
      quantities.set(ingredient.id, (quantities.get(ingredient.id) || 0) + backendQuantity);
    }
    await replaceBackendRecipe(slug, target, quantities, label);
  }
  return { createdIngredients, syncedRecipes: targets.length };
}

// ---- Supply orders (roastery + distributor) ----

export type BackendSupplyOrderItem = {
  id: number; name: string; package_label: string; quantity: number;
  received_quantity: number | null; rejected_quantity: number; shortfall_quantity: number | null;
  discrepancy_note: string; unit_price: string | number; line_total: string | number;
};
export type BackendSupplyOrder = {
  id: string; source: "roastery" | "distributor"; source_order_id: number; order_number: string;
  supplier_id: number; supplier_name: string; status: string; status_display: string;
  payment_status: string; subtotal: string | number; shipping_cost: string | number;
  total: string | number; item_count: number; purchase_receipt_id: number | null;
  purchase_receipt_number: string | null; received_at: string | null;
  has_discrepancy: boolean; can_confirm_delivery: boolean; can_cancel: boolean;
  items: BackendSupplyOrderItem[]; created_at: string; updated_at: string;
};

export const fetchSupplyOrders = (slug: string, params?: { status?: string; source?: string }) => {
  const query = new URLSearchParams();
  if (params?.status) query.set("status", params.status);
  if (params?.source) query.set("source", params.source);
  const suffix = query.toString();
  return cafeApiGetAll<BackendSupplyOrder>(cafePath(slug, `/supply-orders/${suffix ? `?${suffix}` : ""}`));
};

export const confirmSupplyOrderDelivery = (
  slug: string, orderId: string,
  items?: { item_id: number; received_quantity: number; rejected_quantity?: number; discrepancy_note?: string }[]
) =>
  cafeApiMutation<BackendSupplyOrder>(cafePath(slug, `/supply-orders/${encodeURIComponent(orderId)}/confirm-delivery/`), "POST",
    items ? { items: items.map(item => ({
      item_id: item.item_id, received_quantity: String(roundQty(item.received_quantity)),
      rejected_quantity: String(roundQty(item.rejected_quantity || 0)), discrepancy_note: item.discrepancy_note || ""
    })) } : {},
    "تأیید تحویل سفارش در سرور ناموفق بود.");

export const cancelSupplyOrder = (slug: string, orderId: string) =>
  cafeApiMutation<BackendSupplyOrder>(cafePath(slug, `/supply-orders/${encodeURIComponent(orderId)}/cancel/`), "POST", {}, "لغو سفارش در سرور ناموفق بود.");

// ---- Menu price proposals ----

export type BackendPriceProposal = {
  id: number; target_type: string; target_id: number | null; target_name: string | null;
  ingredient_name?: string; ingredient_unit?: string; purchase_receipt_number?: string | null;
  old_unit_cost: string | number; new_unit_cost: string | number;
  old_recipe_cost: string | number; new_recipe_cost: string | number;
  current_price: string | number; suggested_price: string | number;
  status: "pending" | "reviewed" | "dismissed"; note?: string; created_at: string;
};

export const fetchMenuPriceProposals = (slug: string, status?: "pending" | "reviewed" | "dismissed") =>
  cafeApiGetAll<BackendPriceProposal>(cafePath(slug, `/menu-price-proposals/${status ? `?status=${status}` : ""}`));

export const reviewMenuPriceProposal = (slug: string, id: number, action: "reviewed" | "dismissed") =>
  cafeApiMutation<BackendPriceProposal>(cafePath(slug, `/menu-price-proposals/${id}/review/`), "POST", { action, note: "" }, "ثبت نتیجه بررسی پیشنهاد قیمت ناموفق بود.");

// ---- Reports ----

export type BackendSalesReport = {
  from: string; to: string; group_by: string;
  revenue: string | number; expense_total: string | number; net_profit: string | number; invoice_count: number;
  payment_breakdown: BackendPaymentBreakdown;
  buckets: { period: string; revenue: string | number; invoice_count: number }[];
  invoices: { id: number; invoice_number: string; total_price: string | number; paid_at: string | null; payment_method: string }[];
};
export type BackendProductsReport = {
  from: string; to: string; sort: string;
  products: { cafe_product_id: number | null; product_title: string; quantity: number; revenue: string | number }[];
};
export type BackendInventoryReport = {
  from: string; to: string; low_stock_count: number;
  items: {
    ingredient_id: number; name: string; unit: string; current_stock: string | number;
    low_stock_threshold: string | number; average_cost: string | number; is_low_stock: boolean;
    is_active: boolean; total_in: string | number; total_out: string | number; net_change: string | number;
  }[];
};
export type BackendShiftsReport = {
  from: string; to: string; totals: { total_sales: string | number; invoice_count: number; cash_variance: string | number };
  shifts: {
    id: number; cashier_id: number; cashier_name: string; status: string; register_label: string;
    opening_cash: string | number; started_at: string; closed_at: string | null;
    expected_cash: string | number | null; counted_cash: string | number | null; cash_variance: string | number | null;
    total_sales: string | number; invoice_count: number; payment_breakdown: BackendPaymentBreakdown;
  }[];
};
export type BackendExpensesReport = {
  from: string; to: string; total: string | number;
  categories: { category_id: number | null; category_name: string; total: string | number; count: number }[];
};

type ReportParams = Record<string, string | undefined>;

const reportPath = (slug: string, name: string, params: ReportParams) => {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) if (value) query.set(key, value);
  const suffix = query.toString();
  return cafePath(slug, `/reports/${name}/${suffix ? `?${suffix}` : ""}`);
};

export const fetchSalesReport = (slug: string, params: { from?: string; to?: string; groupBy?: string }) =>
  cafeApiJson<BackendSalesReport>(reportPath(slug, "sales", { from: params.from, to: params.to, groupBy: params.groupBy }), {}, "دریافت گزارش فروش از سرور ناموفق بود.");

export const fetchProductsReport = (slug: string, params: { from?: string; to?: string; sort?: string }) =>
  cafeApiJson<BackendProductsReport>(reportPath(slug, "products", { from: params.from, to: params.to, sort: params.sort }), {}, "دریافت گزارش محصولات از سرور ناموفق بود.");

export const fetchInventoryReport = (slug: string, params: { from?: string; to?: string }) =>
  cafeApiJson<BackendInventoryReport>(reportPath(slug, "inventory", { from: params.from, to: params.to }), {}, "دریافت گزارش موجودی از سرور ناموفق بود.");

export const fetchShiftsReport = (slug: string, params: { from?: string; to?: string }) =>
  cafeApiJson<BackendShiftsReport>(reportPath(slug, "shifts", { from: params.from, to: params.to }), {}, "دریافت گزارش شیفت‌ها از سرور ناموفق بود.");

export const fetchExpensesReport = (slug: string, params: { from?: string; to?: string }) =>
  cafeApiJson<BackendExpensesReport>(reportPath(slug, "expenses", { from: params.from, to: params.to }), {}, "دریافت گزارش هزینه‌ها از سرور ناموفق بود.");

export const fetchProfitabilityReport = (slug: string, params: { from?: string; to?: string; sort?: string }) =>
  cafeApiJson<{ from: string; to: string; revenue: string | number; cogs_total: string | number; gross_profit: string | number; gross_margin_percent: string | number; invoice_count: number }>(
    reportPath(slug, "profitability", { from: params.from, to: params.to, sort: params.sort }), {}, "دریافت گزارش سوددهی از سرور ناموفق بود.");

/** Downloads a server-generated CSV report with the auth header attached. */
export async function downloadReportCsv(slug: string, name: string, params: ReportParams): Promise<Blob> {
  const response = await cafeApiFetch(reportPath(slug, name, { ...params, export: "csv" }));
  if (!response.ok) throw new Error(await readApiError(response, "دریافت خروجی گزارش از سرور ناموفق بود."));
  return response.blob();
}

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
