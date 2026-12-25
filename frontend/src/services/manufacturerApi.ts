import { createApi } from "@reduxjs/toolkit/query/react";
import type { BaseQueryFn, FetchArgs, FetchBaseQueryError } from "@reduxjs/toolkit/query";
import { cafeApiFetch } from "./cafeApiClient";

/**
 * Manufacturer API client.
 * Routes follow the contract documented in docs/manufacturer-api.md and are
 * implemented by backend/apps/manufacturers.
 * Keep UI components dependent on these types, not raw response shapes.
 */

export type ApiStatus = "active" | "inactive" | "needs_review";
export type PriceListStatus = "scheduled" | "active" | "archived";

export interface ManufacturerIdentity {
  id: number;
  name: string;
  city: string;
  province: string;
}

export interface ManufacturerOverview {
  manufacturer: ManufacturerIdentity | null;
  is_owner: boolean;
  active_distributors: number;
  approved_distributors: number;
  orders_today: number;
  active_products: number;
  products_needing_review: number;
  covered_regions: number;
  uncovered_regions: number;
  on_time_delivery_rate: number;
  on_time_delivery_change: number;
}

export interface CatalogProduct {
  id: number;
  name: string;
  barcode: string;
  category: string;
  packaging: string;
  base_price: number;
  currency: "IRR" | "IRT";
  status: ApiStatus;
  updated_at: string;
}

export interface CreateCatalogProductRequest {
  name: string;
  barcode: string;
  category_id: number;
  packaging: string;
  base_price?: number;
  status?: ApiStatus;
}

export type UpdateCatalogProductRequest = Partial<CreateCatalogProductRequest>;

export interface ManufacturerCategory {
  id: number;
  name: string;
}

export interface PriceList {
  id: number;
  version: number;
  status: PriceListStatus;
  effective_from: string;
  effective_until: string | null;
  product_count: number;
  published_at: string | null;
}

export interface PublishPriceListRequest {
  effective_from: string;
  effective_until?: string | null;
  product_ids?: number[];
}

export interface Distributor {
  /** ManufacturerDistributor link id; used by DELETE /manufacturer/distributors/<id>/. */
  id: number;
  /** commerce.Distributor id; used as target_id when creating invitations. */
  distributor_id: number;
  name: string;
  covered_areas: string[];
  monthly_orders: number;
  on_time_delivery_rate: number;
  status: ApiStatus;
}

export interface MarketplaceDistributor {
  id: number;
  name: string;
  city: string;
  province: string;
  phone: string;
  status: string;
}

export interface AddDistributorRequest {
  distributor_id: number;
}

export interface DeliveryRegion {
  id: number;
  name: string;
  city: string;
  province: string;
  distributors: Array<{
    id: number;
    name: string;
  }>;
  has_coverage: boolean;
}

export interface ListResponse<T> {
  results: T[];
  count: number;
  next: string | null;
  previous: string | null;
}

export interface ListQuery {
  search?: string;
  page?: number;
  page_size?: number;
  status?: ApiStatus;
}

type QueryArgs = string | FetchArgs;

// بک‌اند هر اپ را در ریشه سوار می‌کند و cafeApiFetch نشانی را می‌سازد، JWT را می‌فرستد
// و در صورت ۴۰۱ توکن دسترسی را با refresh تازه می‌کند و درخواست را دوباره می‌فرستد.
function buildPath(args: QueryArgs): string {
  if (typeof args === "string") return args;
  if (!args.params) return args.url;
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(args.params as Record<string, unknown>)) {
    if (value === undefined || value === null) continue;
    if (Array.isArray(value)) value.forEach((item) => query.append(key, String(item)));
    else query.append(key, String(value));
  }
  const text = query.toString();
  if (!text) return args.url;
  return `${args.url}${args.url.includes("?") ? "&" : "?"}${text}`;
}

async function readResponseBody(response: Response): Promise<unknown> {
  if (response.status === 204) return undefined;
  const text = await response.text();
  if (!text) return undefined;
  if ((response.headers.get("content-type") || "").includes("json")) {
    try {
      return JSON.parse(text);
    } catch {
      return text;
    }
  }
  return text;
}

