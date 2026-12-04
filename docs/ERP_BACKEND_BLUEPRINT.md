# RINNA ERP — Backend Architecture & Implementation Blueprint

> **Document type:** Backend product/engineering specification  
> **Status:** Initial implementation blueprint; decisions that depend on the backend team's stack or deployment environment are explicitly marked as recommendations.  
> **Target branch:** `backend`  
> **API prefix:** `/api/v1`  
> **Product:** RINNA — café operations and the connected food-service supply chain.

This document is the backend source of truth for the first implementation plan. It consolidates the current frontend direction and the existing café onboarding/POS handoff. It is a specification, not a claim that these services, endpoints, or database tables already exist.

---

## 1. Product scope

RINNA is a multi-tenant, multi-workspace ERP and supply-chain platform. It must support day-to-day operations inside a café and the commercial relationships between cafés, distributors, manufacturers, and platform administrators.

### 1.1 Workspaces

| Workspace | Main responsibilities |
| --- | --- |
| Platform administration | Tenant approval, identity review, users, roles, platform catalog, moderation, audit, configuration |
| Café | POS, invoices, menu, recipes, add-ons, inventory, purchasing, suppliers, staff, shifts, accounting, reports, public menu |
| Distributor | B2B customers, order intake, catalog, stock, price lists, delivery zones, picking, dispatch, returns, statements |
| Manufacturer | Product catalog, SKUs, packaging, price lists, distributor network, availability, production/fulfilment status |
| Supplier / marketplace | Product discovery, supplier profiles, availability, wholesale prices, buyer enquiries and order handoff |

The product's value comes from connected workflows. A supplier price change must not silently rewrite an already accepted purchase order or historical café invoice. A café's recipe cost may use the latest eligible ingredient cost, while historical sales retain immutable cost/price snapshots.

### 1.2 Explicit non-goals for the first backend release

- No assumption that the backend processes card payments. POS payment recording is not a payment gateway.
- No fiscal/e-invoicing certification is implied. Legal invoice requirements depend on the operating country.
- No automatic stock deduction for an unpaid/pending invoice.
- No use of browser localStorage as a source of truth.
- No authorization based on URL slugs, hidden buttons, client role flags, or frontend route guards.
- No automatic import of demo records as production records.

---

## 2. Recommended technical baseline

The existing repository is a React/TypeScript/Vite frontend and currently points to an API base URL similar to `http://localhost:8000/api/v1`. The backend framework has not yet been agreed with the backend developer.

Recommended stack (confirm with the backend owner before scaffolding):

- **Runtime/framework:** TypeScript on Node.js with NestJS or Fastify; choose one and standardize.
- **Database:** PostgreSQL as the transactional system of record.
- **Data access:** Prisma or Drizzle migrations/schema; do not mix ORMs.
- **Cache / queues:** Redis for rate limits, short-lived cache, and background jobs where needed.
- **API:** REST/JSON, versioned under `/api/v1`, OpenAPI contract generated and committed.
- **Files:** private object storage for identity documents and product assets; short-lived signed URLs.
- **Observability:** structured logs, request IDs, metrics, tracing, error reporting.
- **Testing:** unit, integration, API contract, authorization/tenant-isolation, and end-to-end workflow tests.
- **Deployment:** containerized services, managed PostgreSQL, automated migrations, backups, and separate dev/test/production environments.

Do not choose infrastructure solely from this document. The backend developer should record the final stack decision in an Architecture Decision Record (ADR).

---

## 3. Core architecture and boundaries

Use a modular monolith for the initial product unless measured scale or team ownership justifies service extraction. Keep module boundaries explicit so modules can be separated later without distributed transactions in the first release.

Suggested modules:

1. Identity & Access
2. Tenants & Memberships
3. Platform Administration
4. Café Onboarding & Verification
5. Catalog & Product Information
6. Pricing & Price Lists
7. Marketplace & Supplier Directory
8. Purchasing & Procurement
9. Distributor Operations
10. Manufacturer Operations
11. Café Menu & Recipes
12. Inventory & Stock Ledger
13. POS, Orders & Invoicing
14. Cashier Shifts & Cash Register
15. Accounting & Expenses
16. Notifications & Messaging
17. Reporting & Analytics
18. Files & Media
19. Audit & Compliance

Each module owns its domain rules and tables. Cross-module operations should call application services or publish domain events, not directly mutate another module's tables.

### 3.1 Tenant model

A tenant is a business account (initially a café, distributor, or manufacturer). A person can belong to more than one tenant with different roles.

- Every tenant-owned row includes `tenant_id` (or a more explicit owner ID such as `cafe_id`) and is scoped in every query.
- Global catalog records are platform-owned and may be referenced by tenants.
- Tenant-specific overrides (price, availability, recipe, display name) live in tenant-owned tables; never mutate the global catalog to change one tenant's view.
- Use PostgreSQL row-level security as defense in depth if the team can operate it correctly; application authorization remains mandatory.
- Derive tenant context from the authenticated membership/session, not from an untrusted request body.
- Cross-tenant administration requires an explicit platform permission, a reason, and an audit record.

### 3.2 Domain event pattern

Publish events through a transactional outbox so database writes and event publication cannot drift.

Initial event examples:

- `tenant.application_submitted`
- `tenant.application_approved`
- `identity.review_requested`
- `identity.review_decided`
- `catalog.product_published`
- `pricing.price_list_published`
- `procurement.order_placed`
- `procurement.order_accepted`
- `procurement.order_fulfilled`
- `inventory.stock_moved`
- `pos.invoice_created`
- `pos.payment_recorded`
- `pos.invoice_refunded`
- `cashier.shift_closed`
- `notification.delivery_failed`

