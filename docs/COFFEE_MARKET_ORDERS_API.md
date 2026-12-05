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
