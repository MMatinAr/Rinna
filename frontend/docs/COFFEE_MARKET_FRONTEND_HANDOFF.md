# RINNA Coffee Market — Frontend / Backend Handoff

Status: frontend routes connected to the Django backend; backend apps are mounted at their own roots and no shared `/api/v1` prefix is used.
Frontend branch: backend
Backend branch: backend
API base URL: `http://localhost:8000` through `VITE_API_BASE_URL` (without any `/api/v1` prefix)

## 1. Product boundary

Coffee Market is a dedicated RINNA vertical, not a general wholesale marketplace.

- Only coffee products are listed.
- Only verified/approved roasteries may publish offers and seller profiles.
- No distributor, grocery, equipment, dairy, bakery, or other seller category is allowed.
- The homepage section is an introduction and a single primary CTA into /coffeeMarket; it must not render a product catalogue or shopping filters.
- Future product verticals must be separate modules/routes and must not broaden Coffee Market's taxonomy.

## 2. Implemented frontend routes

| Route | Purpose |
| --- | --- |
| /coffeeMarket | Coffee landing + product discovery/listing |
| /coffeeMarket/search?q= | Search results |
| /coffeeMarket/categories/blend | Blend product listing |
| /coffeeMarket/categories/single-origin | Single-origin product listing |
| /coffeeMarket/products/:slug | Product detail |
| /coffeeMarket/roasteries | Approved roastery directory |
| /coffeeMarket/roasteries/:slug | Public roastery profile and coffee catalogue |
| /coffeeMarket/articles | Coffee journal |
| /coffeeMarket/articles/categories/:slug | Journal category |
| /coffeeMarket/articles/:slug | Article detail |

The catalogue is loaded from `GET /market/roastery-products/` and `GET /market/roasteries/` through `src/services/coffeeMarketCatalog.ts`; articles are loaded from `GET /public/coffee-market/articles/` and `GET /public/coffee-market/articles/:slug/`. Buyer cart, orders and wishlist use the `/market/` buyer endpoints through their service modules. Demo products are used only as a visibly disclosed fallback when backend catalogue data is empty or unavailable. The old `src/services/coffeeMarketApi.ts` file no longer exists.

## 3. Domain data

### Coffee product

Required fields:
- id, stable public slug, name, shortDescription, description
- kind: blend or single-origin
- composition.arabicaPercent and composition.robustaPercent; both integers 0–100 and sum exactly to 100
- origins[]: country, optional region/farm
- process, roastLevel, tastingNotes[]
- package net weight in grams and display label
- price as decimal string plus currency, never JS floating point for money
- stock status, roastery reference, media with meaningful alt text
- published/updated timestamps and public visibility/moderation status

Single-origin invariant: one origin record and 100% Arabica/0% Robusta unless the product owner explicitly supports another documented species. Do not silently classify a blend as single-origin.

### Roastery

A roastery is the only allowed seller profile type in this vertical. Required fields: ID, slug, display name, description, city, verification status, specialties, product count, media and timestamps. Public APIs must return only approved/visible roasteries and published offers.

### Article

Article fields include slug, title, excerpt, structured body blocks, category, author, cover media/alt text, published/updated timestamps, reading time and SEO metadata. Draft and scheduled articles must never appear in public list endpoints or sitemap.

## 4. Product filters and URL semantics

Supported query fields:
- q: product, origin, tasting-note or roastery search
- kind=blend|single-origin
- arabicaMin, arabicaMax, robustaMin, robustaMax
- originCountry, process, roastLevel, roasterySlug
- minPrice, maxPrice
- sort=featured|price-asc|price-desc|rating|newest
- cursor, limit

The composition slider represents an Arabica target and the complementary Robusta percentage. The current preview applies a ±10 percentage-point matching window around the selected Arabica target. When connected, send the corresponding inclusive Arabica/Robusta ranges to the API. Backend filtering must use stored composition values, not client-side labels or a derived category.

All active filters, search text, sorting and pagination cursor must be serializable in the URL. Refresh, back/forward navigation and shareable links must restore the same result set. Validate ranges server-side and reject impossible values.

## 5. Implemented endpoints

All paths below are mounted directly on the backend root; none use an `/api/v1` prefix.

Public catalogue:
- GET `/market/roasteries/`
- GET `/market/roasteries/:slug/`
- GET `/market/roastery-products/`
- GET `/market/roastery-products/:id/`
- GET `/market/roastery-products/:product_id/reviews/`
- POST `/market/roastery-products/:product_id/reviews/`
- GET `/market/roastery-shipping-methods/`

