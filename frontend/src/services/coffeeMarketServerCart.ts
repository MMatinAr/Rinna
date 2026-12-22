import { useCallback, useEffect, useState } from "react";
import { cafeApiGetAll, cafeApiJson, cafeApiMutation } from "./cafeApiClient";
import { getCoffeeAuthSession } from "./coffeeMarketIdentity";
import type { CoffeeCartItem, CoffeeOrder } from "./coffeeMarketCart";

export const COFFEE_CART_EVENT = "rinna:coffee-cart-updated";

export type CoffeeOrderScope = { kind: "buyer" } | { kind: "cafe"; cafeSlug: string };

/** Chooses the buyer or cafe order endpoints based on the signed-in coffee account. */
export function currentCoffeeCartScope(): CoffeeOrderScope | null {
  const session = getCoffeeAuthSession();
  if (!session) return null;
  if (session.role === "cafe-owner" && session.cafeSlug) return { kind: "cafe", cafeSlug: session.cafeSlug };
  return { kind: "buyer" };
}

const cartBase = (scope: CoffeeOrderScope) =>
  scope.kind === "cafe" ? `/cafe/${encodeURIComponent(scope.cafeSlug)}/roastery-cart/` : "/market/cart/";
const orderBase = (scope: CoffeeOrderScope) =>
  scope.kind === "cafe" ? `/cafe/${encodeURIComponent(scope.cafeSlug)}/roastery-orders/` : "/market/orders/";

export type BackendCartVariant = {
  id: number;
  product_name: string;
  package_size: string;
  price: string | number;
  stock_quantity: number;
};
export type BackendCartItem = {
  id: number;
  variant: BackendCartVariant;
  quantity: number;
  unit_price: string | number;
  line_total: string | number;
};
export type BackendCart = {
  id: number;
  roastery: { id: number; name: string; slug: string; city: string };
  status: string;
  items: BackendCartItem[];
  subtotal: string | number;
  created_at: string;
  updated_at: string;
};

export type BackendShippingMethod = {
  id: number;
  name: string;
  method_type: string;
  description: string;
  shipping_cost: string | number;
  estimated_delivery: string;
};

export type BackendOrderStatus = "registered" | "processing" | "shipped" | "delivered" | "cancelled";
export type BackendOrderItem = {
  id: number;
  roastery_product_variant: number;
  product_name: string;
  package_size: string;
  unit_price: string | number;
  quantity: number;
  total_price: string | number;
};
export type BackendOrder = {
  id: number;
  order_number: string;
  roastery: { id: number; name: string; slug: string; city: string };
  order_status: BackendOrderStatus;
  payment_status: string;
  payment_method: string;
  shipping_method: number;
  shipping_method_name: string;
  shipping_method_type: string;
  shipping_cost: string | number;
  recipient_name: string;
  recipient_phone: string;
  province: string;
  city: string;
  postal_code: string;
  delivery_address: string;
  notes: string;
  subtotal: string | number;
  total_price: string | number;
  items: BackendOrderItem[];
  created_at: string;
  updated_at: string;
};

export type BackendOrderPayload = {
  cart: number;
  shipping_method: number;
  recipient_name: string;
  recipient_phone: string;
  province: string;
  city: string;
  postal_code: string;
  delivery_address: string;
  notes: string;
  payment_method?: "cash-on-delivery" | "online";
};

export async function fetchCart(scope: CoffeeOrderScope): Promise<BackendCart[]> {
  return cafeApiGetAll<BackendCart>(cartBase(scope));
}

export async function addCartItem(scope: CoffeeOrderScope, variantId: number, quantity: number): Promise<BackendCart> {
  return cafeApiMutation<BackendCart>(
    `${cartBase(scope)}items/`,
    "POST",
    { roastery_product_variant: variantId, quantity },
    "افزودن به سبد خرید در سرور ناموفق بود."
  );
}

export async function updateCartItem(scope: CoffeeOrderScope, itemId: number, quantity: number): Promise<BackendCart> {
  return cafeApiMutation<BackendCart>(
    `${cartBase(scope)}items/${itemId}/`,
    "PATCH",
    { quantity },
    "تغییر تعداد در سبد خرید ناموفق بود."
  );
}

