# RINNA Coffee Market — Backend ERP Domain Specification

Status: domain specification for backend implementation; not executable backend code or database migrations.
Target branch: backend
API prefix: /api/v1

## 1. Scope and hard boundary

Coffee Market is a dedicated marketplace vertical for coffee products sold only by approved/verified coffee roasteries. It is not a general supplier directory and must not accept distributor, grocery, equipment, dairy, bakery or unrelated seller categories.

The homepage contains a brief introduction and CTA only. The dedicated public experience lives under /coffeeMarket. Future verticals must have separate bounded contexts and route namespaces.

## 2. Modules

1. Coffee Catalogue — products, lots/batches, origin, process, roast, composition, packaging and media.
2. Roastery Directory — roastery tenant profile, verification, specialties, location and public catalogue.
3. Coffee Search — query parsing, filters, sorting, cursor pagination and indexing.
4. Editorial / Coffee Journal — articles, categories, authors, publication scheduling and SEO metadata.
5. Enquiries / Orders — optional future transactional flow; keep disabled until checkout, fulfilment, returns and payment-recording policy are agreed.
6. SEO Publishing — public slug resolution, canonical metadata, structured data and sitemap feed.

These should be modules in the existing modular monolith initially, not a separate microservice by default.

## 3. Domain model

### 3.1 Roastery profile

Table: coffee_roasteries
- id UUID/ULID PK; tenant_id unique FK to a tenant
- slug unique, normalized, stable public identifier
- display_name, description, city, optional address/public contact fields
- founded_year, logo_file_id, cover_file_id
- verification_status: pending / verified / rejected / suspended
- publication_status: draft / published / archived
- specialties_json, seo_title, seo_description
- created_at, updated_at, published_at

Only a tenant whose business type is roastery can own a row. Verification and publication are independent: a verified roastery may keep a profile in draft.

### 3.2 Coffee product

Table: coffee_products
- id UUID/ULID PK; roastery_id FK
- slug unique within public namespace (recommend global unique)
- sku unique within roastery
- name, short_description, description
- kind: blend / single_origin
- arabica_percent, robusta_percent: smallint 0–100, sum = 100
- origin_country, optional origin_region, farm, variety
- process, roast_level, tasting_notes_json
- net_weight_grams, package_label
- stock_status: in_stock / preorder / out_of_stock
- publication_status: draft / pending_review / published / archived
- seo_title, seo_description, canonical_slug
- published_at, created_at, updated_at

Constraints:
- arabica_percent BETWEEN 0 AND 100
- robusta_percent BETWEEN 0 AND 100
- arabica_percent + robusta_percent = 100
- Single-origin products must have one declared origin and must satisfy the agreed species/composition policy.
- Blend products must support multiple origins or a documented blend recipe.
- Public catalogue queries return only published products from verified, non-suspended roasteries.

### 3.3 Product media and prices

Tables:
- coffee_product_media(id, product_id, file_id, alt_text, sort_order, is_primary)
- coffee_price_versions(id, product_id, amount_numeric, currency, valid_from, valid_to, created_by)
- coffee_stock_snapshots(product_id, status, available_quantity, updated_at)

Use NUMERIC/DECIMAL for prices and quantities. Never use floating point for financial values. Public price response must identify currency and whether tax/shipping is included. Preserve price snapshots on accepted orders.

### 3.4 Editorial content

Tables:
- coffee_article_categories(id, slug, name, description, publication_status)
- coffee_articles(id, slug, category_id, author_id, title, excerpt, body_json, cover_file_id, publication_status, published_at, updated_at, seo_title, seo_description, canonical_url)

Only published articles appear in public APIs or sitemap. Slugs must be stable; changed slugs require redirect records.

### 3.5 Future order model

If/when transactional ordering is approved:
- coffee_orders, coffee_order_lines, coffee_enquiries, coffee_order_status_history
- Snapshot product name, SKU, roastery, package, price, currency and quantity at acceptance.
- Use idempotency keys and transactional state transitions.
- Keep payment gateway integration out of scope until explicitly selected.

## 4. API contract

Public product catalogue:
- GET /api/v1/marketplace/coffee/products

Query:
- q, kind
- arabicaMin, arabicaMax, robustaMin, robustaMax
- originCountry, process, roastLevel, roasterySlug
- minPrice, maxPrice
- sort=featured|price-asc|price-desc|rating|newest
- cursor, limit

- GET /api/v1/marketplace/coffee/products/:slug

Roasteries:
- GET /api/v1/marketplace/coffee/roasteries?q=&city=&cursor=&limit=
- GET /api/v1/marketplace/coffee/roasteries/:slug
- GET /api/v1/marketplace/coffee/roasteries/:slug/products?cursor=&limit=

Editorial:
- GET /api/v1/content/coffee/articles?q=&category=&cursor=&limit=
- GET /api/v1/content/coffee/articles/:slug
- GET /api/v1/content/coffee/article-categories

Future transactional endpoints (not launch requirement):
- POST /api/v1/marketplace/coffee/enquiries
- POST /api/v1/marketplace/coffee/orders
- GET /api/v1/marketplace/coffee/orders/:orderId

