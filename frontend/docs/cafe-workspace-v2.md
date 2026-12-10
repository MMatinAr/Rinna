# RINNA Cafe Workspace v2

## Product decisions
- Cafe onboarding starts with the cafe name; owner is the first workspace role.
- Roles: owner, accountant (fixed finance scope), cashier.
- Supplier procurement orders are separate from customer/POS orders.
- Cashier sales channels: card terminal, card-to-card, cash, and SnappFood.
- All cafe-facing UI is mobile-first and supports light/dark themes.
- The cafe chooses its own brand color. The picker is custom (preset palette + hue control + HEX field), not the browser color input.
- All select controls use the custom dropdown component.

## Navigation
Owner: Home, Reports, Menu Management, Inventory & Ingredients, Users, Digital Menu, Cafe Orders, Settings.
Accountant: Accounting, Inventory (read-only), Supplier Orders (read-only).
Cashier: POS (order entry and checkout).

## Menu management
- One editor owns product details, sale price, recipe ingredients, and cost inputs.
- Product list supports search, category filter, multi-select, and bulk add-on assignment.
- Each product supports add-ons (e.g. cookie, truffle, chocolate, syrup, extra shot, oat milk).
- A starter catalog contains 100 templates across 10 categories. Templates are opt-in by category or as a full library; they do not silently become active menu items.
- OCR flow uses Tesseract.js from a CDN with Persian and English language packs. Extracted lines remain editable and are imported as inactive drafts; the owner must review names, set prices/recipes, and activate them.
- OCR requires a network connection to load the OCR engine/language data. Failures are surfaced; no fake scan results are shown.

## Data and integration boundary
- This is a frontend prototype. The menu, cafe name, theme, and brand color are stored in browser localStorage.
- Dashboard, sales, inventory, users, supplier orders, and POS examples are explicitly demo/sample data.
- The POS action does not process money or write a real invoice. SnappFood is a manually represented sales channel, not a live integration.
- The current frontend does not implement real authentication or server-side authorization. Role switching is a UI preview only.
- Before production, enforce tenant isolation and role permissions in the backend; persist immutable invoice/payment events; derive stock movements from finalized invoices and recipe versions; and connect supplier orders to the RINNA marketplace APIs.
- Future API adapters should replace local/demo data without changing the page-level UI contracts.

## Validation notes
- Build and browser tests were not run in this environment because the execution container could not resolve github.com. Run `npm ci`, `npm run build`, then manually verify /cafe at 360px, 390px, 768px, and desktop widths.


## Accountant and cashier handoff scope

### Accountant workspace
- Dedicated accounting navigation entry, separate from the owner home dashboard.
- Finance overview calculated from locally recorded cashier invoices and accountant-entered expenses.
- Sales ledger with date filter and CSV export.
- Expense ledger with categories (ingredients, payroll, rent, utilities, repairs, other).
- Cash reconciliation compares expected cash tender against the amount counted by the accountant.
- Accountant can view inventory and supplier procurement orders, but cannot change stock quantities or advance supplier-order statuses in this UI.
- Accountant cannot access owner-only menu, staff, digital menu, or workspace settings.

### Cashier workspace
- Product search and category filtering; add items and change quantities in the active cart.
- Order type: dine-in/table, takeaway, or delivery. Table selection is shown only for dine-in.
- Optional customer name, manual discount amount, and payment method (terminal, card-to-card, cash, SnappFood).
- Completing checkout stores a demo invoice in local browser storage and makes it visible in the accountant ledger.
- The UI does not charge a card, issue a legally valid fiscal receipt, or integrate with SnappFood.

### Frontend data keys
- `rinna-cafe-sales`: demo invoices created by the cashier.
- `rinna-cafe-expenses`: expenses entered by the accountant.
- These keys are local-browser prototype storage only; they are not shared between devices or users and must be replaced by authenticated API persistence.

### Backend API requirements for these roles
- Cashier: create draft invoice, add/update/remove invoice lines, validate active menu price server-side, apply permission-checked discounts, finalize invoice, record payment method/reference, retrieve open orders and invoice history.
- Accountant: list invoices with date/payment/status filters, read immutable invoice/payment details, create/list/correct expenses with audit trail, retrieve cash-session totals, submit cash reconciliation and close a shift.
- Permissions: cashier cannot edit menu/catalog prices or read profit/expense reports unless explicitly granted; accountant is read-only for catalog/inventory and cannot finalize POS sales; all permissions must be enforced server-side.
- Money values must be stored as integer minor units with an explicit currency and consistent unit agreement. Invoice line price and tax/discount snapshots must be immutable after finalization.
- Stock deductions and recipe-cost snapshots should be derived server-side from finalized invoice events, not trusted from browser state.

All of the above remains a frontend prototype using localStorage. The UI role switch is a preview mechanism, not authentication or authorization.
