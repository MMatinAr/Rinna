# Cafe onboarding frontend handoff

## Scope implemented in this branch

The frontend now contains a cafe-only cooperation request form, an admin inbox for reviewing requests, manual cafe account provisioning, a cafe owner/staff route shell, owner identity-submission UI, and owner-managed accountant/cashier accounts.

All browser persistence in this branch is a **local frontend preview**. It is not production authentication or cross-device storage. The backend must replace the local adapters before launch.

## Frontend preview flow

1. The homepage `ContactCTA` collects cafe name, owner full name, mobile number, and city.
2. `submitCafeRequest` stores a request in browser storage and emits `rinna-cafe-onboarding-updated`.
3. Admin > Commerce & Supply > Cafe cooperation requests shows pending requests and a pending-count badge.
4. Admin can reject a request or approve it by entering a cafe slug and owner username, then generating a temporary password.
5. A provisioned owner route is `/:cafeSlug/:ownerUsername`.
6. Owner signs in, submits identity fields, and sees a pending-review screen. Admin can approve the identity preview from the account list.
7. Once approved, the owner gets an empty workspace (no seeded orders, invoices, sales, customers, or demo menu records).
8. Owner can change username/password and create accountant/cashier users with individual usernames, generated passwords, active flags, and routes `/:cafeSlug/:staffUsername`.

The legacy `/cafe` workspace is retained for backward-compatible preview; provisioned cafe accounts use the new two-segment route.

## Browser storage keys (temporary only)

- `rinna-cafe-cooperation-requests-v1`
- `rinna-cafe-accounts-v1`

The data module is `src/data/cafeOnboarding.ts`. Replace its localStorage functions with API calls and keep UI components independent from storage details.

## Proposed backend API contract

### Public cooperation requests

- `POST /api/v1/cafe-cooperation-requests`
  - Request: `{ cafeName, ownerName, phone, city }`
  - Response: `{ id, status: "pending", createdAt }`
  - Validate and normalize mobile numbers server-side; rate-limit and add spam protection.
- `GET /api/v1/admin/cafe-cooperation-requests?status=pending`
  - Admin-only; return paginated request records.
- `PATCH /api/v1/admin/cafe-cooperation-requests/:requestId`
  - Request: `{ status: "approved" | "rejected", reviewNote? }`
  - Admin-only; audit every decision.

### Manual owner provisioning

- `POST /api/v1/admin/cafe-cooperation-requests/:requestId/provision`
  - Request: `{ slug, username }` (the server creates the cafe tenant from the approved request and generates a one-time activation credential or invitation).
  - Response should return `cafeId` and a one-time activation URL, not a reusable plaintext password.
  - Enforce unique slug and username, reserve platform/system routes, and record the admin actor.
- `POST /api/v1/auth/activate`
  - Request: `{ token, newPassword }`
  - Atomically consume a short-lived, single-use token; store only a strong password hash.
