# RINNA — Backend Development Priorities for MVP Launch

**Target:** Get the first usable version of Rinna deployed on the hosting environment and start operating with real users as early as safely possible.  
**Audience:** Backend developer / technical lead  
**Repository branch:** `backend`  
**Status:** Implementation roadmap and release gate

---

## 1. Product decision: launch a small, reliable MVP

The immediate goal is **not** to finish every planned ERP feature. The goal is to make the public site, Coffee Market, partner onboarding, and the minimum operational panels work with real server-side data.

Prioritize in this order:

1. Security and deployment foundations.
2. Authentication, OTP, roles, and account approval.
3. Persistent core data and admin controls.
4. Coffee Market catalog and a complete basic order lifecycle.
5. Minimum cafe operations required to fulfil orders and record sales.
6. Roastery owner operations required to publish and fulfil products.
7. Monitoring, backups, and production hardening.

Anything not required for a real user to register, sign in, browse, place an order, or for an operator to process that order should be deferred unless it is a security or legal requirement.

## 2. P0 — Release blockers (must be done before public launch)

### P0.1 Backend foundation and deployment configuration

- [ ] Choose and document the backend framework/runtime and supported version.
- [ ] Configure production database, migrations, connection pooling, and environment variables.
- [ ] Keep secrets out of Git; provide a committed `.env.example` with names only.
- [ ] Configure separate development, test/staging, and production environments.
- [ ] Add structured logs, request IDs, health/readiness endpoints, and centralized error handling.
- [ ] Configure CORS for the real frontend domain only.
- [ ] Enforce HTTPS, secure headers, request size limits, and sensible API rate limits.
- [ ] Add automated database backup and a tested restore procedure.
- [ ] Add CI checks for lint/typecheck/tests/migrations and a repeatable deployment process.
- [ ] Document how to run migrations and roll back a failed deployment.

**Minimum endpoints:** `GET /health`, `GET /ready`, and a version endpoint such as `GET /api/version`.

### P0.2 Authentication, OTP, and authorization

The current frontend OTP is a demo: the fixed code `1111` and browser storage markers are not production authentication.

- [ ] Implement server-side login and registration.
- [ ] Implement real OTP challenge creation, delivery, expiry, resend, attempt limits, and one-time verification.
- [ ] Issue a secure server session (prefer HttpOnly, Secure, SameSite cookies) only after OTP succeeds.
- [ ] Implement logout, session expiry, refresh/re-authentication policy, and revoked-session handling.
- [ ] Enforce role-based authorization on every protected endpoint.
- [ ] Enforce tenant/ownership checks in the database query layer; never trust a client-supplied owner, cafe, or roastery ID.
- [ ] Normalize and uniquely validate phone numbers.
- [ ] Add rate limits and generic public errors to reduce account/phone enumeration.
- [ ] Remove the hardcoded `1111` flow and localStorage/sessionStorage auth markers from production.

**Initial roles:** `admin`, `buyer`, `cafe_owner`, `cafe_staff`, `roastery_owner`. Keep permissions narrow; do not build a complex permission editor for MVP.

**Required flow:** credentials/registration → pending OTP challenge → OTP verification → server session → role-authorized destination.

### P0.3 Admin approval and partner onboarding

- [ ] Persist cafe and roastery partnership requests.
- [ ] Store applicant name, business name, phone, city, submitted time, and status.
- [ ] Provide admin list/detail endpoints with pagination and filters.
- [ ] Allow authorized admins to approve or reject a request with an optional reason.
- [ ] On approval, create/activate the correct business tenant and bind the owner account.
- [ ] Allow admin to suspend/reactivate an account or business.
- [ ] Record who performed each decision and when (audit trail).
- [ ] Do not grant a business workspace merely because a request was submitted.

**Suggested endpoints:**
- `POST /api/partnership-requests` (or separate cafe/roastery routes)
- `GET /api/admin/partnership-requests`
- `GET /api/admin/partnership-requests/:id`
- `POST /api/admin/partnership-requests/:id/approve`
- `POST /api/admin/partnership-requests/:id/reject`

### P0.4 Database-backed core entities

Create migrations, foreign keys, indexes, timestamps, and validation for at least:

- Users and sessions/OTP challenges
- Roles or role assignments
- Cafe tenants and cafe staff memberships
- Roastery tenants and owner membership
- Partnership requests and admin audit events
- Product categories and products
- Product images/media references
- Orders and order lines
- Addresses/contact details needed for fulfilment
- Payment records or payment status records
- Inventory items and stock movements (at least for roastery stock)
- Cafe invoices and invoice lines if cashier operations are part of launch

