# Coffee Market — Cart & Orders API Contract

This document describes the backend contract expected by the RINNA Coffee Market frontend. The current frontend checkout is a local demo only; these endpoints are prepared in `src/services/coffeeMarketApi.ts` but are not yet wired into the checkout UI.

## Money and quantity rules

- The browser sends product IDs and quantities only. It must never be trusted for unit prices, discounts, shipping, tax, or totals.
- The API re-reads current product price, active status, stock and package weight before creating an order.
- Quantity is a positive integer. Reject zero, negative, fractional and unavailable quantities.
- Return money as a decimal string plus ISO currency code, e.g. `{ "amount": "890000", "currency": "IRR" }`.
- Keep the order's product name, package weight, roastery, unit price and line total as immutable order-item snapshots.
- A cart is a client-side convenience, not a reservation. Stock is validated again at order creation.

## Endpoints

### GET /api/v1/marketplace/coffee/products

List published coffee products. Existing filters should support package weight in grams (e.g. `weightGrams=750`) and pagination.

### POST /api/v1/marketplace/coffee/orders

Create a pending order from a guest or authenticated customer.

Request:
```json
{
  "items": [
    { "productId": "product-id", "quantity": 2 }
  ],
  "customer": {
    "fullName": "Customer Name",
    "phone": "09xxxxxxxxx",
    "email": "optional@example.com",
    "city": "Tehran",
    "address": "Full delivery address",
    "postalCode": "optional",
    "note": "optional"
  },
  "paymentMethod": "online"
}
```

Successful response: `201 Created`
```json
{
  "data": {
    "id": "order-id",
    "orderNumber": "RN-2026-000001",
    "status": "pending-payment",
    "items": [
      {
        "product": { "id": "product-id", "slug": "coffee-slug", "name": "Coffee name" },
        "quantity": 2,
        "unitPrice": { "amount": "890000", "currency": "IRR" },
        "lineTotal": { "amount": "1780000", "currency": "IRR" }
      }
    ],
    "subtotal": { "amount": "1780000", "currency": "IRR" },
    "shipping": { "amount": "0", "currency": "IRR" },
    "total": { "amount": "1780000", "currency": "IRR" },
    "customer": {
      "fullName": "Customer Name",
      "phone": "09xxxxxxxxx",
      "city": "Tehran",
      "address": "Full delivery address"
    },
    "createdAt": "2026-12-05T10:00:00.000Z"
  }
}
```

The example totals are illustrative only. The server must calculate actual amounts and shipping.

### GET /api/v1/marketplace/coffee/orders

Return the current customer's orders, or guest orders only through a secure, scoped guest-order token. Do not expose orders by phone number alone.

### GET /api/v1/marketplace/coffee/orders/:orderNumber

Return one order only when the requester is authorized (authenticated owner or scoped guest token).

## Order lifecycle

Suggested states:
- `pending-payment`: order created, payment not completed.
- `registered`: payment confirmed or an explicitly supported offline payment method accepted.
- `processing`: roastery fulfillment started.
- `shipped`: shipment handed to carrier.
- `delivered`: delivered to customer.
- `cancelled`: cancelled under the platform's policy.
- `payment-failed`: optional payment failure state.

Do not mark an online order as paid based on the browser redirect. Verify payment with the payment provider server-to-server.

## Multi-roastery fulfillment

An order may contain products from multiple roasteries. Preserve one customer-facing order number, but create fulfillment groups/sub-orders per roastery so each seller can prepare and ship only their own items. The API should return shipment/fulfillment status without changing the immutable customer order snapshot.

## Validation and security

- Validate product publication, roastery status, stock and quantity on the server.
- Recalculate all prices and totals server-side.
- Apply rate limits and request validation to order creation.
- Use an idempotency key to prevent duplicate orders on retries.
- Never store card data in RINNA; use the payment provider's hosted/secure flow.
- Protect order lookup with authentication or a high-entropy, scoped guest token.
- Return structured errors for unavailable product, insufficient stock, invalid address and payment setup errors.

## Frontend integration status

- Cart quantities and demo orders are stored in browser localStorage under versioned keys.
- The frontend has typed API methods for listing products, creating orders, and reading orders.
- The current checkout does not call these methods yet; connect them only after the backend endpoints, auth/guest-order access and payment flow are available.


## Account roles and checkout gate

The Coffee Market has a role-specific account gate before checkout:
- `buyer`: customer account for personal purchases and order history.
- `cafe-owner`: existing, active and identity-verified cafe owner account.
- Distributor and supplier roles are intentionally not offered inside Coffee Market checkout. They remain in the general RINNA registration flow.

The current frontend demo stores buyer accounts and sessions in localStorage. Buyer passwords are PBKDF2-hashed in the browser, but this is not production authentication. Replace it with backend registration, login, session rotation, password reset and server-side authorization before production.

Cafe owner login reuses the existing cafe onboarding account (`src/data/cafeOnboarding.ts`). Only active and identity-verified cafe owners may receive a Coffee Market cafe-owner session. The CafePortal writes that session after successful owner login so a cafe owner who is already signed in can proceed directly to checkout.

Recommended backend endpoints:
- `POST /api/v1/auth/register` with role `buyer`.
- `POST /api/v1/auth/login` with role-aware account lookup.
- `POST /api/v1/auth/logout`.
- `GET /api/v1/auth/session`.
- Cafe owner sessions must resolve an authorized `cafeId`; never trust a cafe identifier supplied by the browser.

## Cafe-owner purchase side effects

When the signed-in role is `cafe-owner`, the order must be attached to the authenticated cafe tenant. The frontend demo currently mirrors the purchase into the cafe's local workspace keys:
- `rinna-cafe:{slug}:orders` — cafe procurement orders.
- `rinna-cafe:{slug}:inventory` — purchased coffee quantities converted to kilograms.
- `rinna-cafe:{slug}:rinna-cafe-expenses` — a raw-material expense entry.
- `rinna-cafe:{slug}:coffee-market-price-history` — last purchased price by product.
- `rinna-cafe:{slug}:rinna-cafe-price-proposals` — review proposals when the same coffee's price differs from the previous purchase.

This localStorage bridge is only a frontend demonstration. The production backend must create the customer order, cafe procurement record, inventory receiving/stock ledger entry, expense journal entry and any price-review notification transactionally. Prefer receiving-based inventory updates (goods received) rather than treating an unfulfilled order as physical on-hand stock.

Price proposals are informational and must never silently change cafe menu selling prices. The cafe owner reviews or dismisses them in the cafe procurement orders page.

## Wishlist

Wishlist items are currently stored locally under `rinna-coffee-wishlist-v1`. Add backend endpoints for an authenticated user's wishlist before cross-device persistence is required.
