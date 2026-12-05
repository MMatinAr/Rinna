export type CoffeeKind = "blend" | "single-origin";
export type CoffeeStockStatus = "in-stock" | "preorder" | "out-of-stock";
export type Money = { amount: string; currency: "IRR" | "EUR" | string };
export type CursorPage = { nextCursor: string | null; hasMore: boolean; total?: number };

export interface CoffeeProductDto {
  id: string;
  slug: string;
  name: string;
  shortDescription: string;
  description: string;
  kind: CoffeeKind;
  composition: { arabicaPercent: number; robustaPercent: number };
  origins: Array<{ country: string; region?: string; farm?: string }>;
  process: string;
  roastLevel: "light" | "medium" | "medium-dark" | "dark";
  tastingNotes: string[];
  package: { netWeightGrams: number; label: string };
  price: Money;
  stockStatus: CoffeeStockStatus;
  roastery: { id: string; slug: string; name: string; city: string; verified: boolean };
  rating?: { average: number; count: number };
  media: Array<{ url: string; alt: string; width?: number; height?: number }>;
  publishedAt: string;
  updatedAt: string;
}
export interface RoasteryDto {
  id: string;
  slug: string;
  name: string;
  description: string;
  city: string;
  foundedYear?: number;
  verified: boolean;
  logoUrl?: string;
  coverUrl?: string;
  specialties: string[];
  productCount: number;
  rating?: { average: number; count: number };
}
export interface CoffeeArticleDto {
  id: string;
  slug: string;
  title: string;
  excerpt: string;
  body: Array<{ type: "paragraph" | "heading" | "list"; text?: string; items?: string[] }>;
  category: { id: string; slug: string; name: string };
  coverImage?: { url: string; alt: string };
  author: { name: string; slug?: string };
  publishedAt: string;
  updatedAt: string;
  readingMinutes: number;
  seo: { title: string; description: string; canonicalUrl?: string; noIndex?: boolean };
}
export interface CoffeeProductFilters {
  q?: string;
  kind?: CoffeeKind;
  arabicaMin?: number;
  arabicaMax?: number;
  robustaMin?: number;
  robustaMax?: number;
  originCountry?: string;
  process?: string;
  roastLevel?: string;
  roasterySlug?: string;
  minPrice?: string;
  maxPrice?: string;
  sort?: "featured" | "price-asc" | "price-desc" | "rating" | "newest";
  cursor?: string;
  limit?: number;
}
export interface ApiList<T> { data: T[]; page: CursorPage }

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/+$/, "");
async function request<T>(path: string): Promise<T> {
  const response = await fetch(API_BASE + path, { headers: { Accept: "application/json" }, credentials: "include" });
  if (!response.ok) {
    let message = "Coffee market request failed";
    try { const body = await response.json(); message = body?.error?.message || message; } catch { /* use safe fallback */ }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}
function queryString(values: Record<string, string | number | undefined>): string {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => { if (value !== undefined && value !== "") params.set(key, String(value)); });
  const result = params.toString();
  return result ? "?" + result : "";
}
export const coffeeMarketApi = {
  listProducts(filters: CoffeeProductFilters = {}) {
    return request<ApiList<CoffeeProductDto>>("/marketplace/coffee/products" + queryString(filters as Record<string, string | number | undefined>));
  },
  getProduct(slug: string) {
    return request<{ data: CoffeeProductDto }>("/marketplace/coffee/products/" + encodeURIComponent(slug));
  },
  listRoasteries(params: { q?: string; city?: string; cursor?: string; limit?: number } = {}) {
    return request<ApiList<RoasteryDto>>("/marketplace/coffee/roasteries" + queryString(params as Record<string, string | number | undefined>));
  },
  getRoastery(slug: string) {
    return request<{ data: RoasteryDto }>("/marketplace/coffee/roasteries/" + encodeURIComponent(slug));
  },
  listArticles(params: { category?: string; q?: string; cursor?: string; limit?: number } = {}) {
    return request<ApiList<CoffeeArticleDto>>("/content/coffee/articles" + queryString(params as Record<string, string | number | undefined>));
  },
  getArticle(slug: string) {
    return request<{ data: CoffeeArticleDto }>("/content/coffee/articles/" + encodeURIComponent(slug));
  }
};