Use UUIDs (or another consistent non-guessable identifier). Store money as integer minor units, never floating-point values. Add database constraints for critical invariants, not only frontend validation.

## 3. P1 — Minimum real business workflow

### P1.1 Coffee Market: browse and order

This is the minimum path to start marketplace activity.

- [ ] Public product/category listing with search, filters, pagination, and active-only visibility.
- [ ] Product detail endpoint with price, package size, roastery, availability, and product status.
- [ ] Cart validation on the server at checkout; never trust client prices or totals.
- [ ] Create order and immutable order-line snapshots in a database transaction.
- [ ] Validate stock/availability and prevent overselling (or explicitly allow backorders).
- [ ] Persist customer contact and delivery/pickup information.
- [ ] Persist payment method and payment status.
- [ ] Provide order confirmation and order history for the buyer.
- [ ] Provide admin/operator order list and status updates.
- [ ] Notify the buyer about order creation and important status changes (email/SMS can be a later delivery channel if the order is visible in the account/admin panel).

**Suggested endpoints:**
- `GET /api/market/categories`
- `GET /api/market/products`
- `GET /api/market/products/:id`
- `POST /api/orders`
- `GET /api/orders/me`
- `GET /api/orders/:id`
- `GET /api/admin/orders`
- `PATCH /api/admin/orders/:id/status`

**Payment scope for first launch:** If online payment gateway credentials/integration are not ready, launch with an explicitly supported manual payment or pay-on-delivery workflow, where operationally appropriate. Never display an online payment as successful unless the gateway confirms it server-to-server.

### P1.2 Roastery owner MVP

The existing frontend workspace has Overview, Products, Inventory, Orders, and Profile sections. Replace its localStorage demo repository with API calls.

- [ ] Read/update the authenticated owner's roastery profile.
- [ ] Create, edit, search, draft, activate, and archive products.
- [ ] Only approved/active roasteries may publish active marketplace products.
- [ ] Enforce SKU uniqueness within a roastery.
- [ ] Read inventory and record adjustments as immutable stock movements.
- [ ] Show low-stock warnings from server-calculated values.
- [ ] List wholesale orders for the authenticated roastery only.
- [ ] Allow only permitted order status transitions.
- [ ] Calculate dashboard summary from persisted records.

**API contract:** See `docs/roastery-mvp-architecture.md` and `docs/roastery-partnership-otp-contract.md`. These contracts should be reconciled with the final shared API conventions before implementation.

### P1.3 Cafe owner and cashier: launch-minimum scope

Do not attempt to implement the entire cafe ERP before launch. Implement only what is required for a cafe to manage its menu and record/fulfil a basic sale.

- [ ] Cafe profile and tenant-scoped settings.
- [ ] Owner/staff authentication and role checks.
- [ ] Menu categories and products with active/draft state.
- [ ] Product price and availability validation on the server.
- [ ] Basic cashier invoice creation with invoice lines, quantities, discounts (if enabled), payment type, totals, and status.
- [ ] Atomic invoice creation so duplicate submissions do not create duplicate sales.
- [ ] Persist invoice/payment records and provide invoice detail/history.
- [ ] Basic daily sales and invoice count summary.
- [ ] Basic low-stock/material warning only if stock is actually maintained by the cafe.
- [ ] Audit who created/voided an invoice; restrict void/refund permissions.

**Defer:** advanced accounting, payroll, multi-branch consolidation, complex recipe costing, advanced reports, automated supplier purchasing, and deep ERP integrations. Add recipe/BOM and ingredient deduction only if it is essential to the first cafes' actual workflow; otherwise deliver it as the next milestone.

## 4. P2 — Important, but not required to start operating

- [ ] Online payment gateway and automated refunds.
- [ ] SMS provider integration for OTP and transactional notifications (OTP itself remains P0; if SMS provider is unavailable, choose a secure supported delivery channel before public authentication).
- [ ] Full cafe recipe/BOM, ingredient consumption, wastage, and purchase workflows.
- [ ] Accountant panel and advanced financial reports.
- [ ] Roastery multi-user roles (production, sales, warehouse).
- [ ] Advanced stock reservations, batch/lot tracking, expiry, and production planning.
- [ ] Coupons, loyalty, reviews, advanced recommendations, and marketing automation.
- [ ] Exportable reports and analytics.
- [ ] Automated shipping/carrier integration.
- [ ] Multi-language and multi-currency enhancements beyond what the initial launch requires.