Editorial:
- GET `/public/coffee-market/articles/`
- GET `/public/coffee-market/articles/:slug/`

Editorial administration (authenticated staff):
- GET and POST `/admin/coffee-market/articles/`
- GET, PATCH, PUT and DELETE `/admin/coffee-market/articles/:id/`

Buyer transactional (authenticated):
- GET `/market/cart/`
- POST `/market/cart/items/`
- PATCH and DELETE `/market/cart/items/:id/`
- GET and POST `/market/orders/`
- GET `/market/orders/:id/`
- POST `/market/orders/:id/cancel/`
- GET and POST `/market/wishlist/`
- DELETE `/market/wishlist/:product_id/`

List endpoints return plain arrays where no pagination is configured, or the standard DRF page shape `{ "count": ..., "next": ..., "previous": ..., "results": [] }` when pagination is enabled. Error responses follow DRF conventions with `{ "detail": "..." }` or field-keyed validation errors.

## 6. SEO and rendering requirements

The preview updates title, description, canonical URL, Open Graph/Twitter metadata and JSON-LD in the browser. This alone is not a production SEO solution for a Vite SPA.

Before public launch, prerender or server-render indexable routes so crawlers receive page-specific HTML on first response. Generate a server-side sitemap from published products, verified roasteries and published articles. Keep drafts, filtered parameter combinations and private pages out of the sitemap.

Required:
- unique title and meta description for every indexable product, roastery and article
- self-referencing canonical URLs; canonical product/roastery/article routes without tracking parameters
- Open Graph and Twitter card metadata, correct og:type
- JSON-LD: Product + Offer, Organization (roastery), Article/BlogPosting, BreadcrumbList, CollectionPage
- stable slugs, 301 redirects when a public slug changes, correct 404/410 behavior
- robots.txt and XML sitemap with lastmod
- semantic single H1, meaningful image alt text, crawlable anchor links, accessible pagination
- avoid indexing empty search results and arbitrary filter permutations; define canonical/noindex policy for filtered pages
- Persian language declaration and correct RTL layout; add hreflang only if localized versions exist
- Core Web Vitals: responsive images, lazy-load below-fold media, reserve image dimensions, minimize blocking scripts

## 7. Frontend states and behavior

Every API-backed route must implement:
- initial loading/skeleton state
- empty result state
- recoverable network/server error with retry
- not-found state for missing/removed slug
- forbidden/unpublished state without leaking private records
- stale/cache state where relevant
- pagination and accessible filter controls

Do not silently substitute demo products after an API error. Demo mode must be explicitly configured and visually disclosed. Keep API base URL in VITE_API_BASE_URL; use the typed adapter rather than calling fetch inside visual components.

## 8. Backend invariants and security

- Only verified roastery tenants can create/update public roastery profiles and publish coffee offers.
- Every coffee offer belongs to exactly one roastery tenant; no seller-type override from the client.
- Public responses expose approved profile/catalog fields only; never expose private contacts, internal costs, customer lists or unpublished inventory.
- Validate composition as integer percentages summing to 100.
- Validate single-origin/blend consistency, package weight, currency, price, stock status and publication state.
- Price and product snapshots on accepted orders remain immutable after later catalogue edits.
- Rate-limit public search/enquiry; validate query length, pagination limits and allowed sort keys.
- Use cursor pagination, database indexes for slug/status/kind/composition/roastery and full-text search.
- Enquiries/orders require server-side authorization, idempotency where appropriate, audit events and tenant isolation.

## 9. Integration sequence

1. Keep this document aligned with the actual backend routes; no shared `/api/v1` prefix exists.
2. Keep API calls inside the typed service modules instead of adding `fetch` calls to visual components.
3. Keep demo catalogue fallback visibly disclosed whenever backend data is empty or unavailable.
4. Add SSR/prerender and a generated sitemap before SEO launch.
5. Run API contract, authorization, composition-filter, pagination, SEO and end-to-end tests.

## 10. Current limitations

The frontend is connected to the backend for authentication, profiles, Coffee Market catalogue, articles, cart, orders and wishlist. Sample catalogue data remains only as a disclosed fallback. Server-rendered SEO/prerendering and a generated sitemap are still not implemented, and full payment processing is not part of the current flow.
