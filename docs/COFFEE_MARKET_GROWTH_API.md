# Coffee Market — Growth Phase API Contract

This document defines the backend contract required to turn the Phase 2 and Phase 3 Coffee Market experiences from frontend previews into production features.

## Current frontend status

The frontend branch includes the UX and interaction scaffolding for:
- Coffee Finder: deterministic matching against the current catalogue.
- Product comparison: up to four products, with client-side persistence.
- Product reviews: sample cards and local-only draft submissions.
- Similar products: related by coffee type and tasting-note overlap.
- Personalized shelf: based on locally stored wishlist and recently viewed products.
- Mobile navigation: responsive drawer with marketplace destinations.
- Roastery studio: preview of overview, catalogue, orders, and profile areas.
- Wholesale: client-side quote estimate with example discount tiers.
- Subscriptions: local draft configuration only.
- Loyalty: sample points and tier progression stored in the browser.

**None of the above local/demo states are authoritative.** The frontend must switch to API data before any public launch. No review is currently purchase-verified, no wholesale quote is binding, no subscription payment is active, and demo loyalty points have no cash value.

## API conventions

Base URL: `/api/v1`

- JSON responses use `{ "data": ... }`; collection responses use `{ "data": [...], "page": { "nextCursor": null, "hasMore": false } }`.
- Money is represented as a decimal string plus ISO currency, never a floating-point number.
- All writes require authenticated sessions, CSRF protection where cookie sessions are used, validation, rate limits, and audit events.
- Authorization is role- and resource-scoped. A roastery may only manage its own catalogue, orders, and profile.
- The backend, not the browser, calculates prices, discounts, shipping, loyalty points, stock, and subscription charges.

## Phase 2 — buying experience

### Recommendations
- `GET /marketplace/coffee/recommendations?context=home&limit=6`
- Optional `productId` or signed-in customer context can be used to produce product-specific recommendations.
- Return `{ product, reason, score? }`; never expose private customer attributes.

### Reviews
- `GET /marketplace/coffee/products/{productId}/reviews?cursor=&limit=20`
- `POST /marketplace/coffee/products/{productId}/reviews`
- Request: `{ "rating": 1, "title": "...", "body": "..." }`
- Only authenticated customers may submit. The backend determines `verifiedPurchase` by checking a delivered order line for that customer and product.
- New reviews should enter moderation status `pending`; only `published` reviews contribute to public average ratings.
- Enforce one review per eligible order line or define an explicit edit policy; add spam/rate-limit controls.

### Comparison
No write endpoint is required. Product comparison uses the canonical product DTO. The backend should ensure all compared values use the same units and currency; include package weight and normalized price per 100g.

### Coffee Finder
No write endpoint is required for the initial version. Matching can run in the client from published catalogue attributes. Later, an optional `POST /marketplace/coffee/finder-sessions` may store explicit user preferences only after consent.

## Phase 3 — business expansion

### Roastery portal
- `GET /roastery/dashboard`
- `GET /roastery/products`, `POST /roastery/products`, `PATCH /roastery/products/{id}`
- `GET /roastery/orders`, `GET /roastery/orders/{id}`, `PATCH /roastery/orders/{id}/status`
- `GET /roastery/profile`, `PATCH /roastery/profile`
- `GET /roastery/settlements`
- `GET /roastery/analytics?from=&to=`

Required controls: verified roastery membership, scoped authorization, product moderation, stock reservations, order status history, returns/refunds, settlement ledger, payout reconciliation, and audit log.

### Wholesale
- `POST /marketplace/coffee/wholesale/quotes`
- Request: `{ "items": [{ "productId": "...", "quantity": 10 }], "deliveryCity": "...", "note": "..." }`
- `GET /marketplace/coffee/wholesale/quotes`
- `GET /marketplace/coffee/wholesale/quotes/{id}`
- `POST /marketplace/coffee/wholesale/quotes/{id}/accept`

Discount tiers, minimum order quantities, customer-specific pricing, VAT/tax, shipping, validity windows, and final totals must be calculated server-side. The client must display a quote as an estimate until the roastery or pricing engine issues a binding quote.

### Subscriptions
- `POST /marketplace/coffee/subscriptions`
- `GET /marketplace/coffee/subscriptions`
- `GET /marketplace/coffee/subscriptions/{id}`
- `PATCH /marketplace/coffee/subscriptions/{id}` for pause/resume/address/frequency changes.
- `POST /marketplace/coffee/subscriptions/{id}/cancel`

The backend must use a payment-provider token, not store card details. Define retry/grace-period policy, cancellation cutoff, next charge/delivery dates, stock substitution policy, notifications, and an immutable billing history. Never charge without clear opt-in and a visible renewal amount/frequency.

### Loyalty
- `GET /marketplace/coffee/loyalty`
- `GET /marketplace/coffee/loyalty/transactions?cursor=&limit=20`
- `GET /marketplace/coffee/loyalty/rewards`
- `POST /marketplace/coffee/loyalty/rewards/{rewardId}/redeem`

Points must be issued from trusted order/payment events, preferably after delivery or the defined earning event. Use an append-only ledger with idempotency keys; do not let the client set its own points or tier. Define expiry, refund reversal, reward inventory, and fraud controls.

## Suggested delivery order

1. Mobile navigation and finder/comparison/recommendation UX (can ship with catalogue data).
2. Reviews with moderation and verified-purchase logic.
3. Roastery identity, role permissions, catalogue, inventory, and order management.
4. Wholesale quotes with server-side pricing and approval.
5. Loyalty ledger and rewards.
6. Subscription billing only after payment, delivery, cancellation, and customer-support flows are production-ready.

## Release blockers

- Replace browser-local auth/session with backend identity and role authorization.
- Replace demo catalogue and price/stock values with API-backed records.
- Remove sample reviews and demo loyalty values from production builds.
- Add payment, shipping, refunds, and subscription lifecycle integration.
- Add tests for authorization boundaries, pricing calculations, order state transitions, and idempotent billing/points.