## 5. P3 — Explicitly defer

Do not block the first deployment on these:

- Complex ERP workflows and configurable workflow builders.
- Advanced BI dashboards and custom report designers.
- Multi-warehouse and multi-location stock optimization.
- Automated accounting integrations.
- AI recommendations and forecasting.
- Full supplier/procurement ecosystem.
- Fine-grained custom roles and permission management UI.
- Native mobile apps.

## 6. Cross-cutting engineering requirements

These apply to every phase:

- **Validation:** validate all inputs server-side; return consistent errors such as `{ code, message, field_errors }`.
- **Authorization:** test both role access and tenant isolation for every resource.
- **Transactions:** use database transactions for order, invoice, payment, and stock-changing operations.
- **Idempotency:** support idempotency keys for checkout/payment callbacks and invoice creation where duplicate requests are possible.
- **Auditability:** record sensitive admin actions, account status changes, order status changes, invoice voids, and inventory adjustments.
- **Pagination:** all potentially large lists must be paginated and have bounded page sizes.
- **Time:** store timestamps in UTC and format for the user's locale in the frontend.
- **Money:** integer minor units plus an explicit currency code.
- **API documentation:** publish an OpenAPI specification and keep request/response examples current.
- **Testing:** unit tests for business rules; integration tests for auth, permissions, tenant isolation, orders, invoices, and stock.
- **Data safety:** never seed demo users or demo OTP credentials into production.

## 7. Recommended implementation sequence

| Order | Work package | Why it comes now | Exit condition |
|---|---|---|---|
| 1 | Backend skeleton, database, migrations, environments, health checks | Everything else depends on it | Staging API deploys and connects to DB |
| 2 | Shared auth, OTP, sessions, roles, tenant guards | Prevents unsafe access to real data | All roles can sign in; unauthorized/foreign-tenant requests fail |
| 3 | Admin + cafe/roastery onboarding | Operators need to approve real businesses | Request can be submitted, reviewed, approved/rejected |
| 4 | Products/categories + roastery product publishing | Marketplace needs real catalog data | Approved roastery can publish; public can browse active products |
| 5 | Buyer checkout + order management | Enables first real commercial activity | Buyer order is persisted and admin/roastery can process it |
| 6 | Cafe menu + basic cashier invoice | Enables the first cafe workflow | Cafe can record and retrieve a real invoice |
| 7 | Production hardening + frontend API integration | Makes the release dependable | Acceptance checklist below passes on staging |

If the first launch is marketplace-only, ship packages 1–5 first and move cafe cashier package 6 to the next release. If the first launch depends on cafes taking in-person sales, package 6 becomes a release blocker for those cafes, but should not delay unrelated marketplace functionality.

## 8. First deploy: release checklist

### Functional
- [ ] Public homepage and marketplace load from production domain.
- [ ] Real user can register/sign in and complete OTP.
- [ ] Buyer can browse current products and submit an order.
- [ ] Admin can review partner requests and manage orders.
- [ ] Approved roastery owner can manage products and view relevant orders.
- [ ] Cafe owner/staff can access only their own cafe; cashier can create and retrieve invoices if cafe POS is included in launch.
- [ ] Empty states and server errors are handled without exposing stack traces.

### Security
- [ ] No fixed OTP such as `1111` in production.
- [ ] No demo localStorage marker grants access to protected pages or APIs.
- [ ] All private API routes enforce authentication, role, and tenant ownership.
- [ ] Passwords are securely hashed; secrets are stored outside the repository.
- [ ] Rate limits, HTTPS, secure cookies, and CORS are configured.
- [ ] Admin actions and sensitive financial/stock changes are auditable.

### Operations
- [ ] Production database backup is scheduled and restore has been tested.
- [ ] Logs and health checks are available.
- [ ] Database migrations have been run successfully on staging and production.
- [ ] A rollback/recovery procedure exists.
- [ ] A real staging smoke test has been completed before DNS/public launch.

## 9. Definition of MVP success

Rinna v1 is ready to go live when a real buyer can discover a real product and place an order, an authorized operator can process that order, and approved business owners can manage only their own data—without relying on frontend demo storage or fixed test credentials.

**Guiding rule:** prioritize the shortest secure path to the first real transaction. Do not spend the launch window polishing advanced ERP features while authentication, persistence, approval, catalog, and order processing remain incomplete.