Every event should have an event ID, event type, schema version, occurred-at timestamp, actor ID (when applicable), tenant ID (when applicable), and a minimal payload. Consumers must be idempotent.

---

## 4. Identity, authentication and authorization

### 4.1 Identity model

Core entities:

- `users`: a person/login identity.
- `credentials`: password hash and credential metadata; never store raw passwords.
- `sessions`: revocable authenticated sessions.
- `tenants`: business workspaces.
- `memberships`: user-to-tenant relationship.
- `roles` and `permissions`: platform-managed access definitions.
- `membership_roles`: role assignments, scoped to a tenant.
- `invitations`: short-lived, single-use account activation tokens.
- `auth_events`: security events (login, logout, reset, lockout).

Suggested roles:

| Scope | Role | Typical permissions |
| --- | --- | --- |
| Platform | super_admin | Platform configuration and emergency access |
| Platform | admin | Review tenants, users, catalog and moderation |
| Platform | support | Limited support access; no unrestricted financial access |
| Café | owner | Full café administration and staff management |
| Café | accountant | Financial overview, expenses, reports, reconciliation |
| Café | cashier | POS, assigned shift, payment recording, shift close |
| Distributor | distributor_owner | Distributor settings, users, catalog, orders and finance |
| Distributor | distributor_staff | Assigned order, stock and delivery tasks |
| Manufacturer | manufacturer_owner | Manufacturer profile, products, prices and distributor network |
| Manufacturer | manufacturer_staff | Explicitly assigned catalog and fulfilment tasks |

Use permission-based authorization rather than hardcoding role names throughout controllers. Roles are permission bundles; sensitive operations can require extra conditions (e.g. active shift, verified identity, step-up authentication).

### 4.2 Session security

- Prefer secure, HttpOnly, SameSite cookies for browser sessions.
- Add CSRF protection when cookie-based authentication is used.
- Hash passwords using Argon2id (or a security-reviewed equivalent).
- Rate-limit login, activation, password reset, and OTP endpoints.
- Support session listing/revocation, password reset, logout-all, and suspicious-login audit.
- Use short-lived access credentials and rotating refresh sessions if the architecture requires tokens.
- Never put secrets, access tokens, password hashes, identity numbers, or full payment data in logs.
- Do not send reusable passwords over SMS. Send a short-lived activation link and let the recipient set a password.

### 4.3 Authorization policy

For every request:

1. Authenticate the user.
2. Resolve the active tenant membership from the session or explicit tenant switch.
3. Check membership status and tenant status.
4. Check the required permission.
5. Check record ownership/tenant scope.
6. Apply business-state constraints (e.g. invoice is pending, shift is open).
7. Write an audit entry for sensitive actions.

A frontend route such as `/:cafeSlug/:username` is a navigation convenience only. The backend must identify the user from the session and authorize access independently.

---

## 5. Tenant onboarding and identity review

### 5.1 Café application flow

1. Public visitor submits café name, owner full name, mobile number, and city.
2. Backend validates and normalizes data, applies spam/rate controls, and creates a pending application.
3. Admin reviews the application and approves or rejects it with an optional reason.
4. On approval, admin provisions the café tenant and owner invitation.
5. Backend creates a single-use, short-lived activation token and sends an activation URL through the configured notification provider.
6. Owner activates the account and sets a password.
7. Owner submits required identity verification information.
8. Authorized reviewer approves/rejects the verification and records a reason.
9. Once required verification is approved, the owner can access the operational workspace.

### 5.2 API

- `POST /api/v1/public/cafe-applications`
- `GET /api/v1/admin/cafe-applications?status=pending&cursor=`
- `GET /api/v1/admin/cafe-applications/:applicationId`
- `POST /api/v1/admin/cafe-applications/:applicationId/approve`
- `POST /api/v1/admin/cafe-applications/:applicationId/reject`
- `POST /api/v1/admin/cafe-applications/:applicationId/provision`
- `POST /api/v1/auth/activate`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/logout`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/cafes/:cafeId/identity-verifications`
- `GET /api/v1/admin/identity-verifications?status=pending`
- `POST /api/v1/admin/identity-verifications/:verificationId/decision`

### 5.3 Privacy requirements

- Collect only identity attributes required by the approved verification process.
- Prefer a specialist verification provider; store provider reference/status rather than unnecessary raw identity documents.
- If documents must be stored, use private encrypted object storage, strict access, retention/deletion policy, and access audit.
- Never retain full national ID numbers in browser storage, analytics, application logs, or support tooling.
- Keep consent, purpose, retention period, and review decision traceable.

---

## 6. Catalog, products, units and pricing

### 6.1 Product model

A product should support:

- Stable product ID and optional global catalog ID.
- SKU/code, name, description, category, brand/manufacturer.
- Images and media.
- Base unit and packaging definition.
- Purchase/sales unit conversions (e.g. case → bottle → ml) with decimal precision.
- Active, draft, archived, and moderation states.
- Allergen and food-safety metadata where relevant.
- Storage instructions and shelf-life metadata where supplied.
- Tenant-specific visibility and availability.

Do not assume every product is a café menu item. Distinguish wholesale goods/ingredients from café menu products and add-ons.

### 6.2 Units of measure

Create a controlled unit dictionary (g, kg, ml, l, each, pack, case, etc.) with explicit dimensions and conversion rules. Do not convert across incompatible dimensions without a defined density/conversion supplied by an authorized source. Use decimal/numeric types for quantities and money; never binary floating point for financial calculations.

