import {
  cafeApiGetAll,
  cafeApiJson,
  cafeApiMutation,
  getBackendAuthSession
} from "./cafeApiClient";

export type WholesaleBusinessType = "corporate" | "local";
export type WholesaleDeliveryMode = "network" | "self" | "courier";

export type ApiBusinessReview = {
  id: number;
  rating: number;
  comment: string;
  created_at: string;
};

export type ApiBusiness = {
  id: number;
  owner: number;
  owner_username: string;
  name: string;
  type: WholesaleBusinessType;
  status: string;
  city: string;
  service_cities: string[];
  areas: string[];
  description: string;
  delivery_mode: WholesaleDeliveryMode;
  phone: string;
  owner_name: string;
  contact_email: string;
  registration_number: string;
  national_id: string;
  address: string;
  website: string;
  active: boolean;
  distributor_ids: number[];
  rating_average: number | null;
  rating_count: number;
  reviews: ApiBusinessReview[];
  products_count: number;
  created_at: string;
  updated_at: string;
};

export type ApiPriceTier = { min: number; price: number };

export type ApiProduct = {
  id: number;
  business: number;
  business_name: string;
  business_type: WholesaleBusinessType;
  business_city: string;
  business_service_cities: string[];
  business_areas: string[];
  business_delivery_mode: WholesaleDeliveryMode;
  business_active: boolean;
  business_distributor_ids: number[];
  name: string;
  sku: string;
  category: string;
  unit: string;
  description: string;
  image_url: string;
  base_price: number;
  moq: number;
  stock: number;
  shipping_cost: number;
  free_shipping_from: number;
  delivery_days: number;
  price_tiers: ApiPriceTier[];
  valid_until: string | null;
  active: boolean;
  created_at: string;
  updated_at: string;
};

export type ApiCartItem = {
  id: number;
  product: ApiProduct;
  quantity: number;
  unit_price: number;
  line_total: number;
  created_at: string;
};

export type ApiCart = {
  id: number;
  items: ApiCartItem[];
  subtotal: number;
  count: number;
  updated_at: string;
};

export type ApiReview = {
  id: number;
  order?: number;
  business?: number;
  rating: number;
  comment: string;
  buyer_label?: string;
  created_at: string;
  business_name?: string;
  order_number?: string;
  buyer_username?: string;
};

export type ApiOrderItem = {
  id: number;
  product: number | null;
  product_name: string;
  unit: string;
  quantity: number;
  unit_price: number;
  line_total: number;
};

export type ApiOrder = {
  id: number;
  order_number: string;
  status: string;
  status_label: string;
  buyer: number;
  buyer_name: string;
  buyer_phone: string;
  business: number;
  business_name: string;
  business_type: WholesaleBusinessType;
  business_city: string;
  business_delivery_mode: WholesaleDeliveryMode;
  city: string;
  area: string;
  address: string;
  note: string;
  subtotal: number;
  shipping_cost: number;
  total: number;
  distributor_name: string;
  distributor_phone: string;
  estimated_delivery: string | null;
  items: ApiOrderItem[];
  review: ApiReview | null;
  can_cancel: boolean;
  created_at: string;
  updated_at: string;
};

export type ApiBusinessDistributor = {
  id: number;
  business: number;
  distributor: number;
  distributor_name: string;
  distributor_city: string;
  distributor_phone: string;
  distributor_status: string;
  is_active: boolean;
  estimated_days: number;
  created_at: string;
};

export type ApiDistributor = {
  id: number;
  name: string;
  slug?: string;
  city: string;
  province: string;
  address?: string;
  phone: string;
  status: string;
  owner_username?: string;
  created_at?: string;
  updated_at?: string;
};

export type ApiProductInput = {
  business: number;
  name: string;
  sku?: string;
  category: string;
  unit: string;
  description?: string;
  image?: File | null;
  base_price: number;
  moq?: number;
  stock?: number;
  shipping_cost?: number;
  free_shipping_from?: number;
  delivery_days?: number;
  price_tiers?: ApiPriceTier[];
  valid_until?: string | null;
  active?: boolean;
};

export type ApiBusinessInput = {
  name?: string;
  type?: WholesaleBusinessType;
  status?: string;
  city?: string;
  service_cities?: string[];
  areas?: string[];
  description?: string;
  delivery_mode?: WholesaleDeliveryMode;
  phone?: string;
  owner_name?: string;
  contact_email?: string;
  registration_number?: string;
  national_id?: string;
  address?: string;
  website?: string;
  active?: boolean;
  owner_username?: string;
};

