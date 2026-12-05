export type CoffeeCartItem = {
  productId: string;
  slug: string;
  name: string;
  weightGrams: number;
  weightLabel: string;
  price: number;
  roastery: string;
  quantity: number;
};
export type CoffeeOrder = {
  id: string;
  createdAt: string;
  status: "registered" | "processing" | "shipped" | "delivered" | "cancelled";
  customer: { fullName: string; phone: string; email: string; city: string; address: string; postalCode: string; note: string };
  items: CoffeeCartItem[];
  subtotal: number;
  shipping: number;
  total: number;
  paymentMethod: "cash-on-delivery" | "online";
  accountId?: string;
  accountRole?: "buyer" | "cafe-owner";
  cafeSlug?: string;
  cafePriceProposalsCreated?: number;
};
const CART_KEY = "rinna-coffee-cart-v1";
const ORDERS_KEY = "rinna-coffee-orders-v1";
const WISHLIST_KEY = "rinna-coffee-wishlist-v1";
const emit = () => window.dispatchEvent(new CustomEvent("rinna:coffee-cart-updated"));
function read<T>(key: string, fallback: T): T {
  try { const raw = localStorage.getItem(key); return raw ? JSON.parse(raw) as T : fallback; }
  catch { return fallback; }
}
export function getCoffeeCart(): CoffeeCartItem[] { return read(CART_KEY, [] as CoffeeCartItem[]); }
export function saveCoffeeCart(items: CoffeeCartItem[]) { localStorage.setItem(CART_KEY, JSON.stringify(items)); emit(); }
export function getCoffeeCartCount() { return getCoffeeCart().reduce((sum, item) => sum + item.quantity, 0); }
export function addCoffeeToCart(item: Omit<CoffeeCartItem, "quantity">, quantity = 1) {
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
export function getCoffeeOrders(): CoffeeOrder[] { return read(ORDERS_KEY, [] as CoffeeOrder[]); }
export function getCoffeeOrder(id: string) { return getCoffeeOrders().find(order => order.id === id); }
export function saveCoffeeOrder(order: CoffeeOrder) {
  const orders = getCoffeeOrders();
  orders.unshift(order);
  localStorage.setItem(ORDERS_KEY, JSON.stringify(orders));
  clearCoffeeCart();
}

export type CoffeeWishlistItem = Omit<CoffeeCartItem,"quantity">;
export function getCoffeeWishlist():CoffeeWishlistItem[]{return read(WISHLIST_KEY,[] as CoffeeWishlistItem[]);}
export function isCoffeeWishlisted(productId:string){return getCoffeeWishlist().some(item=>item.productId===productId);}
export function toggleCoffeeWishlist(item:CoffeeWishlistItem){
  const current=getCoffeeWishlist();
  const exists=current.some(row=>row.productId===item.productId);
  const next=exists?current.filter(row=>row.productId!==item.productId):[item,...current];
  localStorage.setItem(WISHLIST_KEY,JSON.stringify(next));
  window.dispatchEvent(new CustomEvent("rinna:coffee-wishlist-updated"));
  return !exists;
}
export function removeCoffeeWishlistItem(productId:string){
  localStorage.setItem(WISHLIST_KEY,JSON.stringify(getCoffeeWishlist().filter(item=>item.productId!==productId)));
  window.dispatchEvent(new CustomEvent("rinna:coffee-wishlist-updated"));
}