### 6.3 Pricing

Support:

- Platform/global reference prices where appropriate.
- Manufacturer price lists.
- Distributor customer-specific price lists.
- Café purchase cost history.
- Effective-from/effective-to timestamps.
- Currency and tax inclusion/exclusion flags.
- Volume tiers and minimum order quantity where provided.
- Promotions/discount rules with explicit validity.

When a price changes, create a new price version. Orders and invoices retain the price snapshot accepted at transaction time.

Suggested endpoints:

- `GET /api/v1/catalog/products`
- `POST /api/v1/tenants/:tenantId/products`
- `PATCH /api/v1/tenants/:tenantId/products/:productId`
- `POST /api/v1/tenants/:tenantId/products/:productId/publish`
- `GET /api/v1/price-lists`
- `POST /api/v1/tenants/:tenantId/price-lists`
- `POST /api/v1/tenants/:tenantId/price-lists/:priceListId/versions`
- `GET /api/v1/catalog/categories`
- `GET /api/v1/catalog/units`

---

## 7. Marketplace and supplier directory

The marketplace should expose searchable supplier/product discovery without exposing private tenant information.

Capabilities:

- Search by product name, category, manufacturer, supplier, city/region, and availability.
- Filters for wholesale price range, unit/packaging, minimum order quantity (only when provided), and supplier status.
- Supplier profile, service areas, fulfilment options, contact/request flow.
- Public product details with a clear distinction between indicative and confirmed price.
- Supplier lead/enquiry capture.
- Optional order initiation when the supplier has enabled transactional ordering.

API:

- `GET /api/v1/marketplace/products`
- `GET /api/v1/marketplace/products/:productId`
- `GET /api/v1/marketplace/suppliers`
- `GET /api/v1/marketplace/suppliers/:supplierId`
- `POST /api/v1/marketplace/enquiries`

Search results must be paginated, indexed, and permission-filtered. Never expose private phone numbers, customer lists, stock locations, or internal price agreements in public responses.

---

## 8. Procurement and B2B orders

### 8.1 Order lifecycle

Suggested states:

`draft → submitted → accepted → picking → partially_fulfilled / fulfilled → delivered → closed`

Alternative terminal states: `rejected`, `cancelled`. Returns/refunds should be represented as linked records, not by rewriting the original order.

### 8.2 Order invariants

- Each order line snapshots product name, SKU, unit, quantity, unit price, discount, tax, and currency.
- Validate supplier availability, buyer permissions, minimum quantities, and price validity on the server.
- Reserve stock only when the supplier's configured workflow requires it.
- Track partial fulfilment by line and quantity.
- Record status changes with actor, timestamp, and reason.
- Idempotency keys protect order submission and fulfilment actions.
- Do not silently change a submitted order when a catalog price changes.

### 8.3 APIs

- `POST /api/v1/orders`
- `GET /api/v1/orders?status=&from=&to=&cursor=`
- `GET /api/v1/orders/:orderId`
- `POST /api/v1/orders/:orderId/submit`
- `POST /api/v1/orders/:orderId/accept`
- `POST /api/v1/orders/:orderId/reject`
- `POST /api/v1/orders/:orderId/cancel`
- `POST /api/v1/orders/:orderId/fulfilments`
- `POST /api/v1/orders/:orderId/deliveries`
- `POST /api/v1/orders/:orderId/returns`

---

## 9. Distributor operations

Distributor workspace modules:

1. Dashboard and alerts.
2. Customer accounts and delivery addresses.
3. Product catalog and distributor stock.
4. Customer-specific price lists and volume tiers.
5. Order inbox and order detail.
6. Picking and packing.
7. Delivery zones, routes, drivers, and dispatch.
8. Returns and damaged goods.
9. Customer statements and receivables.
10. Reports and settings.

Stock should use a movement ledger. A stock balance is a projection of movements, not a free-form number that can be edited without history.

Distributor API examples:

- `GET /api/v1/distributors/:id/dashboard`
- `GET|POST /api/v1/distributors/:id/customers`
- `GET|POST /api/v1/distributors/:id/stock-movements`
- `GET|POST /api/v1/distributors/:id/price-lists`
- `GET /api/v1/distributors/:id/orders`
- `POST /api/v1/distributors/:id/orders/:orderId/picking`
- `POST /api/v1/distributors/:id/orders/:orderId/dispatch`
- `POST /api/v1/distributors/:id/deliveries/:deliveryId/proof`
- `GET /api/v1/distributors/:id/reports`

---

## 10. Manufacturer operations

Manufacturer workspace modules:

- Manufacturer profile and verification.
- Product/SKU catalog and packaging.
- Product lifecycle and moderation.
- Price list/version management.
- Production/availability declarations (not a full manufacturing execution system in v1).
- Distributor applications and territory coverage.
- Wholesale order acceptance and fulfilment handoff.
- Sales and distributor performance reports.

API examples:

- `GET /api/v1/manufacturers/:id/dashboard`
- `GET|POST /api/v1/manufacturers/:id/products`
- `PATCH /api/v1/manufacturers/:id/products/:productId`
- `POST /api/v1/manufacturers/:id/products/:productId/publish`
- `GET|POST /api/v1/manufacturers/:id/price-lists`
- `GET|POST /api/v1/manufacturers/:id/distributor-relationships`
- `GET /api/v1/manufacturers/:id/orders`
- `POST /api/v1/manufacturers/:id/orders/:orderId/accept`
- `POST /api/v1/manufacturers/:id/orders/:orderId/fulfilments`