export type ApiOrderInput = {
  business: number;
  buyer_name: string;
  buyer_phone: string;
  city: string;
  area?: string;
  address: string;
  note?: string;
};

function query(params: Record<string, string | number | undefined | null>) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && String(value).trim() !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const isWholesaleLoggedIn = () => Boolean(getBackendAuthSession());

// ---- Public catalog ----

export const fetchPublicBusinesses = (params: { search?: string; city?: string } = {}) =>
  cafeApiGetAll<ApiBusiness>(`/marketplace/businesses/${query(params)}`);

export const fetchPublicBusiness = (id: number | string) =>
  cafeApiJson<ApiBusiness>(`/marketplace/businesses/${encodeURIComponent(String(id))}/`, {}, "دریافت اطلاعات فروشنده ناموفق بود.");

export const fetchPublicProducts = (params: { search?: string; category?: string; business?: number | string } = {}) =>
  cafeApiGetAll<ApiProduct>(`/marketplace/business-products/${query(params)}`);

export const fetchPublicProduct = (id: number | string) =>
  cafeApiJson<ApiProduct>(`/marketplace/business-products/${encodeURIComponent(String(id))}/`, {}, "دریافت اطلاعات محصول ناموفق بود.");

export const fetchPublicDistributors = () =>
  cafeApiGetAll<ApiDistributor>("/marketplace/distributors/");

// ---- Buyer cart, orders and reviews ----

export const fetchWholesaleCart = () =>
  cafeApiJson<ApiCart>("/marketplace/cart/", {}, "دریافت سبد خرید از سرور ناموفق بود.");

export const addWholesaleCartItem = (product: number, quantity: number) =>
  cafeApiMutation<ApiCart>("/marketplace/cart/items/", "POST", { product, quantity }, "افزودن کالا به سبد خرید ناموفق بود.");

export const updateWholesaleCartItem = (itemId: number, quantity: number) =>
  cafeApiMutation<ApiCart>(`/marketplace/cart/items/${itemId}/`, "PATCH", { quantity }, "تغییر تعداد کالا ناموفق بود.");

export const removeWholesaleCartItem = (itemId: number) =>
  cafeApiMutation<void>(`/marketplace/cart/items/${itemId}/`, "DELETE", undefined, "حذف کالا از سبد خرید ناموفق بود.");

export const createWholesaleOrder = (input: ApiOrderInput) =>
  cafeApiMutation<ApiOrder>("/marketplace/orders/", "POST", input, "ثبت سفارش عمده ناموفق بود.");

export const fetchWholesaleOrders = () =>
  cafeApiGetAll<ApiOrder>("/marketplace/orders/");

export const fetchWholesaleOrder = (id: number | string) =>
  cafeApiJson<ApiOrder>(`/marketplace/orders/${encodeURIComponent(String(id))}/`, {}, "دریافت سفارش ناموفق بود.");

export const cancelWholesaleOrder = (id: number | string) =>
  cafeApiMutation<ApiOrder>(`/marketplace/orders/${encodeURIComponent(String(id))}/cancel/`, "POST", {}, "لغو سفارش ناموفق بود.");

export const submitWholesaleReview = (orderId: number | string, rating: number, comment: string) =>
  cafeApiMutation<ApiReview>(`/marketplace/orders/${encodeURIComponent(String(orderId))}/review/`, "POST", { rating, comment }, "ثبت نظر ناموفق بود.");

// ---- Business owner panel ----

export const fetchMyBusinesses = () =>
  cafeApiGetAll<ApiBusiness>("/marketplace/business/me/");

export const updateMyBusiness = (id: number, input: ApiBusinessInput) =>
  cafeApiMutation<ApiBusiness>(`/marketplace/business/me/${id}/`, "PATCH", input, "ذخیره اطلاعات کسب‌وکار ناموفق بود.");

export const fetchMyProducts = (businessId?: number | string) =>
  cafeApiGetAll<ApiProduct>(`/marketplace/business/products/${query({ business: businessId })}`);

