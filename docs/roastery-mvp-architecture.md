# RINNA Roastery MVP — Architecture & Backend Handoff

## Product scope
Version 1 is a single-role operational workspace for the **Roastery Owner**. It covers the minimum daily workflow: maintain the public roastery profile, manage a product catalog, monitor basic stock, and review wholesale orders. Production planning, multi-user permissions, settlements, advanced analytics, and automated fulfillment are explicitly out of MVP scope.

## Frontend entry points
- Dedicated owner workspace: `/roastery`
- Existing marketplace seller preview: `/coffeeMarket/studio` (kept for compatibility; not the canonical owner workspace)
- The current MVP UI uses localStorage-backed demo repositories. This is a temporary adapter, not an authentication or persistence strategy.

## MVP navigation
1. Overview — product count, low-stock count, open orders, and recent products.
2. Products — create, edit, activate/draft, search, SKU, type, roast, pack weight, price.
3. Inventory — view basic stock items, minimum thresholds, and manual quantity adjustments.
4. Orders — read wholesale orders and their fulfillment status.
5. Roastery profile — name, city, phone, description, and unpublished preview.

## Domain model

### Roastery
- `id` (UUID, primary key)
- `owner_user_id` (UUID, unique for MVP)
- `name`, `slug`, `city`, `phone`, `description`
- `status` (pending | active | suspended)
- `created_at`, `updated_at`

### RoasteryProduct
- `id` (UUID)
- `roastery_id` (FK)
- `sku` (unique per roastery)
- `name`
- `kind` (blend | single_origin)
- `roast_level` (light | medium | medium_dark | dark)
- `pack_weight_grams` (positive integer)
- `base_price` (integer in the platform's smallest currency unit; never float)
- `status` (draft | active | archived)
- `created_at`, `updated_at`

### InventoryItem
- `id` (UUID)
- `roastery_id` (FK)
- `name`, `unit` (kg | gram | piece)
- `quantity` (decimal with unit-aware precision)
- `minimum_quantity`
- `updated_at`

### InventoryMovement
- `id` (UUID)
- `roastery_id` (FK)
- `inventory_item_id` (FK)
- `movement_type` (opening | receipt | adjustment | consumption | return)
- `quantity_delta` (signed decimal)
- `reason`, `reference_type`, `reference_id`
- `created_by_user_id`, `created_at`

### WholesaleOrder (read-only in MVP owner panel)
- `id` (UUID)
- `roastery_id` (FK)
- `order_number`
- `buyer_id`
- `status` (new | accepted | preparing | shipped | cancelled)
- `subtotal`, `discount_total`, `shipping_total`, `grand_total` (integer minor currency units)
- `created_at`, `updated_at`

### WholesaleOrderLine
- `id` (UUID)
- `order_id` (FK)
- `product_id` (FK)
- `product_name_snapshot`, `sku_snapshot`, `unit_price_snapshot`
- `quantity`, `line_total`

## API contract proposal
All endpoints are scoped to the authenticated owner's roastery. The server must derive `roastery_id` from the session; never trust a client-supplied tenant ID.

- `GET /api/roastery/me`
- `PATCH /api/roastery/me`
- `GET /api/roastery/dashboard/summary`
- `GET /api/roastery/products?search=&status=&page=&page_size=`
- `POST /api/roastery/products`
- `GET /api/roastery/products/:productId`
- `PATCH /api/roastery/products/:productId`
- `DELETE /api/roastery/products/:productId` (archive semantics preferred)
- `GET /api/roastery/inventory`
- `POST /api/roastery/inventory/:itemId/adjustments`
- `GET /api/roastery/orders?status=&page=&page_size=`
- `GET /api/roastery/orders/:orderId`
- `PATCH /api/roastery/orders/:orderId/status` (only allowed transitions)

## Required backend rules
- Enforce tenant isolation on every query and mutation using the authenticated user's roastery membership.
- Only an approved/active roastery can publish products to Coffee Market.
- SKU uniqueness is scoped to one roastery.
- Validate prices, quantities, units, and status transitions server-side.
- Store money as integer minor units and snapshot product name/SKU/unit price on order lines.
- Inventory adjustments must create immutable InventoryMovement records; do not overwrite stock without an audit trail.
- Dashboard totals must be calculated from persisted server records, not client-side localStorage.
- Use soft-archive for products referenced by orders.
- Return consistent validation errors: `{ code, message, field_errors? }`.

## Frontend integration seam
Replace the localStorage functions in `RoasteryDashboard.tsx` with a typed API repository:
- `getRoasterySummary()`
- `listProducts(filters)`, `createProduct(input)`, `updateProduct(id,input)`, `archiveProduct(id)`
- `listInventory()`, `adjustInventory(id,input)`
- `listOrders(filters)`
- `getRoasteryProfile()`, `updateRoasteryProfile(input)`

Keep loading, empty, error, and success states when swapping the demo repository for API calls. Do not expose the demo seed data in production builds.

## MVP acceptance checklist
- Owner can open `/roastery` and navigate all five sections.
- Owner can create/edit/search products and switch draft/active state.
- Owner can adjust inventory and see low-stock warnings update immediately.
- Owner can edit and preview the roastery profile.
- Empty orders state is clear until real orders are connected.
- Mobile navigation and product form remain usable on narrow screens.
- All business data becomes tenant-scoped and server-persisted before production launch.