---

## 11. Café ERP

### 11.1 Café dashboard

Provide date/timezone-aware KPIs:

- Net paid sales and gross sales.
- Paid, pending, voided, and refunded invoice counts.
- Average ticket.
- Discounts and refunds.
- Expense totals and net operating view (clearly label what is included).
- Payment-method breakdown.
- Low-stock and out-of-stock ingredients.
- Recent invoices and operational alerts.

Pending invoices are not paid revenue. Refunds and discounts must be separately visible.

### 11.2 Menu and recipe management

Menu item fields:

- Category, name, description, image, price, active/draft status.
- Optional variants/size choices.
- Recipe lines: ingredient ID, quantity, unit.
- Add-on eligibility and display order.
- Public-menu visibility and availability schedule.

Recipe rules:

- Ingredient quantities use canonical units and precise decimal arithmetic.
- Validate compatible units.
- Recipe cost is calculated from a selected cost basis (latest eligible purchase cost or weighted average); record the method and timestamp.
- Historical invoices retain item, add-on, and price snapshots.
- When a product is added from the platform catalog, create/link the recipe ingredient references; new ingredients start at zero on-hand quantity. Never fabricate stock.

Add-ons have their own active status, price, recipe lines, and cost. Inactive add-ons cannot be selected in POS or shown publicly.

API:

- `GET|POST /api/v1/cafes/:cafeId/menu-items`
- `GET|PATCH|DELETE /api/v1/cafes/:cafeId/menu-items/:itemId`
- `POST /api/v1/cafes/:cafeId/menu-items/:itemId/activate`
- `GET|POST /api/v1/cafes/:cafeId/add-ons`
- `PATCH /api/v1/cafes/:cafeId/add-ons/:addOnId`
- `PUT /api/v1/cafes/:cafeId/menu-items/:itemId/recipe`
- `PUT /api/v1/cafes/:cafeId/add-ons/:addOnId/recipe`

### 11.3 Inventory

Maintain:

- Ingredient/material master.
- Unit and conversion metadata.
- Storage location (optional for first release).
- On-hand, reserved, available, and reorder threshold quantities.
- Stock movement ledger.
- Supplier/source and purchase cost history.
- Stock counts and adjustments with reasons.
- Waste/spoilage and transfer movements.

Movement types: purchase receipt, sale consumption, manual adjustment, waste, return, transfer, opening balance, reversal.

Never update stock silently. Each movement records tenant, item, signed quantity, canonical unit, source reference, actor, timestamp, and reason. Corrections create compensating movements.

API:

- `GET /api/v1/cafes/:cafeId/inventory/items`
- `POST /api/v1/cafes/:cafeId/inventory/items`
- `POST /api/v1/cafes/:cafeId/inventory/movements`
- `GET /api/v1/cafes/:cafeId/inventory/movements`
- `POST /api/v1/cafes/:cafeId/inventory/counts`
- `POST /api/v1/cafes/:cafeId/inventory/counts/:countId/submit`
- `GET /api/v1/cafes/:cafeId/inventory/alerts`

### 11.4 POS, invoices and payments

Invoice lifecycle: `draft → pending → paid`; additional states include `cancelled`, `partially_refunded`, and `refunded`.

Requirements:

- Multiple open invoice tabs are a frontend concept; backend invoices have stable IDs and statuses.
- Invoice line items snapshot product name, unit price, quantity, discounts, tax, and selected add-ons.
- Server recalculates subtotal, discounts, taxes, and total; never trust client totals.
- Pending invoices do not count as paid sales or consume stock unless a separately configured reservation policy says otherwise.
- Payment recording is an atomic, idempotent transaction.
- Payment method, amount, reference, cashier, shift, and server timestamp are recorded.
- Partial payments/refunds must be explicit ledger entries.
- Historical invoices are immutable; corrections use void/refund/adjustment records with audit trail.
- Payment methods are configurable per tenant (cash, card terminal, bank transfer, online provider, etc.).
- Do not store card PAN/CVV or sensitive payment credentials.

API:

- `POST /api/v1/cafes/:cafeId/invoices`
- `GET /api/v1/cafes/:cafeId/invoices?status=&from=&to=&cursor=`
- `GET /api/v1/cafes/:cafeId/invoices/:invoiceId`
- `PATCH /api/v1/cafes/:cafeId/invoices/:invoiceId` (pending only)
- `POST /api/v1/cafes/:cafeId/invoices/:invoiceId/payments`
- `POST /api/v1/cafes/:cafeId/invoices/:invoiceId/refunds`
- `POST /api/v1/cafes/:cafeId/invoices/:invoiceId/void`

### 11.5 Tables and order types

- Café defines its own table numbers/names.
- Table number uniqueness is scoped to the café.
- Do not offer hardcoded table options.
- Preserve table name/number snapshots on the invoice.
- Deletion of a table referenced by open invoices should be blocked or converted to archive.

API:

- `GET|POST /api/v1/cafes/:cafeId/tables`
- `PATCH /api/v1/cafes/:cafeId/tables/:tableId`
- `DELETE /api/v1/cafes/:cafeId/tables/:tableId`

### 11.6 Cashier shifts and daily close

- A cashier can have only one active shift per register (unless multi-register policy explicitly permits more).
- Opening shift records cashier, register/device, opening float, and server timestamp.
- Payments are assigned atomically to the active shift at payment time.
- Expected cash is computed from successful cash payments, refunds, and recorded cash adjustments—not a client-supplied total.
- Shift close records counted cash and variance; the server computes expected values.
- Closed shifts are immutable. Corrections use audited adjustment records.
- Daily close is a separate aggregate and must not double-count sales already represented by invoices.