export async function removeCartItem(scope: CoffeeOrderScope, itemId: number): Promise<void> {
  await cafeApiMutation<void>(`${cartBase(scope)}items/${itemId}/`, "DELETE", undefined, "حذف از سبد خرید ناموفق بود.");
}

export async function fetchShippingMethods(roasteryId: string | number): Promise<BackendShippingMethod[]> {
  return cafeApiGetAll<BackendShippingMethod>(
    `/market/roastery-shipping-methods/?roastery=${encodeURIComponent(String(roasteryId))}`
  );
}

export async function createOrder(scope: CoffeeOrderScope, payload: BackendOrderPayload): Promise<BackendOrder> {
  return cafeApiMutation<BackendOrder>(
    orderBase(scope),
    "POST",
    payload,
    "ثبت سفارش در سرور ناموفق بود."
  );
}

export async function fetchOrders(scope: CoffeeOrderScope): Promise<BackendOrder[]> {
  return cafeApiGetAll<BackendOrder>(orderBase(scope));
}

export async function fetchOrder(scope: CoffeeOrderScope, id: string | number): Promise<BackendOrder> {
  return cafeApiJson<BackendOrder>(`${orderBase(scope)}${id}/`, {}, "دریافت سفارش ناموفق بود.");
}

export async function cancelBackendOrder(scope: CoffeeOrderScope, id: string | number): Promise<BackendOrder> {
  return cafeApiMutation<BackendOrder>(
    `${orderBase(scope)}${id}/cancel/`,
    "POST",
    {},
    "لغو سفارش ناموفق بود."
  );
}

/** Converts the server's per-roastery carts into the flat list the cart UI renders. */
export function mapBackendCartItems(carts: BackendCart[]): CoffeeCartItem[] {
  return carts.flatMap(cart =>
    cart.items.map(item => ({
      productId: `v-${item.variant.id}`,
      slug: "",
      name: item.variant.product_name,
      weightGrams: 0,
      weightLabel: item.variant.package_size,
      price: Number(item.unit_price),
      roastery: cart.roastery.name,
      quantity: item.quantity,
      variantId: item.variant.id,
      roasteryId: String(cart.roastery.id),
      backendItemId: item.id,
      cartId: cart.id
    }))
  );
}

export function mapBackendOrder(order: BackendOrder): CoffeeOrder {
  return {
    id: String(order.id),
    orderNumber: order.order_number,
    createdAt: order.created_at,
    status: order.order_status,
    customer: {
      fullName: order.recipient_name,
      phone: order.recipient_phone,
      email: "",
      city: order.city,
      address: order.delivery_address,
      postalCode: order.postal_code,
      note: order.notes
    },
    province: order.province,
    shippingMethodName: order.shipping_method_name,
    shippingMethodType: order.shipping_method_type,
    paymentStatus: order.payment_status,
    paymentMethod: order.payment_method === "online" ? "online" : "cash-on-delivery",
    items: order.items.map(item => ({
      productId: `v-${item.roastery_product_variant}`,
      slug: "",
      name: item.product_name,
      weightGrams: 0,
      weightLabel: item.package_size,
      price: Number(item.unit_price),
      roastery: order.roastery.name,
      quantity: item.quantity,
      variantId: item.roastery_product_variant
    })),
    subtotal: Number(order.subtotal),
    shipping: Number(order.shipping_cost),
    total: Number(order.total_price),
    server: true
  };
}

export type ServerCartState = {
  carts: BackendCart[];
  items: CoffeeCartItem[];
  loading: boolean;
  error: string;
  refresh: () => Promise<void>;
};

/** Reads the active carts from the server while the user is signed in. */
export function useServerCart(enabled: boolean): ServerCartState {
  const [carts, setCarts] = useState<BackendCart[]>([]);
  const [loading, setLoading] = useState(enabled);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    const scope = currentCoffeeCartScope();
    if (!enabled || !scope) return;
    setLoading(true);
    try {
      setCarts(await fetchCart(scope));
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "دریافت سبد خرید از سرور ناموفق بود.");
    } finally {
      setLoading(false);
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled) return;
    void refresh();
    const onUpdate = () => { void refresh(); };
    window.addEventListener(COFFEE_CART_EVENT, onUpdate);
    return () => window.removeEventListener(COFFEE_CART_EVENT, onUpdate);
  }, [enabled, refresh]);

  return { carts, items: mapBackendCartItems(carts), loading, error, refresh };
}