const cafeBaseQuery: BaseQueryFn<QueryArgs, unknown, FetchBaseQueryError> = async (args) => {
  const request: FetchArgs = typeof args === "string" ? { url: args } : args;
  const headers = new Headers(request.headers as HeadersInit | undefined);
  let body: BodyInit | undefined;
  if (request.body !== undefined && request.body !== null) {
    if (
      typeof request.body === "string" ||
      request.body instanceof FormData ||
      request.body instanceof Blob ||
      request.body instanceof URLSearchParams
    ) {
      body = request.body as BodyInit;
    } else {
      if (!headers.has("Content-Type")) headers.set("Content-Type", "application/json");
      body = JSON.stringify(request.body);
    }
  }
  try {
    const response = await cafeApiFetch(buildPath(args), {
      method: request.method ?? "GET",
      headers,
      body,
    });
    const data = await readResponseBody(response);
    if (!response.ok) {
      return {
        error: { status: response.status, data: data ?? response.statusText } as FetchBaseQueryError,
      };
    }
    return { data };
  } catch (error) {
    return {
      error: {
        status: "FETCH_ERROR",
        error: error instanceof Error ? error.message : String(error),
      },
    };
  }
};

export const manufacturerApi = createApi({
  reducerPath: "manufacturerApi",
  baseQuery: cafeBaseQuery,
  tagTypes: ["ManufacturerOverview", "CatalogProduct", "PriceList", "Distributor", "DeliveryRegion"],
  endpoints: (builder) => ({
    getManufacturerOverview: builder.query<ManufacturerOverview, void>({
      query: () => "/manufacturer/dashboard/",
      providesTags: ["ManufacturerOverview"],
    }),
    getCatalogProducts: builder.query<ListResponse<CatalogProduct>, ListQuery | void>({
      query: (params) => ({ url: "/manufacturer/catalog/products/", params: params || undefined }),
      providesTags: (result) =>
        result
          ? [...result.results.map(({ id }) => ({ type: "CatalogProduct" as const, id })), "CatalogProduct"]
          : ["CatalogProduct"],
    }),
    createCatalogProduct: builder.mutation<CatalogProduct, CreateCatalogProductRequest>({
      query: (body) => ({ url: "/manufacturer/catalog/products/", method: "POST", body }),
      invalidatesTags: ["CatalogProduct", "ManufacturerOverview"],
    }),
    updateCatalogProduct: builder.mutation<
      CatalogProduct,
      { id: number; body: UpdateCatalogProductRequest }
    >({
      query: ({ id, body }) => ({
        url: `/manufacturer/catalog/products/${id}/`,
        method: "PATCH",
        body,
      }),
      invalidatesTags: ["CatalogProduct", "ManufacturerOverview"],
    }),
    getCategories: builder.query<ManufacturerCategory[], void>({
      query: () => "/manufacturer/catalog/categories/",
      providesTags: ["CatalogProduct"],
    }),
    getPriceLists: builder.query<ListResponse<PriceList>, ListQuery | void>({
      query: (params) => ({ url: "/manufacturer/prices/", params: params || undefined }),
      providesTags: ["PriceList"],
    }),
    publishPriceList: builder.mutation<PriceList, PublishPriceListRequest>({
      query: (body) => ({ url: "/manufacturer/prices/publish/", method: "POST", body }),
      invalidatesTags: ["PriceList", "CatalogProduct", "ManufacturerOverview"],
    }),
    getDistributors: builder.query<ListResponse<Distributor>, ListQuery | void>({
      query: (params) => ({ url: "/manufacturer/distributors/", params: params || undefined }),
      providesTags: ["Distributor"],
    }),
    addDistributor: builder.mutation<Distributor, AddDistributorRequest>({
      query: (body) => ({ url: "/manufacturer/distributors/", method: "POST", body }),
      invalidatesTags: ["Distributor", "DeliveryRegion", "ManufacturerOverview"],
    }),
    removeDistributor: builder.mutation<void, number>({
      query: (id) => ({ url: `/manufacturer/distributors/${id}/`, method: "DELETE" }),
      invalidatesTags: ["Distributor", "DeliveryRegion", "ManufacturerOverview"],
    }),
    // /marketplace/distributors/ is a public catalog endpoint and returns a raw array (not paginated).
    getAvailableDistributors: builder.query<MarketplaceDistributor[], void>({
      query: () => "/marketplace/distributors/",
      providesTags: ["Distributor"],
    }),
    getDeliveryRegions: builder.query<ListResponse<DeliveryRegion>, ListQuery | void>({
      query: (params) => ({ url: "/manufacturer/regions/", params: params || undefined }),
      providesTags: ["DeliveryRegion", "Distributor"],
    }),
  }),
});

export const {
  useGetManufacturerOverviewQuery,
  useGetCatalogProductsQuery,
  useCreateCatalogProductMutation,
  useUpdateCatalogProductMutation,
  useGetCategoriesQuery,
  useGetPriceListsQuery,
  usePublishPriceListMutation,
  useGetDistributorsQuery,
  useAddDistributorMutation,
  useRemoveDistributorMutation,
  useGetAvailableDistributorsQuery,
  useGetDeliveryRegionsQuery,
} = manufacturerApi;