API:

- `POST /api/v1/cafes/:cafeId/shifts`
- `GET /api/v1/cafes/:cafeId/shifts?status=&from=&to=`
- `GET /api/v1/cafes/:cafeId/shifts/:shiftId`
- `POST /api/v1/cafes/:cafeId/shifts/:shiftId/close`
- `POST /api/v1/cafes/:cafeId/cash-register/daily-close`
- `GET /api/v1/cafes/:cafeId/cash-register/daily-closes`

### 11.7 Accounting and expenses

The first release can provide operational bookkeeping, but do not label it a legally compliant general ledger unless double-entry accounting, tax treatment, and local statutory requirements are implemented and reviewed.

Minimum operational accounting:

- Expense categories and expense records.
- Supplier purchase invoices/receipts.
- Sales/payment summaries.
- Refunds and discounts.
- Cash/card/transfer reconciliation.
- Accounts payable/receivable references for B2B workflows.
- CSV exports with explicit timezone/currency and date range.

For a true ledger, use double-entry journal entries with balanced debits/credits, immutable posted entries, reversals, chart of accounts, fiscal periods, and accounting-period close. Never edit posted journal lines in place.

API:

- `GET|POST /api/v1/cafes/:cafeId/expenses`
- `PATCH /api/v1/cafes/:cafeId/expenses/:expenseId`
- `GET /api/v1/cafes/:cafeId/expense-categories`
- `GET /api/v1/cafes/:cafeId/finance/summary`
- `GET /api/v1/cafes/:cafeId/finance/ledger`
- `GET /api/v1/cafes/:cafeId/reports/financial`

### 11.8 Public digital menu

- Public read-only endpoint returns only published active menu content.
- Owner controls publication, theme, category order, availability, and QR URL.
- Use stable public slug and publication version.
- Never expose inventory quantities, internal recipe cost, staff information, or private customer data.
- Cache public menu safely and invalidate on publish/unpublish.

API:

- `GET /api/v1/public/cafes/:slug/menu`
- `PUT /api/v1/cafes/:cafeId/public-menu/settings`
- `POST /api/v1/cafes/:cafeId/public-menu/publish`
- `POST /api/v1/cafes/:cafeId/public-menu/unpublish`

---

## 12. Notifications and integrations

Use an internal notification abstraction with provider adapters.

Channels:
- In-app notification feed.
- Email.
- SMS (activation and operational alerts only where consent/legal basis exists).
- WebSocket/SSE for live admin/POS updates where needed.

Requirements:
- Persist notification intent and delivery state.
- Retry transient provider failures with bounded backoff.
- Deduplicate by event/recipient/template key.
- Record provider message ID and failure reason without logging message secrets.
- Keep provider credentials in server-side secret storage.
- Respect consent, unsubscribe, rate, and quiet-hour policies where applicable.

API:

- `GET /api/v1/notifications`
- `POST /api/v1/notifications/:notificationId/read`
- `POST /api/v1/notifications/read-all`

---

## 13. Reporting and analytics

Reports must be computed from authoritative transactional records or maintained projections with documented freshness.

Initial reports:

- Café daily/weekly/monthly sales.
- Product and category sales.
- Payment method totals.
- Discounts, refunds, and voids.
- Ingredient consumption and low-stock.
- Recipe cost and gross margin (state the cost method).
- Expenses and operational net result.
- Cashier shift variance and daily close.
- Distributor orders, fulfilment, delivery performance.
- Manufacturer product/distributor performance.

All reports accept explicit `from`, `to`, timezone, currency, grouping, and pagination/export parameters. Date filters use half-open ranges `[from, to)` internally to avoid boundary duplication.

Do not use browser-generated chart values as business facts. Label any eventually cached/estimated report with its data freshness.

---

## 14. Suggested relational data model

This is a logical starting model, not final migration SQL. Use UUID/ULID identifiers consistently and add foreign keys, unique constraints, indexes, and check constraints.

### Identity and tenants

- `users(id, email, phone, display_name, status, created_at, updated_at)`
- `credentials(user_id, password_hash, password_changed_at)`
- `sessions(id, user_id, token_hash, expires_at, revoked_at, created_at)`
- `tenants(id, type, legal_name, display_name, slug, status, timezone, currency, created_at)`
- `memberships(id, tenant_id, user_id, status, joined_at)`
- `roles(id, scope, key, name)`
- `permissions(id, key, description)`
- `role_permissions(role_id, permission_id)`
- `membership_roles(membership_id, role_id)`
- `invitations(id, tenant_id, email_or_phone, token_hash, expires_at, consumed_at, invited_by)`
- `audit_logs(id, tenant_id, actor_id, action, resource_type, resource_id, reason, request_id, metadata_json, created_at)`

### Onboarding and verification

- `business_applications(id, business_type, business_name, applicant_name, phone_normalized, city, status, review_note, submitted_at, reviewed_by, reviewed_at)`
- `identity_verifications(id, tenant_id, subject_user_id, provider, provider_reference, status, decision_reason, reviewed_by, reviewed_at, created_at)`
- `files(id, tenant_id, owner_id, storage_key, content_type, size_bytes, checksum, visibility, retention_until, created_at)`

### Catalog and pricing

