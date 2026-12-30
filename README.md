# RINNA

RINNA is a café-industry platform concept that brings together café operations and the supply chain around them. The repository currently contains a React/TypeScript frontend: a Persian RTL marketing site and a manufacturer workspace, with additional distributor and café workspace work developed in separate pull requests.

> **Project status:** frontend prototype / early product development. Do not treat demo data or the proposed API contract as production business records.

## Product direction

The intended product connects four workspaces:

- **Cafés:** menu and recipe management, ingredient costing, inventory, point of sale, staff and reporting.
- **Manufacturers:** product catalog, central price lists, distributor relationships and regional coverage.
- **Distributors:** customer and order management, stock, delivery operations and order history.
- **Suppliers:** product listings, availability, pricing and order fulfilment.

The long-term value is the workflow between these roles—for example, a manufacturer price update flowing through distributor purchasing costs into a café's recipe-cost calculations.

## Current repository scope

The default branch is not the complete product. On `main`, the primary implemented areas are:

- Persian, right-to-left public landing page.
- Marketplace and supplier showcase using API data with demo fallback.
- Lead/contact form wired to the café API service.
- Manufacturer dashboard and manufacturer API integration layer.
- Redux Toolkit state management and RTK Query API services.

Distributor operations and café workspace/POS implementations are being developed in separate pull requests. Check pull requests and their base branches before assuming those features are part of `main`.

## Technology

- React 18
- TypeScript 5.7
- Vite 6
- Redux Toolkit and RTK Query
- React Redux
- Lucide React
- CSS (including RTL/Persian presentation)

## Getting started

Requirements: Node.js compatible with Vite 6 and npm.

```bash
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite.

Create a local `.env` file if you have a running API:

```env
VITE_API_BASE_URL=http://localhost:8000
```

The backend mounts each app at its own root and does not use a shared `/api/v1` prefix. If `VITE_API_BASE_URL` is not set, the frontend falls back to same-origin requests that the Vite development proxy forwards to the backend. The Django backend lives in `backend/` and must be running separately. Some screens may show visibly disclosed sample/demo data when API data is unavailable.

## Run with Docker Compose

Requirements: Docker with the Compose plugin.

```bash
cp .env.example .env
# set DJANGO_SECRET_KEY and POSTGRES_PASSWORD in .env
docker compose up -d --build
```

Open `http://localhost:8080`. The stack has three services: `web` (nginx serving the built frontend and proxying API prefixes to the backend), `backend` (Django on gunicorn; runs `collectstatic` and `migrate` at start) and `db` (PostgreSQL with a persistent volume). Only `web` publishes a port (`WEB_PORT`, default `8080`). Uploaded media and Django static files are kept in shared named volumes between `backend` and `web`.

Stop with `docker compose down` (add `-v` to also remove the database volume).

## Available scripts

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start the Vite development server |
| `npm run build` | Run TypeScript project build checks and create the production bundle |
| `npm run preview` | Preview the production build locally |

There is currently no test script defined in `package.json`.

## Repository layout

- `frontend/` — تمام کد و فایل‌های اجرایی فرانت‌اند (React، TypeScript، Vite، فایل‌های public و package manifests).
- `backend/` — پیاده‌سازی و تنظیمات بک‌اند.
- `docs/` — قراردادها و اسناد مشترک محصول و بک‌اند.

## Application entry points

- `frontend/src/main.tsx` — React entry point and Redux provider.
- `frontend/src/App.tsx` — top-level page selection.
- `frontend/src/components/` — landing page and manufacturer UI components.
- `frontend/src/services/cafeApiClient.ts` - authenticated backend API client.
- `frontend/src/services/manufacturerApi.ts` — manufacturer API definitions and data types.
- `frontend/src/store/` — Redux store, hooks and UI state.
- `frontend/src/data/` — demo/reference data.
- `docs/manufacturer-api.md` — proposed manufacturer API contract.

مسیرهای پنل‌ها در `frontend/src/App.tsx` تعریف شده‌اند. مدیریت محصولات، افزودنی‌ها و مواد اولیه کافه در فضای یکپارچه «مدیریت منو» قرار دارد.

## API and data boundaries

The backend serves each app from the root without a shared `/api/v1` prefix; configure `VITE_API_BASE_URL=http://localhost:8000` or rely on the Vite development proxy. The manufacturer API documentation describes a proposed contract; it is not evidence that the corresponding backend endpoints are deployed.

Before production use, the project still needs a real backend and database, authentication, server-side role/tenant authorization, validated order and inventory workflows, secure handling of user data, and automated integration tests. Demo values must be visibly distinguished from live values.

## Development priorities

1. Stabilize the pull-request/branch integration plan and choose the canonical café workspace implementation.
2. Add a proper router and define the route map for each workspace.
3. Implement backend authentication, authorization and tenant isolation before exposing real business data.
4. Implement and test core transactional workflows: catalog/pricing, orders, inventory and recipe costing.
5. Add automated checks (type/build, unit tests and integration tests) to CI.
6. Replace placeholder links/actions and demo fallbacks before production release.

## Contribution notes

- Keep API contracts and frontend types in sync with the backend.
- Do not commit secrets or local `.env` files.
- Preserve price snapshots on orders; historical orders must not silently change when a catalog price changes.
- Treat role selection in a UI as presentation only, never as authorization.
- Label demo data clearly and never mix it with production records.
