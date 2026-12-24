# Manufacturer API contract

This document is the frontend/backend integration contract for the RINNA manufacturer workspace.

Base URL: the backend origin configured in the frontend with `VITE_API_BASE_URL` (for example `http://localhost:8000`). There is no shared `/api/v1` prefix; Django mounts each app at its own root, and the frontend strips a trailing `/api/v1` if an older value is configured.

The manufacturer dashboard uses a switchable data adapter. By default it runs on local mock data. Set `VITE_MANUFACTURER_DATA_MODE=api` to enable the RTK Query endpoints; set it to `mock` (or omit it) to keep using mock data. See `.env.example`.

All endpoints are authenticated and scoped to the signed-in manufacturer's permitted brands and distribution network. The frontend does not send a manufacturer ID to select another tenant.

## General conventions

- JSON request and response bodies.
- Timestamps use ISO 8601 with timezone. Price-list effective dates use the calendar-date format `YYYY-MM-DD`.
- List endpoints return: `{ "count": number, "next": string | null, "previous": string | null, "results": [] }`.
- List endpoints support `search`, `page`, and `page_size`; apply `status` where relevant.
- Prices are integer Toman (`IRT`), matching `BusinessProduct.base_price`; responses include `currency: "IRT"`.
- Errors use a consistent JSON shape (`{ "detail": "..." }` and field validation errors).
- Mutations enforce permissions server-side: any active member can read, only the manufacturer owner can create products, publish prices, add/remove network distributors, or create/revoke invitations.
- Manufacturer staff and owners are resolved from the signed-in user's active membership (or direct ownership); another manufacturer's data is never visible.

## Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/manufacturer/dashboard/` | Network overview metrics plus `manufacturer` (`id`, `name`, `city`, `province`) and `is_owner` |
| GET | `/manufacturer/catalog/categories/` | Product categories as a raw array (`[{ "id", "name" }]`, not paginated) |
| GET | `/manufacturer/catalog/products/` | Official catalog, searchable and paginated |
| POST | `/manufacturer/catalog/products/` | Create an official catalog product |
| GET | `/manufacturer/catalog/products/<id>/` | Read one catalog product of this manufacturer |
| PATCH | `/manufacturer/catalog/products/<id>/` | Update a catalog product (owner only; e.g. `base_price`, `status`, `barcode`) |
| GET | `/manufacturer/prices/` | Price-list versions and history |
| POST | `/manufacturer/prices/publish/` | Publish a central price list |
| GET | `/manufacturer/distributors/` | Authorized distributors in this network |
| POST | `/manufacturer/distributors/` | Add an active distributor (`{ "distributor_id": number }`) to this network |
| DELETE | `/manufacturer/distributors/<id>/` | Remove a distributor link from this network |
| GET | `/manufacturer/regions/` | Delivery regions and their distributor coverage |
| GET | `/invitations/` | Paginated list of this manufacturer's invitations (no token or URL); optional `target_type` and `target_id` filters |
| POST | `/invitations/` | Create a single-use invitation (`distributor` or `business-owner`) |
| DELETE | `/invitations/<id>/` | Revoke a pending invitation of this manufacturer |
| GET | `/invitations/token/<token>/` | Public lookup of an invitation status |
| POST | `/invitations/token/<token>/accept/` | Authenticated acceptance; consumes the token atomically |

Each row of `/manufacturer/distributors/` includes `id` (the manufacturer–distributor link id used by `DELETE /manufacturer/distributors/<id>/`) and `distributor_id` (the `commerce.Distributor` id used as `target_id` when creating a distributor invitation). `POST /manufacturer/distributors/` accepts an active distributor that is not already in the network and returns the new link (`201`); duplicate, missing, or non-active distributors return `400`.

### Add distributor request example

```json
{
  "distributor_id": 12
}
```

### Invitation request example

```json
{
  "target_type": "distributor",
  "target_id": "12",
  "target_name": "optional display name",
  "role": "sales",
  "max_uses": 1
}
```

The create response includes the invitation record plus `token` and `url` (`<FRONTEND_BASE_URL>/invite/<token>`) once; only the SHA-256 hash is stored. Tokens expire after 24 hours and are single-use. For `distributor`, the target must be an active distributor in this manufacturer's network and acceptance creates or reactivates a `DistributorEmployee` with the invitation role; for `business-owner`, only the owner account of the target business can accept (other accounts get `400` without consuming the token), the token is consumed, and the response includes `target_id` so the frontend opens `/business/<target_id>`; no distributor membership is created. Invitations of an inactive manufacturer cannot be accepted.

## Important business rules

1. In an official brand network, the manufacturer controls the central base price. A distributor must not override that base price.
2. Delivery charges and service conditions are separate from the central product price.
3. A region may have multiple eligible distributors, and a distributor may cover multiple regions.
4. Publishing a price list must preserve previous versions and effective dates. Existing orders must retain their price snapshots.
5. Product creation must validate duplicate barcodes and catalog permissions.
6. The frontend contract does not imply that a distributor can accept or reject an already confirmed order.
7. Inventory integration and order processing are intentionally outside this first manufacturer-panel API slice; dashboard `orders_today`, `on_time_delivery_rate`, and `on_time_delivery_change` return `0` for now.
8. Publishing a price list snapshots the current `base_price` of the selected products (or all active products when `product_ids` is empty), increments the version, and archives the previously active version without rewriting its items. A future `effective_from` creates a `scheduled` version.
9. Regions and distributor coverage count only active distributor links whose distributor status is `active`; a pending distributor is reported as `needs_review` and excluded from coverage.
10. `category_id` refers to `marketplace.Category`; the response includes the category name under `category`.

## Request examples

### Create catalog product

```json
{
  "name": "شیر پرچرب",
  "barcode": "6260000000000",
  "category_id": 3,
  "packaging": "بطری ۱ لیتری"
}
```

### Publish a price list

```json
{
  "effective_from": "2026-12-01",
  "effective_until": null,
  "product_ids": [101, 102, 103]
}
```

## Integration note

The backend app `apps.manufacturers` implements the manufacturer routes and the invitation routes above. The frontend service layer sends the backend JWT (`Authorization: Bearer`) from the saved auth session. The manufacturer dashboard reads its tables from the service when `VITE_MANUFACTURER_DATA_MODE=api`, lets the owner create/edit catalog products, change base prices and publish price lists, creates and revokes distributor invitations through `/invitations/`, and the `/invite/<token>` landing page resolves manufacturer invitations through `/invitations/token/<token>/` before falling back to the café invitation flow when the lookup fails. Components should continue depending on the service layer rather than raw endpoint details. When `VITE_API_BASE_URL` is empty the frontend sends same-origin requests and the Vite dev proxy forwards `/manufacturer` and `/invitations` to the backend.