- `product_categories(id, parent_id, name, slug, status)`
- `units(id, key, label, dimension, precision)`
- `unit_conversions(id, from_unit_id, to_unit_id, multiplier, source)`
- `products(id, owner_tenant_id, global_product_id, sku, name, description, category_id, base_unit_id, status)`
- `product_media(id, product_id, file_id, sort_order)`
- `product_packagings(id, product_id, unit_id, base_unit_quantity, barcode)`
- `price_lists(id, owner_tenant_id, name, currency, status, valid_from, valid_to)`
- `price_list_items(id, price_list_id, product_id, unit_id, unit_price, min_quantity, valid_from, valid_to)`

### Marketplace and procurement

- `supplier_profiles(tenant_id, public_name, description, service_area_json, verification_status)`
- `supplier_product_offers(id, supplier_tenant_id, product_id, price_list_item_id, availability, lead_time_days, min_order_quantity)`
- `orders(id, buyer_tenant_id, seller_tenant_id, order_number, status, currency, totals_json, placed_at)`
- `order_lines(id, order_id, product_id, sku_snapshot, name_snapshot, unit_snapshot, quantity, unit_price, discount, tax, line_total)`
- `order_status_history(id, order_id, from_status, to_status, actor_id, reason, created_at)`
- `fulfilments(id, order_id, status, carrier, tracking_reference, dispatched_at, delivered_at)`
- `fulfilment_lines(id, fulfilment_id, order_line_id, quantity)`
- `returns(id, order_id, status, reason, requested_by, resolved_at)`

### Café operations

- `cafe_settings(cafe_id, timezone, currency, tax_settings_json, inventory_policy_json)`
- `menu_categories(id, cafe_id, name, sort_order, active)`
- `menu_items(id, cafe_id, catalog_product_id, category_id, name, description, price, status, public_visible)`
- `ingredients(id, cafe_id, catalog_product_id, name, base_unit_id, reorder_level, active)`
- `recipes(id, cafe_id, target_type, target_id, version, effective_from)`
- `recipe_lines(id, recipe_id, ingredient_id, quantity, unit_id)`
- `add_ons(id, cafe_id, name, price, status)`
- `inventory_locations(id, cafe_id, name)`
- `inventory_balances(cafe_id, ingredient_id, location_id, on_hand, reserved, updated_at)`
- `inventory_movements(id, cafe_id, ingredient_id, location_id, movement_type, quantity_delta, unit_id, source_type, source_id, actor_id, reason, created_at)`
- `inventory_counts(id, cafe_id, status, created_by, submitted_at)`
- `inventory_count_lines(id, count_id, ingredient_id, expected_quantity, counted_quantity, variance)`
- `cafe_tables(id, cafe_id, table_number, name, status)`
- `customers(id, cafe_id, display_name, phone_normalized, notes)`

### POS, finance and shifts

- `invoices(id, cafe_id, invoice_number, status, customer_id, order_type, table_snapshot_json, subtotal, discount_total, tax_total, total, currency, cashier_id, shift_id, created_at, paid_at)`
- `invoice_lines(id, invoice_id, product_id, item_snapshot_json, quantity, unit_price, discount_total, tax_total, line_total)`
- `invoice_line_add_ons(id, invoice_line_id, add_on_id, add_on_snapshot_json, quantity, unit_price, line_total)`
- `payments(id, invoice_id, cafe_id, shift_id, method, amount, currency, status, external_reference, idempotency_key, recorded_by, recorded_at)`
- `refunds(id, payment_id, invoice_id, amount, reason, status, created_by, created_at)`
- `cashier_shifts(id, cafe_id, cashier_id, register_id, status, opening_cash, expected_cash, counted_cash, variance, opened_at, closed_at)`
- `cash_adjustments(id, shift_id, type, amount, reason, created_by, created_at)`
- `daily_register_closes(id, cafe_id, business_date, totals_json, closed_by, closed_at)`
- `expense_categories(id, cafe_id, name, active)`
- `expenses(id, cafe_id, category_id, amount, currency, vendor, description, incurred_at, created_by)`
- `journal_entries(id, cafe_id, fiscal_period_id, entry_number, status, description, posted_at, created_by)`
- `journal_lines(id, journal_entry_id, account_id, debit, credit, currency)`
- `chart_of_accounts(id, cafe_id, code, name, account_type, parent_id)`

### Distributor and manufacturer

- `distributor_customers(id, distributor_tenant_id, customer_tenant_id, status, credit_terms_json)`
- `stock_locations(id, tenant_id, name)`
- `stock_balances(id, tenant_id, product_id, location_id, on_hand, reserved)`
- `stock_movements(id, tenant_id, product_id, location_id, quantity_delta, source_type, source_id, actor_id, created_at)`
- `delivery_zones(id, distributor_tenant_id, name, geometry_or_postcodes_json)`
- `deliveries(id, distributor_tenant_id, order_id, driver_id, status, scheduled_at, delivered_at)`
- `manufacturer_distributor_links(id, manufacturer_tenant_id, distributor_tenant_id, territory_json, status)`

### Platform operations

- `notifications(id, recipient_user_id, tenant_id, type, payload_json, read_at, created_at)`
- `notification_deliveries(id, notification_id, channel, provider, provider_reference, status, attempt_count, last_error)`
- `outbox_events(id, aggregate_type, aggregate_id, event_type, schema_version, payload_json, occurred_at, published_at)`
- `idempotency_records(id, scope, key, request_hash, response_status, response_json, expires_at)`

### Important database constraints