function productFormData(input: Partial<ApiProductInput>) {
  const form = new FormData();
  Object.entries(input).forEach(([key, value]) => {
    if (value === undefined) return;
    if (value instanceof File) { form.append(key, value, value.name || "product-image"); return; }
    if (key === "price_tiers") { form.append(key, JSON.stringify(value ?? [])); return; }
    form.append(key, value === null ? "" : String(value));
  });
  return form;
}

export const createMyProduct = (input: ApiProductInput) =>
  cafeApiJson<ApiProduct>("/marketplace/business/products/", { method: "POST", body: productFormData(input) }, "ثبت محصول ناموفق بود.");

export const updateMyProduct = (id: number, input: Partial<ApiProductInput>) =>
  cafeApiJson<ApiProduct>(`/marketplace/business/products/${id}/`, { method: "PATCH", body: productFormData(input) }, "ویرایش محصول ناموفق بود.");

export const deleteMyProduct = (id: number) =>
  cafeApiMutation<void>(`/marketplace/business/products/${id}/`, "DELETE", undefined, "حذف محصول ناموفق بود.");

export const fetchMyOrders = (businessId?: number | string) =>
  cafeApiGetAll<ApiOrder>(`/marketplace/business/orders/${query({ business: businessId })}`);

export const setMyOrderStatus = (orderId: number, status: string) =>
  cafeApiMutation<ApiOrder>(`/marketplace/business/orders/${orderId}/status/`, "POST", { status }, "تغییر وضعیت سفارش ناموفق بود.");

export const fetchMyDistributors = (businessId: number | string) =>
  cafeApiGetAll<ApiBusinessDistributor>(`/marketplace/business/distributors/${query({ business: businessId })}`);

export const attachMyDistributor = (businessId: number, distributorId: number, estimatedDays = 2) =>
  cafeApiMutation<ApiBusinessDistributor>("/marketplace/business/distributors/", "POST", { business: businessId, distributor: distributorId, estimated_days: estimatedDays }, "اتصال شرکت پخش ناموفق بود.");

export const removeMyDistributor = (linkId: number) =>
  cafeApiMutation<void>(`/marketplace/business/distributors/${linkId}/`, "DELETE", undefined, "حذف شرکت پخش ناموفق بود.");

// ---- Platform admin panel ----

export const adminFetchBusinesses = (params: { search?: string; status?: string } = {}) =>
  cafeApiGetAll<ApiBusiness>(`/admin/marketplace/businesses/${query(params)}`);

export const adminCreateBusiness = (input: ApiBusinessInput & { owner_username: string }) =>
  cafeApiMutation<ApiBusiness>("/admin/marketplace/businesses/", "POST", input, "ثبت کسب‌وکار ناموفق بود.");

export const adminUpdateBusiness = (id: number, input: ApiBusinessInput) =>
  cafeApiMutation<ApiBusiness>(`/admin/marketplace/businesses/${id}/`, "PATCH", input, "ویرایش کسب‌وکار ناموفق بود.");

export const adminFetchProducts = (params: { search?: string; category?: string; business?: number | string } = {}) =>
  cafeApiGetAll<ApiProduct>(`/admin/marketplace/products/${query(params)}`);

export const adminUpdateProduct = (id: number, input: Partial<ApiProductInput>) =>
  cafeApiJson<ApiProduct>(`/admin/marketplace/products/${id}/`, { method: "PATCH", body: productFormData(input) }, "ویرایش محصول ناموفق بود.");

export const adminFetchOrders = (params: { search?: string; status?: string; business?: number | string } = {}) =>
  cafeApiGetAll<ApiOrder>(`/admin/marketplace/orders/${query(params)}`);

export const adminOrderAction = (id: number, action: "cancel" | "restore") =>
  cafeApiMutation<ApiOrder>(`/admin/marketplace/orders/${id}/status/`, "POST", { action }, "تغییر وضعیت سفارش ناموفق بود.");

export const adminFetchReviews = (params: { search?: string; business?: number | string } = {}) =>
  cafeApiGetAll<ApiReview>(`/admin/marketplace/reviews/${query(params)}`);

export const adminFetchDistributors = () =>
  cafeApiGetAll<ApiDistributor>("/admin/marketplace/distributors/");

export const adminUpdateDistributor = (id: number, input: { status?: string }) =>
  cafeApiMutation<ApiDistributor>(`/admin/marketplace/distributors/${id}/`, "PATCH", input, "تغییر وضعیت شرکت پخش ناموفق بود.");