List response envelope:
{ "data": [], "page": { "nextCursor": null, "hasMore": false, "total": 0 } }
Resource envelope: { "data": { ... } }.
Error envelope: { "error": { "code": "COFFEE_PRODUCT_NOT_FOUND", "message": "Not found", "requestId": "req_..." } }.

All timestamps are ISO-8601 UTC. Money is a decimal string plus ISO currency. Lists use cursor pagination with a server-enforced maximum limit.

## 5. Filter semantics

- Composition values are canonical integer percentages stored on the product.
- Arabica and Robusta percentages must sum to 100.
- If the UI sends an Arabica target, translate it to an inclusive range (currently target ±10 percentage points, clamped to 0–100); derive the complementary Robusta range consistently.
- Filtering must happen in SQL/query layer before pagination, not by fetching all products and filtering in the browser.
- Combine filters with AND semantics. Search may match product name, SKU if public, roastery name, origin and tasting notes.
- Define deterministic sort tie-breakers (e.g. created_at + id) so cursor pagination does not duplicate or skip rows.
- Reject invalid ranges, unsupported sort fields and oversized query strings.

## 6. Authorization, moderation and privacy

- Public GET endpoints expose only published products and published, verified, non-suspended roasteries.
- Roastery owner/staff writes require authenticated membership and explicit permissions scoped to the roastery tenant.
- Only designated platform reviewers can verify/suspend roasteries or moderate product/article content.
- A client cannot set roastery_id, verification status, publication status, rating, order status or price approval without server authorization.
- Never expose private phone numbers, identity documents, supplier agreements, internal cost, stock location or unpublished product data.
- Log moderation, publication, price and order state transitions to the audit trail.
- Rate-limit public search and enquiry endpoints; validate and encode all content.

## 7. SEO and publication pipeline

The backend/public web layer must provide crawlable HTML for public routes via SSR, SSG or reliable prerendering. Client-side metadata updates alone are insufficient.

- Product: Product + Offer JSON-LD, canonical, unique title/description, stock/price freshness.
- Roastery: Organization JSON-LD, canonical, public business facts only.
- Article: Article/BlogPosting + BreadcrumbList, author, datePublished/dateModified.
- Listings: CollectionPage, pagination links and canonical policy.
- Generate sitemap XML from published products, approved roasteries and published articles; include lastmod and canonical URLs.
- Exclude drafts, private pages, arbitrary search terms and filter permutations from sitemap.
- Maintain 301 redirects for changed slugs; return true 404/410 for missing/removed records.
- robots.txt must point to sitemap and block private workspaces/admin routes.
- Add Open Graph/Twitter metadata, semantic headings, image alt text, responsive media and Core Web Vitals budgets.
- Define index/noindex and canonical rules for filtered/search pages before launch.

## 8. Indexes and performance

Recommended indexes:
- unique index on product slug
- (publication_status, kind, published_at DESC, id)
- (roastery_id, publication_status)
- (arabica_percent, robusta_percent) where query plans justify it
- (origin_country, process, roast_level)
- unique roastery slug and (verification_status, publication_status)
- article (publication_status, published_at DESC) and category slug
- full-text/trigram index for Persian product, roastery and article search

Use EXPLAIN plans with realistic catalogue size. Add cache invalidation on product publication, price version, roastery status and article publication changes.

## 9. Events

- coffee.roastery.submitted
- coffee.roastery.verified
- coffee.roastery.suspended
- coffee.product.created
- coffee.product.published
- coffee.product.price_changed
- coffee.product.archived
- coffee.article.published
- coffee.article.updated
- future: coffee.order.submitted, coffee.order.accepted, coffee.order.fulfilled

Publish through transactional outbox; consumers must be idempotent.

## 10. Acceptance criteria

- [ ] Non-roastery tenants cannot create or publish Coffee Market offers.
- [ ] Unverified/suspended roasteries and unpublished products never appear publicly.
- [ ] Product composition sums to 100 and invalid combinations are rejected.
- [ ] Blend/single-origin constraints are enforced.
- [ ] Composition filters are server-side, accurate and covered by boundary tests.
- [ ] Search, sort and cursor pagination are deterministic.
- [ ] Product price snapshots remain unchanged after catalogue price updates.
- [ ] Public API does not leak private roastery/customer data.
- [ ] Every public product/roastery/article has unique SEO metadata and canonical URL.
- [ ] Sitemap includes only published public routes and updates on publication events.
- [ ] Slug changes produce redirects; missing content returns 404/410.
- [ ] Tenant authorization, moderation and audit tests pass.
- [ ] OpenAPI contract matches the frontend DTOs.

## 11. Implementation phases

1. Schema/migrations, roastery tenant type and verification workflow.
2. Coffee product CRUD, composition validation, packaging, media and price versions.
3. Public catalogue/search/filter/sort/cursor endpoints.
4. Roastery directory/profile and moderation.
5. Article categories, CMS/publication and SEO fields.
6. SSR/SSG/prerender, sitemap and redirects.
7. Optional enquiry/order flow after product and operational decisions are signed off.

This document is an implementation contract. It does not assert that database tables, endpoints, jobs or backend services have already been built.