- `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `POST /api/v1/auth/refresh`
  - Use secure, HttpOnly, SameSite cookies (or the platform's approved session strategy), CSRF protection where applicable, throttling, and session revocation.
- `GET /api/v1/cafes/:cafeId/me`
  - Return the authenticated user's role, cafe membership, and permissions. Never infer authorization from the URL.
- `PATCH /api/v1/cafes/:cafeId/owner-credentials`
  - Authenticated owner; require current password or step-up verification, validate uniqueness, rotate sessions as appropriate.

### Identity verification

- `POST /api/v1/cafes/:cafeId/identity-verification`
  - Authenticated owner; accept only the required identity attributes/documents over TLS.
  - Do not persist national ID or document data in browser storage or application logs.
- `GET /api/v1/admin/cafe-identity-verifications?status=pending`
- `PATCH /api/v1/admin/cafe-identity-verifications/:verificationId`
  - Admin/authorized verifier; approve or reject with reason and audit trail.
- The frontend's current national-ID input is only a visual contract; only the last four digits are retained in the local preview for admin review. Actual verification must use the approved provider and applicable privacy/retention rules. The full national ID/document must be transmitted directly to the backend over TLS and must never be retained in browser storage or logs.

### Staff accounts

- `POST /api/v1/cafes/:cafeId/staff`
  - Owner-only; request: `{ fullName, username, role: "accountant" | "cashier" }`.
  - Server creates a one-time activation invitation; never accept or store an owner-supplied plaintext password as the permanent credential.
- `GET /api/v1/cafes/:cafeId/staff`
- `PATCH /api/v1/cafes/:cafeId/staff/:staffId`
  - Update permitted profile/active state; role changes must be permission-checked.
- `DELETE /api/v1/cafes/:cafeId/staff/:staffId`
  - Prefer soft-deactivation/revocation and audit rather than destructive deletion.
- Accountant/cashier route access must be authorized from the authenticated membership, with tenant isolation enforced on every API request.

### Notifications and SMS

- Emit a backend event when a cooperation request is created; surface it through the admin notification feed or WebSocket/SSE.
- Send SMS only after the backend confirms the request/activation workflow.
- Do not send reusable plaintext passwords by SMS. Send a short-lived activation link; the recipient sets their own password. SMS provider credentials and templates belong on the server.

## Security and production blockers

- The current localStorage preview stores account passwords in plaintext to make the UI flow testable. This must be removed before production.
- Browser storage is user-controlled and shared only within the same browser profile; it is not a notification system or source of truth.
- Admin pages currently have no real server-side admin authorization.
- All slug/username uniqueness, role checks, identity status, account activation, audit logging, session management, and tenant boundaries must be enforced server-side.
- Never trust a path segment, hidden UI, or client-side role flag as authorization.
## Tenant workspace integration update

The provisioned `/:cafeSlug/:username` owner/staff portal now mounts the full legacy CafeWorkspace feature set after the owner identity gate. Workspace browser data keys are namespaced by cafe slug to prevent cafes sharing one browser profile from overwriting each other's menu, sales, expenses, inventory, theme, and settings. Provisioned tenants start with empty menu, add-ons, inventory, procurement orders, sales, and expenses; the legacy `/cafe` preview keeps its original demo seed data for backward compatibility. Owner/staff route roles are fixed by the provisioned account rather than the legacy role switch. The owner returns to the dedicated staff and credential management screens through workspace shortcuts.

This remains a localStorage-only frontend preview. Tenant namespacing is not a security boundary; the backend must enforce tenant isolation and all role permissions server-side. Staff activation, password handling, and credential changes must be implemented through authenticated backend APIs before production.


## Workspace analytics, recipes, public menu and POS backend contract

All endpoints must derive cafeId from the authenticated membership and enforce tenant isolation and role permissions server-side.

### Dashboard and reports
- GET /api/v1/cafes/:cafeId/dashboard?from=&to=: paid sales totals, paid/pending invoice counts, expense totals, average ticket, payment-method aggregates, latest invoices and low-stock ingredients.
- GET /api/v1/cafes/:cafeId/reports?from=&to=&groupBy=day|week|month: revenue, discounts, expenses, cost of goods, gross margin, payment breakdown and invoice rows. Define timezone and date boundaries consistently.

### Menu, recipes and inventory
- GET|POST|PATCH|DELETE /api/v1/cafes/:cafeId/menu-items: products, categories, active status, prices, descriptions, recipe lines and attached add-ons.
- GET|POST|PATCH|DELETE /api/v1/cafes/:cafeId/add-ons: add-on active status, price and recipe lines. Inactive add-ons must not be selectable in POS or shown publicly.
- GET|POST|PATCH /api/v1/cafes/:cafeId/inventory: ingredient identity, canonical unit, on-hand quantity, reorder threshold and stock movements.
- POST /api/v1/cafes/:cafeId/inventory/recipe-materials: idempotently upsert ingredient references from product/add-on recipes. Newly created ingredients start with zero stock; never invent an on-hand quantity.
- GET|PUT /api/v1/public/cafes/:slug/menu: public read-only menu payload with active items, category order, descriptions, prices, availability and approved theme settings.
- POST /api/v1/cafes/:cafeId/menu/publication: owner-only publish/unpublish operation returning a stable public URL and publication version. QR generation must encode that URL.
- GET|POST|PATCH /api/v1/cafes/:cafeId/staff: owner-only staff profile, role and active-state updates. Credential rotation must use a secure password/activation flow and never expose password hashes.

### POS and invoice APIs
- POST /api/v1/cafes/:cafeId/invoices: create a pending invoice with human-readable number, title/customer, order type/table, item rows, nested add-ons, quantities, subtotal, discount type (amount or percent), discount amount and total. Recalculate every price and total on the server.
- GET /api/v1/cafes/:cafeId/invoices?status=pending|paid&limit=10: pending invoices, paid invoices and latest ten invoices with stable sorting.
- PATCH /api/v1/cafes/:cafeId/invoices/:invoiceId/payment: record payment method and server timestamp. Require an idempotency key and transaction boundary to prevent duplicate payment.
- PATCH /api/v1/cafes/:cafeId/invoices/:invoiceId: permit edits only while pending and audit changes.
- GET /api/v1/cafes/:cafeId/customers?query=: return a small, permission-scoped autocomplete result without exposing unnecessary personal data.

### Inventory and accounting invariants
- On successful payment/fulfilment, deduct product recipe ingredients multiplied by item quantity, plus selected add-on recipe ingredients multiplied by add-on quantity.
- Reject or explicitly allow negative stock according to a cafe setting; record each movement with invoice, user and timestamp references.
- Validate discounts server-side: percentage is 0–100, fixed discounts cannot exceed subtotal, and final total cannot be negative.
- Pending invoices must not count as paid revenue or consume stock before the configured payment/fulfilment event.
- Store payment method, payment status, paidAt, cashier identity and immutable invoice-line snapshots so later menu-price edits cannot rewrite historical invoices.

The current frontend remains a localStorage preview. These contracts are implementation requirements for the backend handoff, not claims that server endpoints already exist.


## Table management and cashier shift closeout

The frontend preview now supports owner-defined cafe tables and cashier shift summaries. These are local browser records only and must be replaced with transactional backend persistence before production.

### Cafe tables
- `GET /api/v1/cafes/:cafeId/tables`
- `POST /api/v1/cafes/:cafeId/tables` with `{ number, name }`; enforce unique table numbers per cafe.
- `PATCH /api/v1/cafes/:cafeId/tables/:tableId` for name/number changes.
- `DELETE /api/v1/cafes/:cafeId/tables/:tableId` should reject deletion when open invoices reference the table, or archive it while preserving invoice snapshots.
- POS table options must come from the cafe's configured table list; never fabricate a fixed set of tables.

### Cashier shifts
- `POST /api/v1/cafes/:cafeId/shifts` opens a shift and records cashier identity, server start timestamp, opening cash float, and device/register identifier.
- `GET /api/v1/cafes/:cafeId/shifts?from=&to=&status=` returns shifts and their invoice/payment aggregates for authorized owners/accountants.
- `POST /api/v1/cafes/:cafeId/shifts/:shiftId/close` closes the active cashier shift. Request should include counted cash, card-terminal batch totals/reference, transfer totals, notes, and the cashier's declaration. Server computes expected totals from payments actually posted during the shift and stores variance; it must not trust client-calculated totals.
- Each successful invoice payment must be atomically assigned to exactly one open shift and record cashier, payment method, paid timestamp, invoice ID, amount, and idempotency key. A pending invoice created on one shift but paid on another belongs to the shift in which payment is accepted.
- A closed shift is immutable. Corrections require a separate audited adjustment record; do not reopen or overwrite the original closeout.
- `POST /api/v1/cafes/:cafeId/cash-register/final-close` creates the daily final register close only after all shifts for the business date are closed. It aggregates shift totals, invoice counts, cash/card/transfer/online payment totals, counted cash, variance, refunds, discounts, and adjustment entries.
- `GET /api/v1/cafes/:cafeId/cash-register/closeouts?from=&to=` exposes daily final closeouts to owners and permitted accountants. Dashboard and reports must show both individual shift summaries and the daily final total without double-counting final-close records as sales.
- Shift boundaries use the cafe's configured timezone. Use server timestamps, atomic transactions, tenant isolation, role checks, audit logs, and idempotency. Client localStorage data is never authoritative for financial closeout.

### Recommended closeout fields
- Shift: `id, cafeId, cashierId, startedAt, endedAt, status, invoiceCount, grossSales, discounts, refunds, netSales, paymentTotals, openingCash, expectedCash, countedCash, cashVariance, notes`.
- Daily close: `businessDate, shiftIds, invoiceCount, netSales, paymentTotals, openingCashTotal, expectedCash, countedCash, cashVariance, refunds, discounts, adjustments, closedBy, closedAt`.
- Include per-method amounts for cash, POS terminal, card-to-card transfer, and delivery/online providers. Distinguish gross sales, discounts, refunds, and net receipts.


Frontend preview storage for the latest cashier workflow is namespaced under `rinna-cafe:<slug>:` and currently includes `rinna-cafe-tables`, `rinna-cafe-shifts`, and `pending-invoices`. These keys are temporary UI state only; the backend must be authoritative and should not import or trust these browser records as financial data.

## Role workspace UX revision (2026-11-30)
- The accountant role now lands on a dedicated financial overview with today's revenue, expenses, net balance, payment-method breakdown, recent invoices, and low-stock alerts. The accounting ledger remains a separate destination.
- The cashier role has a separate shift-management destination. Shift start, handover, and daily final close are no longer rendered inside the POS screen.
- POS requires an explicitly open shift before starting a new invoice or confirming payment. The cashier can navigate to shift management from the POS header.
- Shift handover derives expected cash from invoices paid with the `cash` payment method. There is no manual "cash sales" input; payment-method totals are aggregated from paid invoices.
- POS add-ons are item-scoped. The global "apply to all/future items" behavior has been removed. The item add-on picker is a larger searchable modal and changes only the selected cart line.
- Pending invoices now follow the POS page heading and preview notice; they are not promoted above the page header.
- The sidebar itself scrolls as one surface so the navigation and account controls remain reachable.
- All of the above remains frontend/localStorage preview behavior. The backend must own shift lifecycle, invoice/payment records, authorization, cash reconciliation, and tenant scoping in production.
