import { cafeApiGetAll, cafeApiMutation } from "./cafeApiClient";
import { currentCoffeeCartScope, type CoffeeOrderScope } from "./coffeeMarketServerCart";
import type { CoffeeWishlistItem } from "./coffeeMarketCart";

export const COFFEE_WISHLIST_EVENT = "rinna:coffee-wishlist-updated";
const WISHLIST_KEY = "rinna-coffee-wishlist-v1";

export type BackendWishlistVariant = {
  id: number;
  package_size: string;
  weight_grams: number;
  price: string | number;
  stock_quantity: number;
};

export type BackendWishlistItem = {
  id: number;
  product: {
    id: number;
    name: string;
    roastery: { id: number; name: string; slug: string; city: string };
    variant: BackendWishlistVariant | null;
  };
  created_at: string;
};

export const isServerWishlistProductId = (productId: string) => /^\d+$/.test(productId);

const wishlistBase = (scope: CoffeeOrderScope) =>
  scope.kind === "cafe"
    ? `/cafe/${encodeURIComponent(scope.cafeSlug)}/roastery-wishlist/`
    : "/market/wishlist/";

export function mapBackendWishlistItem(row: BackendWishlistItem): CoffeeWishlistItem | null {
  const variant = row.product.variant;
  if (!variant) return null;
  return {
    productId: String(row.product.id),
    slug: `p-${row.product.id}`,
    name: row.product.name,
    weightGrams: Number(variant.weight_grams) || 0,
    weightLabel: variant.package_size,
    price: Math.round(Number(variant.price) || 0),
    roastery: row.product.roastery.name,
    variantId: variant.id,
    roasteryId: String(row.product.roastery.id)
  };
}

function readLocalWishlist(): CoffeeWishlistItem[] {
  try {
    const raw = localStorage.getItem(WISHLIST_KEY);
    const value = raw ? JSON.parse(raw) : [];
    return Array.isArray(value) ? value as CoffeeWishlistItem[] : [];
  } catch {
    return [];
  }
}

/** Replaces the cached list and notifies every wishlist component on the page. */
export function writeWishlistCache(items: CoffeeWishlistItem[]) {
  try {
    localStorage.setItem(WISHLIST_KEY, JSON.stringify(items));
    window.dispatchEvent(new CustomEvent(COFFEE_WISHLIST_EVENT));
  } catch {
    /* storage unavailable */
  }
}

export async function fetchWishlist(scope: CoffeeOrderScope): Promise<BackendWishlistItem[]> {
  return cafeApiGetAll<BackendWishlistItem>(wishlistBase(scope));
}

export async function addWishlistProduct(scope: CoffeeOrderScope, productId: number): Promise<BackendWishlistItem> {
  return cafeApiMutation<BackendWishlistItem>(
    wishlistBase(scope),
    "POST",
    { roastery_product: productId },
    "افزودن به علاقه‌مندی‌ها ناموفق بود."
  );
}

export async function removeWishlistProduct(scope: CoffeeOrderScope, productId: number): Promise<void> {
  await cafeApiMutation<void>(
    `${wishlistBase(scope)}${productId}/`,
    "DELETE",
    undefined,
    "حذف از علاقه‌مندی‌ها ناموفق بود."
  );
}

let syncInFlight: Promise<void> | null = null;
let mutationVersion = 0;

/** Called before a server change so an older list request cannot overwrite it. */
export function noteWishlistMutation() {
  mutationVersion += 1;
}

/**
 * Signed-in buyers and cafe owners keep their wishlist on the server.
 * Demo catalog items (non-numeric ids) stay in the local browser list.
 */
export function syncCoffeeWishlistFromServer(): Promise<void> {
  const scope = currentCoffeeCartScope();
  if (!scope) return Promise.resolve();
  if (syncInFlight) return syncInFlight;
  const version = mutationVersion;
  syncInFlight = (async () => {
    try {
      const rows = await fetchWishlist(scope);
      if (version !== mutationVersion) {
        // A change happened while loading: fetch the fresh list instead of the stale one.
        syncInFlight = null;
        await syncCoffeeWishlistFromServer();
        return;
      }
      const serverItems = rows
        .map(mapBackendWishlistItem)
        .filter((item): item is CoffeeWishlistItem => Boolean(item));
      const demoItems = readLocalWishlist().filter(item => !isServerWishlistProductId(item.productId));
      writeWishlistCache([...serverItems, ...demoItems]);
    } catch {
      /* keep the cached list when the server cannot be reached */
    } finally {
      syncInFlight = null;
    }
  })();
  return syncInFlight;
}