- Unique normalized email/phone according to account policy.
- Unique tenant slug.
- Unique membership per `(tenant_id, user_id)`.
- Unique SKU within its owner tenant where applicable.
- Unique café table number per café.
- Unique invoice number per café.
- Unique idempotency key per operation scope.
- Positive quantities/prices where business rules require them; allow signed values only in ledger movement tables.
- Debits equal credits for posted journal entries.
- Use foreign keys and restrictive deletes for financial/history records; archive or deactivate instead of cascading deletion.
- Add tenant-leading indexes for common tenant-scoped queries.

---

## 15. API conventions

### 15.1 Request and response

- JSON UTF-8.
- Consistent envelope for list responses:
  `{ "data": [], "page": { "nextCursor": null, "hasMore": false } }`
- Resource responses should include stable IDs, timestamps, and explicit status.
- Use ISO-8601 UTC timestamps; return tenant timezone separately for display.
- Money: decimal string plus ISO currency code, e.g. `{ "amount": "12.50", "currency": "EUR" }`.
- Quantities: decimal strings with unit IDs/keys.
- Use cursor pagination for large collections.
- Use PATCH for partial updates and explicit action endpoints for state transitions.
- Publish OpenAPI and typed frontend client contracts.

### 15.2 Error format

Use stable machine-readable error codes:

```json
{
  "error": {
    "code": "INVOICE_SHIFT_NOT_OPEN",
    "message": "An open cashier shift is required to record this payment.",
    "requestId": "req_..."
  }
}
```

Do not expose stack traces, SQL, secrets, or internal provider responses.

### 15.3 Idempotency and concurrency

Require idempotency keys for order submission, payment recording, refunds, inventory receipt/adjustment, and other non-repeatable financial/stock actions. Use database transactions and row-level locking/optimistic version checks for contested resources. Return the original result for a retried idempotent request.

### 15.4 Filtering and sorting

- Validate all query fields and sort keys against allowlists.
- Set sensible page-size limits.
- Avoid arbitrary client-provided SQL/order expressions.
- Use explicit date range and timezone semantics.
- Do not leak cross-tenant record existence through different error responses.

---

## 16. Security, privacy and operational requirements

Minimum launch controls:

- HTTPS everywhere; secure headers and restrictive CORS.
- Secret management outside source control.
- Password hashing, MFA/step-up for platform admins and sensitive finance actions.
- Rate limits and abuse protection for public forms/authentication.
- Input validation and output encoding.
- SQL injection prevention and parameterized queries.
- CSRF protection where applicable.
- Tenant-isolation tests for every module and role.
- Audit trails for permissions, identity decisions, pricing, stock, invoices, payments, refunds, shifts, and exports.
- Encrypted backups with tested restore procedure.
- Data retention/deletion policy and privacy request workflow.
- Private file storage, MIME/size validation, malware scanning where feasible, signed URLs.
- Dependency and container vulnerability scanning.
- No production secrets or real personal data in fixtures.
- Separate dev, test, staging, and production credentials/databases.
- No production data copied into test without anonymization.

Financial and inventory invariants must be enforced inside database transactions, not only in application UI validation.

---

## 17. Testing strategy and definition of done

### 17.1 Required test layers

1. **Unit:** calculations, permissions, state transitions, unit conversions, price rules.
2. **Integration:** repository/database behavior, transactions, outbox, idempotency.
3. **API:** request validation, response schemas, auth, role checks, pagination.
4. **Tenant isolation:** user from tenant A cannot read/write tenant B records, including guessed IDs.
5. **Workflow E2E:** onboarding → activation → verification → café setup → procurement → receiving → recipe → POS → payment → stock movement → shift close → report.
6. **Regression:** price snapshot immutability, refunds, partial fulfilment, duplicate requests, timezone boundaries.
7. **Security:** rate limits, session revocation, file access, privilege escalation, IDOR/BOLA, audit completeness.

### 17.2 Acceptance criteria for a module

A module is not complete until:

- API contract is documented and frontend types are aligned.
- Authorization is enforced on every read/write path.
- Tenant isolation is tested.
- Validation and business-state constraints are server-side.
- Writes are transactional and idempotent where required.
- Audit events exist for sensitive actions.
- Errors are stable and actionable.
- Unit and integration tests pass.
- Migrations and rollback/forward-fix plan are reviewed.
- Logs/metrics do not leak personal or financial secrets.

### 17.3 First end-to-end acceptance scenario

1. Admin approves a café application and provisions an owner invitation.
2. Owner activates account, completes required identity review, and accesses an empty tenant workspace.
3. Owner creates menu categories, ingredients, recipes, add-ons, staff, and tables.
4. Owner receives ingredients against a supplier purchase order; inventory ledger and balances update.
5. Cashier opens a shift and creates a pending invoice.
6. Cashier records payment; invoice/payment/shift assignment and recipe-based inventory consumption commit atomically.
7. Duplicate payment request with the same idempotency key does not double-charge or double-deduct stock.
8. Cashier closes shift; server computes expected cash and variance.
9. Owner/accountant sees dashboard and reports with correct date/timezone and no double-counting.
10. A user from another tenant cannot access any of these records.

---

## 18. Implementation roadmap

Prioritize a secure transactional core before building every dashboard.

### Phase 0 — Backend foundation

- Confirm framework/database/hosting decisions and write ADRs.
- Set up backend project, config validation, health/readiness endpoints.
- Configure PostgreSQL migrations, test database, CI, lint/type checks.
- Define OpenAPI generation, error format, request IDs, logging, secrets.
- Implement tenant context and authorization primitives.

**Exit gate:** CI and migrations work; tenant-isolation test harness exists.

### Phase 1 — Identity and café onboarding

