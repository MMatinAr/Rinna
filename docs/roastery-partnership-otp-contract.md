# RINNA — Roastery Partnership & OTP Authentication Contract

Status: backend implementation handoff for the frontend MVP
Target branch: `backend`

## Backend implementation status (registration & partnership)

- `POST /auth/` and `POST /auth/register/` now start a phone-verified registration: they validate `username`, `phone`, `password` and optional `email`, create a short-lived `RegistrationChallenge`, queue a 4-digit code in the `SmsMessage` outbox (`purpose=registration_otp`) and return `{challenge_id, phone, masked_destination, expires_in, next_step: "otp", detail}`. No user or token is issued yet and the code is never returned by the API.
- `POST /auth/register/verify/` accepts `{challenge_id, code}`, checks expiry (5 minutes), attempt limit (5), one-time use and availability of username/email/phone, then creates the user with `role=user` and returns `{access, refresh, user, detail}`.
- `POST /auth/register/resend/` accepts `{challenge_id}` and, after a 60-second cooldown, replaces the code with a fresh one.
- `POST /roastery/partnership-requests/` and `POST /cafe/partnership-requests/` require an authenticated user, attach `applicant`, reject a second `pending` request from the same user, and keep the payload fields `{roastery_name|cafe_name, manager_full_name, phone, city}`.
- `GET /roastery/partnership-requests/me/` and `GET /cafe/partnership-requests/me/` return `{has_request, request}` for the caller's latest request; `request` includes `applicant` and, after approval, `roastery_slug`/`cafe_slug`.
- Admin approval binds the linked `applicant` as owner/manager; phone matching is only the fallback for legacy requests without `applicant`.
- Login OTP for cafe/roastery/buyer sign-in (items 12–17 above) is still pending; registration OTP and partnership linking are implemented on the `backend` branch and the frontend now uses them: registration goes through `POST /auth/register/` → `/verify-otp` → `POST /auth/register/verify/` (with `/auth/register/resend/`), and sign-in uses the backend tokens directly because the backend has no login OTP yet.
- The fixed frontend test code `1111` is removed; `/verify-otp` only verifies a server-issued registration challenge.

## Scope

The frontend now exposes a dedicated roastery partnership entry point in the Coffee Market navigation and shared site footer. Roastery owners can open `/roastery/login`, submit credentials, and continue to a separate four-digit verification screen at `/verify-otp`.

The frontend no longer uses a mock OTP: buyer registration sends the server challenge, posts the entered code to `/auth/register/verify/`, and gets tokens only after verification. Buyer, cafe owner, cafe staff, and roastery sign-in use the backend login endpoint directly; a login OTP can be added later when the backend provides it.

The future login OTP scope (when the backend adds it):
- Coffee Market buyer login
- Cafe owner login
- Cafe staff login
- Roastery owner login

## Required authentication sequence

1. Client submits username/password (and registration fields where applicable).
2. Server validates credentials and account state.
3. Server creates a short-lived pending authentication challenge. No authenticated access token/session is issued yet.
4. Server sends a one-time code to the verified phone number or configured second factor.
5. Client submits the challenge ID and four-digit code.
6. Server validates the code, expiry, attempt count, account status, and challenge binding.
7. Only then does the server issue access/refresh tokens or a secure session cookie and return the authenticated user plus allowed destination.
8. Client routes the user to the relevant workspace.

## Suggested endpoints

### Shared identity
- `POST /api/auth/login`
  - Request: `{ username, password, audience }`
  - Response: `{ challenge_id, masked_destination, expires_in, next_step: "otp" }`
- `POST /api/auth/register/buyer`
  - Request: `{ username, password, full_name, phone }`
  - Response: `{ challenge_id, masked_destination, expires_in, next_step: "otp" }`
- `POST /api/auth/otp/verify`
  - Request: `{ challenge_id, code }`
  - Response: authenticated session/token metadata, user role, and allowed redirect path.
- `POST /api/auth/otp/resend`
  - Request: `{ challenge_id }`
  - Response: new expiry and masked destination.
- `POST /api/auth/logout`

### Roastery partner onboarding
- `POST /api/roastery/partnership-requests`
  - Request: `{ roastery_name, manager_full_name, phone, city }`
  - Response: `{ request_id, status: "pending" }`
- `GET /api/roastery/partnership-requests/me`
  - Returns the applicant's request status when the phone is verified.
- `GET /api/roastery/me`
  - Returns the authenticated owner's approved roastery workspace.
- `PATCH /api/roastery/me`
  - Updates the approved roastery profile.

### Roastery workspace MVP
- `GET /api/roastery/dashboard/summary`
- `GET /api/roastery/products?search=&status=&page=&page_size=`
- `POST /api/roastery/products`
- `PATCH /api/roastery/products/:productId`
- `DELETE /api/roastery/products/:productId` (archive semantics)
- `GET /api/roastery/inventory`
- `POST /api/roastery/inventory/:itemId/adjustments`
- `GET /api/roastery/orders?status=&page=&page_size=`
- `GET /api/roastery/orders/:orderId`

## OTP security requirements

- Never hardcode `1111` or any fixed code in production, API responses, or production bundles.
- Generate cryptographically random codes server-side and store only a secure hash of each code.
- Four digits are retained for the requested initial UX; consider moving to six digits before public launch.
- Expire codes quickly (recommended 2–5 minutes) and invalidate after successful use.
- Limit verification attempts (recommended maximum 5 per challenge), resend frequency, and per-phone/IP requests.
- Bind each challenge to the user, intended audience/role, device/session context, and intended redirect.
- Invalidate previous challenges when a new challenge is issued.
- Do not reveal whether a username or phone number exists in public error messages.
- Use HTTPS and secure, HttpOnly, SameSite cookies or an appropriately protected token strategy.
- Do not trust a client-supplied role, roastery ID, or redirect. Derive permissions and tenant ID from the authenticated server-side identity.
- Log challenge creation, successful verification, failures, throttling, and account lockouts without logging raw OTPs or passwords.

## Roastery access rules

- Only an approved and active roastery owner can access `/roastery`.
- A partnership request does not automatically grant a workspace or publish products.
- Admin approval creates or activates the roastery tenant and binds the owner account.
- Every roastery query and mutation must be scoped to the authenticated owner's `roastery_id`.
- The first release has one role: `roastery_owner`. Production and sales roles are explicitly deferred.
- The frontend demo currently stores a mock roastery access marker in localStorage. Replace this with server-issued authenticated session state; localStorage marker is not an access-control mechanism.

## Frontend integration notes

- The OTP screen is `/verify-otp`.
- The roastery login screen is `/roastery/login`.
- The roastery workspace is `/roastery`.
- The Coffee Market partnership CTA links to the roastery request form at `/contact?role=roastery`.
- Registration challenge state uses sessionStorage in `src/services/authVerification.ts` and is verified against the backend before tokens and the local coffee session are stored; the test code `1111` is removed.
- The client navigates to a workspace only after the backend confirms authentication (OTP verification for registration, token response for login).

## Acceptance criteria

- No workspace is entered after password validation alone.
- Buyer, cafe owner, cafe staff, and roastery owner sign-in flows all require OTP verification.
- Invalid, expired, reused, or rate-limited codes are rejected with actionable errors.
- A successful OTP grants only the role and tenant assigned by the backend.
- Roastery partnership requests remain pending until admin approval.
- The fixed frontend test code is removed from all production builds.
