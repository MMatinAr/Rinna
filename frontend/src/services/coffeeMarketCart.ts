import { addCartItem, currentCoffeeCartScope, COFFEE_CART_EVENT } from "./coffeeMarketServerCart";
import {
  addWishlistProduct,
  isServerWishlistProductId,
  mapBackendWishlistItem,
  noteWishlistMutation,
  removeWishlistProduct,
  writeWishlistCache
} from "./coffeeMarketServerWishlist";

export type CoffeeCartItem = {
  productId: string;
  slug: string;
  name: string;
  weightGrams: number;
  weightLabel: string;
  price: number;
  roastery: string;
  quantity: number;
  /** Server ids; set for products loaded from the RINNA backend. */
  variantId?: number;
  roasteryId?: string;
  backendItemId?: number;
  cartId?: number;
};
export type CoffeeOrder = {
  id: string;
  orderNumber?: string;
  createdAt: string;
  status: "registered" | "processing" | "shipped" | "delivered" | "cancelled";
  customer: { fullName: string; phone: string; email: string; city: string; address: string; postalCode: string; note: string };
  province?: string;
  shippingMethodName?: string;
  shippingMethodType?: string;
  paymentStatus?: "unpaid" | "paid" | "refunded" | string;
  server?: boolean;
  items: CoffeeCartItem[];
  subtotal: number;
  shipping: number;
  total: number;
  paymentMethod?: "cash-on-delivery" | "online";
  accountId?: string;
  accountRole?: "buyer" | "cafe-owner";
  cafeSlug?: string;
  cafePriceProposalsCreated?: number;
};
const CART_KEY = "rinna-coffee-cart-v1";
const ORDERS_KEY = "rinna-coffee-orders-v1";
const WISHLIST_KEY = "rinna-coffee-wishlist-v1";
const emit = () => window.dispatchEvent(new CustomEvent(COFFEE_CART_EVENT));
function read<T>(key: string, fallback: T): T {
  try { const raw = localStorage.getItem(key); return raw ? JSON.parse(raw) as T : fallback; }
  catch { return fallback; }
}
export function getCoffeeCart(): CoffeeCartItem[] { return read(CART_KEY, [] as CoffeeCartItem[]); }
export function saveCoffeeCart(items: CoffeeCartItem[]) { localStorage.setItem(CART_KEY, JSON.stringify(items)); emit(); }
export function getCoffeeCartCount() { return getCoffeeCart().reduce((sum, item) => sum + item.quantity, 0); }
/**
 * Signed-in buyers add to the server cart; guests keep the local browser cart.
 * The returned promise rejects with a readable Persian message when the server refuses.
 */
export async function addCoffeeToCart(item: Omit<CoffeeCartItem, "quantity">, quantity = 1): Promise<void> {
  const scope = currentCoffeeCartScope();
  if (scope) {
    if (!item.variantId) throw new Error("این محصول هنوز در سرور منتشر نشده و قابل افزودن به سبد خرید نیست.");
    await addCartItem(scope, item.variantId, quantity);
    emit();
    return;
  }
  const cart = getCoffeeCart();
  const existing = cart.find(row => row.productId === item.productId);
  if (existing) existing.quantity += quantity;
  else cart.push({ ...item, quantity });
  saveCoffeeCart(cart);
}
export function updateCoffeeCartQuantity(productId: string, quantity: number) {
  const cart = getCoffeeCart().map(item => item.productId === productId ? { ...item, quantity: Math.max(1, Math.floor(quantity)) } : item);
  saveCoffeeCart(cart);
}
export function removeCoffeeCartItem(productId: string) { saveCoffeeCart(getCoffeeCart().filter(item => item.productId !== productId)); }
export function clearCoffeeCart() { saveCoffeeCart([]); }
/**
 * Moves the guest browser cart into the signed-in server cart after login so
 * the items chosen before signing in stay in the cart. Items that have no
 * server variant stay in the browser cart for later.
 */
export async function mergeGuestCartIntoServerCart(): Promise<void> {
  const scope = currentCoffeeCartScope();
  if (!scope) return;
  const guestItems = getCoffeeCart();
  if (!guestItems.length) return;
  const remaining: CoffeeCartItem[] = [];
  let moved = 0;
  for (const item of guestItems) {
    if (!item.variantId) { remaining.push(item); continue; }
    try {
      await addCartItem(scope, item.variantId, item.quantity);
      moved += 1;
    } catch {
      remaining.push(item);
    }
  }
  if (moved) {
    saveCoffeeCart(remaining);
    emit();
  }
}
export function getCoffeeOrders(): CoffeeOrder[] { return read(ORDERS_KEY, [] as CoffeeOrder[]); }
export function getCoffeeOrder(id: string) { return getCoffeeOrders().find(order => order.id === id); }
export function saveCoffeeOrder(order: CoffeeOrder) {
  const orders = getCoffeeOrders();
  orders.unshift(order);
  localStorage.setItem(ORDERS_KEY, JSON.stringify(orders));
  clearCoffeeCart();
}

export type CoffeeWishlistItem = Omit<CoffeeCartItem, "quantity">;
export function getCoffeeWishlist(): CoffeeWishlistItem[] { return read(WISHLIST_KEY, [] as CoffeeWishlistItem[]); }
export function isCoffeeWishlisted(productId: string) { return getCoffeeWishlist().some(item => item.productId === productId); }
/**
 * Signed-in buyers save catalog products on the server; guests and showcase
 * products keep the local browser list. Resolves to the new saved state.
 */
export async function toggleCoffeeWishlist(item: CoffeeWishlistItem): Promise<boolean> {
  const scope = currentCoffeeCartScope();
  const current = getCoffeeWishlist();
  const exists = current.some(row => row.productId === item.productId);
  if (scope && isServerWishlistProductId(item.productId)) {
    noteWishlistMutation();
    if (!exists) {
      const saved = mapBackendWishlistItem(await addWishlistProduct(scope, Number(item.productId)));
      if (saved) {
        writeWishlistCache([saved, ...current.filter(row => row.productId !== item.productId)]);
        return true;
      }
    } else {
      await removeWishlistProduct(scope, Number(item.productId));
    }
  }
  const next = exists ? current.filter(row => row.productId !== item.productId) : [item, ...current];
  writeWishlistCache(next);
  return !exists;
}
export async function removeCoffeeWishlistItem(productId: string): Promise<void> {
  const scope = currentCoffeeCartScope();
  if (scope && isServerWishlistProductId(productId)) {
    noteWishlistMutation();
    await removeWishlistProduct(scope, Number(productId));
  }
  writeWishlistCache(getCoffeeWishlist().filter(item => item.productId !== productId));
}