- Users, sessions, memberships, roles, permissions.
- Café applications, admin review, tenant provisioning, one-time activation.
- Identity verification provider abstraction and audit.
- Invitation and notification delivery.

**Exit gate:** end-to-end onboarding with no localStorage credentials and server-enforced owner/staff access.

### Phase 2 — Café core operations

- Menu, categories, recipes, add-ons.
- Ingredient master and stock ledger.
- Tables, customers, staff.
- POS invoices, payments, refunds, shifts and closeouts.

**Exit gate:** first end-to-end café transaction passes with correct stock and cash invariants.

### Phase 3 — Procurement and marketplace

- Global/tenant catalog and units.
- Supplier profiles, offers and price lists.
- Purchase orders, fulfilment, receiving and returns.
- Café supplier discovery and enquiry/order flow.

**Exit gate:** supplier order can be accepted, fulfilled, received and reconciled into inventory.

### Phase 4 — Distributor and manufacturer workspaces

- Distributor customers, stock, order desk, delivery zones and dispatch.
- Manufacturer catalog, pricing, distributor links and fulfilment.
- Cross-workspace order lifecycle and status notifications.

**Exit gate:** manufacturer → distributor → café procurement lifecycle is traceable.

### Phase 5 — Accounting, reports and production readiness

- Expenses and operational finance summaries.
- Double-entry ledger if included in launch scope.
- Reports/exports, audit review, backups, restore drills, security tests.
- Load/performance tests and operational runbooks.

**Exit gate:** product owner, backend owner, and security/privacy reviewer sign off the release checklist.

---

## 19. Frontend integration contract

The current frontend contains local/demo preview behavior and existing API service layers. Backend integration should replace data adapters incrementally rather than coupling components directly to database-specific response shapes.

Frontend integration rules:

- Keep API base URL configurable through `VITE_API_BASE_URL`.
- Generate or maintain TypeScript request/response types from OpenAPI.
- Keep authentication/session handling centralized.
- Use RTK Query cache invalidation for mutations.
- Represent loading, empty, error, forbidden, and stale states.
- Do not silently fall back to demo data after an authenticated API failure; clearly mark demo mode.
- Remove localStorage as the authority for users, credentials, tenant membership, invoices, stock, payments, shifts, and identity review.
- Local persistence may remain for harmless UI preferences (sidebar state, theme, unsent draft text) only.
- Never assume the current frontend role selector is authorization.
- Preserve API compatibility by versioning breaking changes and documenting migrations.

The existing café-specific handoff is in `docs/cafe-onboarding-backend-handoff.md`. This ERP blueprint broadens that contract to the connected supplier/distributor/manufacturer workflows.

---

## 20. Open decisions for the product/backend owners

These require explicit agreement; do not silently invent them in code:

1. Backend framework and ORM.
2. Initial deployment region, data residency, backup retention and recovery targets.
3. Launch countries, currencies, tax/VAT rules, fiscal invoice requirements and legal entity model.
4. Whether café accounting v1 is operational bookkeeping or a full double-entry ledger.
5. Whether payments are recorded manually or integrated with specific payment providers.
6. Inventory costing method (weighted average, FIFO, or another policy) and negative-stock policy.
7. Supplier/distributor order acceptance, reservation, partial fulfilment and returns policy.
8. Identity verification provider and legally required data retention.
9. SMS/email providers, sender registration, consent and message templates.
10. Tenant plan/billing limits and subscription lifecycle.
11. Public catalog moderation and supplier verification rules.
12. Whether multi-location cafés and multi-register POS are part of v1.

Record each decision with owner, date, alternatives, and consequences in an ADR.

---

## 21. Suggested backend repository structure

Adapt to the chosen framework, but keep domain boundaries visible:

```text
backend/
  src/
    app/
      config/
      health/
      http/
      database/
      events/
    modules/
      auth/
      users/
      tenants/
      memberships/
      onboarding/
      identity/
      catalog/
      pricing/
      marketplace/
      procurement/
      distributors/
      manufacturers/
      cafes/
      menu/
      recipes/
      inventory/
      pos/
      shifts/
      accounting/
      notifications/
      reports/
      files/
      audit/
    shared/
      errors/
      validation/
      money/
      units/
      pagination/
      permissions/
  migrations/
  test/
    unit/
    integration/
    e2e/
  openapi/
  docs/
    adr/
  .env.example
  README.md
```

Keep controllers thin. Put business rules in application/domain services. Keep persistence behind repositories or module-owned data access. Avoid a giant shared service that every module imports.

---

## 22. Release checklist

- [ ] Backend stack and architecture decisions recorded.
- [ ] Database migrations and backups configured.
- [ ] Auth, session revocation, roles and permissions implemented.
- [ ] Tenant isolation verified with automated tests.
- [ ] Café onboarding and identity review implemented securely.
- [ ] Catalog, unit conversion and price versioning implemented.
- [ ] Procurement lifecycle and immutable order snapshots implemented.
- [ ] Café menu, recipes, inventory ledger and stock alerts implemented.
- [ ] POS payment/refund and cashier shift invariants implemented transactionally.
- [ ] Accounting scope and legal limitations clearly defined.
- [ ] Distributor and manufacturer workflows integrated.
- [ ] Notifications have retries, deduplication and delivery audit.
- [ ] Reports use authoritative data and explicit timezone/currency semantics.
- [ ] OpenAPI contract published and frontend types synchronized.
- [ ] CI, unit, integration, E2E and tenant-isolation tests pass.
- [ ] Security/privacy review and production runbooks approved.

**End of blueprint.**
