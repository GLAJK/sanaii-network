# Sanai'i Network (صنايعي) — Backend-to-Frontend Integration Handoff

**Date:** 2026-12-04  
**Scope:** Django 5 / DRF / Django Channels ASGI Backend (`:8001`) + Flask AI Microservice (`:8000`, internal to backend)  
**Target Audience:** Frontend Engineering Team (React Web Client — **no frontend code has been modified**)

> [!NOTE]
> All endpoints, methods, field names, types, defaults, and constraints below were verified directly from the generated OpenAPI 3.0.3 schema (`manage.py spectacular --validate --fail-on-warn`), Django URL routing (`backend/config/urls.py` & app `urls.py`), serializers, views, consumers, and settings. Where `@extend_schema` annotations differ slightly from runtime pagination or HTTP status codes (e.g., paginated endpoints returning `{count, next, previous, results}` or `201 Created`), the **actual runtime behavior** observed in views is noted explicitly.

---

## 1. Base URLs & Interactive API Documentation

| Surface | Local Dev URL | Docker Compose URL | Notes |
|---|---|---|---|
| REST API v1 Base | `http://localhost:8001/api/v1` | `http://localhost:8001/api/v1` | No trailing slash on resource routes (except `health/`, `schema/`, `docs/`, `redoc/`) |
| OpenAPI 3 Schema (YAML/JSON) | `http://localhost:8001/api/v1/schema/` | `http://localhost:8001/api/v1/schema/` | Public (`AllowAny`) |
| Swagger UI | `http://localhost:8001/api/v1/docs/` | `http://localhost:8001/api/v1/docs/` | Interactive API explorer |
| ReDoc | `http://localhost:8001/api/v1/redoc/` | `http://localhost:8001/api/v1/redoc/` | Reference docs |
| Health Check | `GET /api/v1/health/` | `GET /api/v1/health/` | Checks DB, Redis/cache, and AI service reachability |
| WebSocket Chat | `ws://localhost:8001/ws/conversations/{id}/` | `ws://localhost:8001/ws/conversations/{id}/` | Use `wss://` behind TLS in production |
| WebSocket Notifications | `ws://localhost:8001/ws/notifications/` | `ws://localhost:8001/ws/notifications/` | Use `wss://` behind TLS in production |

> [!IMPORTANT]
> The frontend communicates **only** with the Django backend (`:8001`). Never call the Flask AI microservice (`:8000`) directly from the browser.

---

## 2. Authentication Requirements & JWT Usage

### Token Model (`SimpleJWT`)
- **Authorization Scheme:** `Bearer <access_token>` (`AUTH_HEADER_TYPES = ("Bearer",)`).
- **Access Token Lifetime:** `15 minutes` (configurable via `JWT_ACCESS_TOKEN_LIFETIME_MINUTES`).
- **Refresh Token Lifetime:** `7 days` (configurable via `JWT_REFRESH_TOKEN_LIFETIME_DAYS`).
- **Refresh Rotation & Blacklisting:** `ROTATE_REFRESH_TOKENS = True`, `BLACKLIST_AFTER_ROTATION = True`. Calling `/api/v1/auth/token/refresh` returns both a **new `access`** token and a **new `refresh`** token while blacklisting the old refresh token.
- **Active & Non-Suspended Enforcement:**
  - Suspended (`is_suspended=true`) or inactive (`is_active=false`) accounts receive `401`/`403` on protected REST endpoints, `401` on `/api/v1/auth/token/refresh`, and close code `4001` (or `4003` mid-session) on WebSockets.
  - Note: Existing access tokens are also blocked immediately via `IsActiveNonSuspended` permission checks on protected views, and `POST /api/v1/admin/users/{id}/suspend` blacklists outstanding refresh tokens.

### Password Rules (Registration & Change Password)
- Minimum length: `8` characters (`min_length=8` in serializer + `MinimumLengthValidator`).
- Enforced Django validators: `UserAttributeSimilarityValidator`, `MinimumLengthValidator`, `CommonPasswordValidator`, `NumericPasswordValidator`.

### Phone Validation (Egypt)
- Optional/nullable where marked, validated against `^01[0125]\d{8}$` (normalized from Arabic numerals / whitespace / `+20` where supported).

### Platform Roles (`user.role`)
- `customer`: Standard client requesting jobs, accepting quotes, creating direct bookings, reviewing completed bookings.
- `craftsman`: Skilled worker managing profile/service areas/portfolio/skills/certificates, submitting ID verification, browsing `open`/`matching` jobs, submitting quotes, managing assigned bookings.
- `company`: Industrial/factory account (`CompanyProfile`) creating workforce requests (`workers_needed > 1`), running `/team-match` (returns verified craftsmen only), managing company verification & assignments.
- `sub_admin`: Trade-scoped moderator (`trade_category` = single category slug). Restricted strictly to craftsman applications, reports, pending reviews, and audit logs within their assigned `trade_category`. Cannot manage companies, users, categories, subcategories, or sub-admins.
- `main_admin`: Full platform administrator across all categories, company verifications, user suspensions, categories/subcategories, and sub-admin creation.

### Rate Limits (`DRF Throttling`)
Configured globally in `config/settings/base.py`:
- Anonymous (`anon`): `60/minute`
- Authenticated (`user`): `180/minute`
- Auth endpoints (`/auth/register`, `/auth/login`, `/auth/token/refresh`): `15/minute`
- Verification submissions (`/craftsman-applications`): `10/hour`
- AI-backed endpoints (`/jobs/classify`, `/jobs/estimate-price`, `/jobs/{id}/matches`, `/jobs/{id}/team-match`, `/craftsmen/me/profile-assistant`): `30/minute`

---

## 3. Complete API Endpoint Catalog

Unless marked `Public`, every endpoint requires `Authorization: Bearer <access>`.  
UUID path params are `<uuid:id>` (hyphenated UUID v4 strings).

### System & Reference Data
| Method | Path | Access | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/v1/health/` | Public | Backend DB, cache, and AI service health status | `200` / `503` |
| `GET` | `/api/v1/schema/` | Public | Download OpenAPI 3 schema | `200` |
| `GET` | `/api/v1/docs/` | Public | Swagger UI | `200` |
| `GET` | `/api/v1/redoc/` | Public | ReDoc UI | `200` |
| `GET` | `/api/v1/categories` | Public | List active trade categories & active subcategories (unpaginated array) | `200` |
| `GET` | `/api/v1/locations/cities` | Public | List supported Egyptian cities & coordinates (unpaginated array) | `200` |

### Authentication (`/auth/*`)
| Method | Path | Access | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Public | Register `customer`, `craftsman`, or `company` account | `201` |
| `POST` | `/api/v1/auth/login` | Public | Login with email + password and obtain JWT pair | `200` |
| `POST` | `/api/v1/auth/token/refresh` | Public (Refresh JWT) | Rotate refresh token and issue new access token | `200` |
| `POST` | `/api/v1/auth/logout` | Authenticated | Blacklist provided refresh token | `200` |
| `GET` | `/api/v1/auth/me` | Authenticated | Get current `User` identity object | `200` |
| `POST` | `/api/v1/auth/change-password` | Authenticated | Change current user's password | `200` |

### Profiles, Public Discovery & Portfolios
| Method | Path | Access | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/v1/profiles/me` | Authenticated | Get role-specific profile (`CustomerProfile`, `CraftsmanPrivateProfile`, `CompanyPrivateProfile`, or minimal admin summary) | `200` |
| `PATCH` | `/api/v1/profiles/me` | Customer / Craftsman / Company | Partially update role-specific profile & photo/logo (`403` for admins) | `200` |
| `GET` | `/api/v1/craftsmen` | Public | Search, filter, geo-sort, and paginate public craftsmen | `200` |
| `GET` | `/api/v1/craftsmen/map` | Public | Up to 200 service-area/home geo points for map markers | `200` |
| `GET` | `/api/v1/craftsmen/{id}` | Public | Public craftsman profile (excludes email/phone/raw home address) | `200` |
| `GET` | `/api/v1/companies/{id}` | Public | Public company profile | `200` |
| `GET` | `/api/v1/craftsmen/me/service-areas` | Craftsman | List own service areas (array) | `200` |
| `POST` | `/api/v1/craftsmen/me/service-areas` | Craftsman | Add a service area | `201` |
| `DELETE` | `/api/v1/craftsmen/me/service-areas/{id}` | Craftsman | Delete own service area | `204` |
| `POST` | `/api/v1/craftsmen/me/profile-assistant` | Craftsman | Generate draft Arabic headline, bio, skills & completeness tips via AI | `200` |
| `GET` | `/api/v1/craftsmen/me/portfolio` | Craftsman | List own portfolio items (array) | `200` |
| `POST` | `/api/v1/craftsmen/me/portfolio` | Craftsman | Create portfolio item (supports optional inline `images` upload) | `201` |
| `GET` | `/api/v1/craftsmen/me/portfolio/{id}` | Craftsman | Get own portfolio item | `200` |
| `PATCH` | `/api/v1/craftsmen/me/portfolio/{id}` | Craftsman | Update own portfolio item | `200` |
| `DELETE` | `/api/v1/craftsmen/me/portfolio/{id}` | Craftsman | Delete own portfolio item | `204` |
| `POST` | `/api/v1/craftsmen/me/portfolio/{id}/images` | Craftsman | Upload one or more photos (`images` or `image`) to portfolio item | `201` |
| `DELETE` | `/api/v1/craftsmen/me/portfolio/{id}/images/{image_id}` | Craftsman | Delete a portfolio image | `204` |
| `GET` | `/api/v1/craftsmen/me/skills` | Craftsman | List own skills (array) | `200` |
| `POST` | `/api/v1/craftsmen/me/skills` | Craftsman | Add skill | `201` |
| `DELETE` | `/api/v1/craftsmen/me/skills/{id}` | Craftsman | Remove skill | `204` |
| `GET` | `/api/v1/craftsmen/me/certificates` | Craftsman | List own certificates (array) | `200` |
| `POST` | `/api/v1/craftsmen/me/certificates` | Craftsman | Add certificate (JSON or multipart with document) | `201` |
| `DELETE` | `/api/v1/craftsmen/me/certificates/{id}` | Craftsman | Delete certificate | `204` |

### Jobs, AI Classification, Matching & Pricing
| Method | Path | Access | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/api/v1/jobs/classify` | Authenticated | Preview AI Arabic/dialect job classification & follow-up questions | `200` |
| `POST` | `/api/v1/jobs/estimate-price` | Authenticated | Informational EGP price estimate (`P10`/`median`/`P90`) | `200` |
| `GET` | `/api/v1/jobs` | Authenticated | List jobs visible to caller (paginated; filters: `category`, `subcategory`, `city`, `status`, `creator_type`, `q`) | `200` |
| `POST` | `/api/v1/jobs` | Customer / Company | Create a job (`status`: `draft` or `open`, optional auto AI classification) | `201` |
| `GET` | `/api/v1/jobs/{id}` | Job Owner / Craftsman (if open/matching/quoted/booked) / Admin / Trade Sub-Admin | Get full job details | `200` |
| `PATCH` | `/api/v1/jobs/{id}` | Job Owner | Update job or manually override AI classification | `200` |
| `POST` | `/api/v1/jobs/{id}/images` | Job Owner | Upload photos (`images` or `image`) to non-terminal job | `201` |
| `POST` | `/api/v1/jobs/{id}/close` | Job Owner | Close own job | `200` |
| `POST` | `/api/v1/jobs/{id}/cancel` | Job Owner | Cancel own job | `200` |
| `GET` | `/api/v1/jobs/{id}/matches` | Job Owner (Customer or Company) | Get AI-ranked craftsman matches (with deterministic fallback) | `200` |
| `POST` | `/api/v1/jobs/{id}/team-match` | Owning Company / Main Admin | Match verified craftsmen & assemble recommended `team` + `shortfall` | `200` |

### Quotations & Bookings
| Method | Path | Access | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/v1/jobs/{id}/quotes` | Job Owner / Main Admin / Quoting Craftsman (own quotes only) | Paginated quotes for a job | `200` |
| `POST` | `/api/v1/jobs/{id}/quotes` | Craftsman | Submit a quote for an `open`/`matching` job | `201` |
| `GET` | `/api/v1/quotes/{id}` | Job Owner / Quoting Craftsman / Main Admin | Get quote details | `200` |
| `POST` | `/api/v1/quotes/{id}/accept` | Job Owner | Accept quote & atomically create `confirmed` booking | `200` |
| `POST` | `/api/v1/quotes/{id}/reject` | Job Owner | Reject quote | `200` |
| `POST` | `/api/v1/quotes/{id}/withdraw` | Quoting Craftsman | Withdraw own pending quote | `200` |
| `GET` | `/api/v1/bookings` | Authenticated | List caller's bookings (paginated; filter: `status`) | `200` |
| `POST` | `/api/v1/bookings` | Customer / Company | Create direct hiring booking (`status=requested`) | `201` |
| `GET` | `/api/v1/bookings/{id}` | Participants / Admin / Trade Sub-Admin | Get booking detail | `200` |
| `PATCH` | `/api/v1/bookings/{id}` | Participants | Update schedule date/times/notes (if not completed/cancelled) | `200` |
| `POST` | `/api/v1/bookings/{id}/confirm` | Participant (see rules) | Confirm hiring request (`craftsman`) or pending reschedule (`other party`) | `200` |
| `POST` | `/api/v1/bookings/{id}/reschedule` | Participant | Request reschedule (`status=reschedule_requested`) | `200` |
| `POST` | `/api/v1/bookings/{id}/start` | Assigned Craftsman | Start work (`confirmed` → `in_progress`) | `200` |
| `POST` | `/api/v1/bookings/{id}/complete` | Participant | Confirm completion (transitions to `completed` once **both** client & craftsman confirm) | `200` |
| `POST` | `/api/v1/bookings/{id}/cancel` | Participant | Cancel booking with optional reason | `200` |
| `GET` | `/api/v1/jobs/{id}/assignments` | Owning Company / Main Admin | Workforce assignments for a company job (`{workers_needed, assignments}`) | `200` |

### Messaging & Notifications
| Method | Path | Access | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/v1/conversations` | Authenticated | Paginated list of caller's conversations | `200` |
| `POST` | `/api/v1/conversations` | Authenticated | Open/create conversation with `recipient_id` | `201` |
| `GET` | `/api/v1/conversations/{id}/messages` | Conversation Participant | Paginated message history | `200` |
| `POST` | `/api/v1/conversations/{id}/messages` | Conversation Participant | Send text and/or attachment (`multipart/form-data` or JSON) | `201` |
| `POST` | `/api/v1/conversations/{id}/read` | Conversation Participant | Mark conversation messages as read up to optional `message_id` | `200` |
| `GET` | `/api/v1/notifications` | Authenticated | Paginated user notifications (filter: `is_read=true\|false`) | `200` |
| `GET` | `/api/v1/notifications/unread-count` | Authenticated | Unread notification count | `200` |
| `POST` | `/api/v1/notifications/{id}/read` | Notification Recipient | Mark single notification read | `200` |
| `POST` | `/api/v1/notifications/read-all` | Authenticated | Mark all notifications read | `200` |

### Reviews & Moderation Reports
| Method | Path | Access | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/api/v1/bookings/{id}/reviews` | Booking Client (after `completed`) | Submit 1–5 star review with AI moderation check | `201` |
| `GET` | `/api/v1/craftsmen/{id}/reviews` | Public | Paginated `published` reviews for craftsman | `200` |
| `GET` | `/api/v1/craftsmen/{id}/reviews/summary` | Public | AI-generated Arabic aspect summary of genuine published reviews | `200` |
| `POST` | `/api/v1/reports` | Authenticated | Submit abuse report (optional `evidence` upload) | `201` |
| `GET` | `/api/v1/reports/me` | Authenticated | Paginated abuse reports filed by caller | `200` |

### Verification Submissions (Craftsman & Company)
| Method | Path | Access | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/api/v1/craftsman-applications` | Craftsman | Submit national-ID verification application + optional `id_image` | `201` |
| `GET` | `/api/v1/craftsman-applications/me` | Craftsman | Paginated list of own applications | `200` |
| `GET` | `/api/v1/craftsman-applications/{id}` | Owner / Main Admin / Trade Sub-Admin | Get application details (raw national ID is **never** returned) | `200` |
| `POST` | `/api/v1/craftsman-applications/{id}/documents` | Application Owner | Upload supporting document (`file` + `document_type`, `notes`) | `201` |
| `POST` | `/api/v1/company-verifications` | Company | Submit company verification numbers + files (`commercial_register`, `tax_card`, `document`) | `201` |
| `GET` | `/api/v1/company-verifications/me` | Company | Paginated list of own company verification submissions | `200` |

### Administration & Sub-Admin Moderation (`/admin/*`)
| Method | Path | Access | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/api/v1/admin/dashboard` | Main Admin / Sub-Admin | Platform-wide (`scope="platform"`) or trade-scoped (`scope="trade"`) stats | `200` |
| `GET` | `/api/v1/admin/applications` | Main Admin / Sub-Admin | Paginated craftsman applications (trade-scoped for Sub-Admin; filter: `status`) | `200` |
| `POST` | `/api/v1/admin/applications/{id}/approve` | Main Admin / Trade Sub-Admin | Approve application (`{notes}`) | `200` |
| `POST` | `/api/v1/admin/applications/{id}/reject` | Main Admin / Trade Sub-Admin | Reject application (`{notes}`) | `200` |
| `POST` | `/api/v1/admin/applications/{id}/request-documents` | Main Admin / Trade Sub-Admin | Set status to `needs_more_documents` (`{notes}`) | `200` |
| `GET` | `/api/v1/admin/applications/{id}/id-document` | Main Admin / Trade Sub-Admin | Decrypt & stream applicant National ID binary (audit-logged, `no-store`) | `200` |
| `GET` | `/api/v1/admin/company-verifications` | Main Admin | Paginated company verifications (filter: `status`) | `200` |
| `POST` | `/api/v1/admin/company-verifications/{id}/approve` | Main Admin | Approve company verification (`{notes}`) | `200` |
| `POST` | `/api/v1/admin/company-verifications/{id}/reject` | Main Admin | Reject company verification (`{notes}`) | `200` |
| `POST` | `/api/v1/admin/company-verifications/{id}/request-documents` | Main Admin | Request additional company documents (`{notes}`) | `200` |
| `GET` | `/api/v1/admin/reports` | Main Admin / Sub-Admin | Paginated abuse reports (trade-scoped for Sub-Admin; filter: `status`) | `200` |
| `POST` | `/api/v1/admin/reports/{id}/resolve` | Main Admin / Trade Sub-Admin | Resolve/dismiss report (`{status, resolution_note}`) | `200` |
| `GET` | `/api/v1/admin/reviews/pending` | Main Admin / Sub-Admin | Paginated `pending_moderation` / `hidden` reviews | `200` |
| `POST` | `/api/v1/admin/reviews/{id}/moderate` | Main Admin / Trade Sub-Admin | `{action: "publish"\|"hide"\|"reject", note}` | `200` |
| `GET` | `/api/v1/admin/categories` | Main Admin | All categories including inactive (array) | `200` |
| `POST` | `/api/v1/admin/categories` | Main Admin | Create trade category | `201` |
| `PATCH` | `/api/v1/admin/categories/{id}` | Main Admin | Update category (`name_ar`, `name_en`, `is_active`, `sort_order`) | `200` |
| `GET` | `/api/v1/admin/subcategories` | Main Admin | All subcategories including inactive (array) | `200` |
| `POST` | `/api/v1/admin/subcategories` | Main Admin | Create subcategory (`category_slug`, `slug`, `name_ar`, ...) | `201` |
| `PATCH` | `/api/v1/admin/subcategories/{id}` | Main Admin | Update subcategory (`name_ar`, `name_en`, `is_active`) | `200` |
| `GET` | `/api/v1/admin/sub-admins` | Main Admin | List Sub-Admin accounts (array) | `200` |
| `POST` | `/api/v1/admin/sub-admins` | Main Admin | Create trade-scoped Sub-Admin | `201` |
| `GET` | `/api/v1/admin/users` | Main Admin | Paginated platform accounts (filters: `role`, `is_suspended=true\|false`) | `200` |
| `POST` | `/api/v1/admin/users/{id}/suspend` | Main Admin | Suspend user & blacklist outstanding tokens (`{reason}`) | `200` |
| `POST` | `/api/v1/admin/users/{id}/activate` | Main Admin | Reactivate / unsuspend user | `200` |
| `GET` | `/api/v1/admin/audit-logs` | Main Admin / Sub-Admin | Paginated audit logs (trade-scoped for Sub-Admin) | `200` |

---

## 4. Required Request & Response Formats

### Standard Pagination Envelope
Paginated endpoints accept `?page=1&page_size=20` (default `20`, max `100`):
```json
{
  "count": 42,
  "next": "http://localhost:8001/api/v1/craftsmen?page=2",
  "previous": null,
  "results": [ ... ]
}
```
Note: `ordering` query parameter is enabled globally via `OrderingFilter` where supported.

### Authentication Payloads
- **`POST /api/v1/auth/register`**
  - Request:
    ```json
    {
      "email": "user@example.com",
      "password": "StrongPassword123!",
      "role": "customer | craftsman | company",
      "full_name": "أحمد علي",
      "company_name": "",
      "phone": "01012345678"
    }
    ```
  - Response (`201`):
    ```json
    {
      "user": {
        "id": "uuid",
        "email": "user@example.com",
        "phone": "01012345678",
        "role": "customer",
        "is_active": true,
        "is_suspended": false,
        "date_joined": "2026-12-04T15:00:00Z",
        "trade_category": null
      },
      "tokens": {
        "refresh": "<jwt>",
        "access": "<jwt>"
      }
    }
    ```
- **`POST /api/v1/auth/login`**
  - Request: `{"email": "...", "password": "..."}`
  - Response (`200`): `{"user": <User>, "tokens": {"refresh": "<jwt>", "access": "<jwt>"}}`
- **`POST /api/v1/auth/token/refresh`**
  - Request: `{"refresh": "<jwt>"}`
  - Response (`200`): `{"access": "<new_jwt>", "refresh": "<new_rotated_jwt>"}`
- **`POST /api/v1/auth/logout`**
  - Request: `{"refresh": "<jwt>"}` → Response (`200`): `{"detail": "Successfully logged out."}`
- **`POST /api/v1/auth/change-password`**
  - Request: `{"old_password": "...", "new_password": "..."}` → Response (`200`): `{"detail": "Password changed successfully."}`

### Profile Payloads (`/api/v1/profiles/me`)
- **Customer (`role="customer"`)**: `id`, `email` [RO], `full_name`, `photo` (URI on GET / file on multipart PATCH), `phone`, `location` (`{id, city, district, address, latitude, longitude, is_ai_supported_city}`), `created_at`, `updated_at`.
- **Craftsman (`role="craftsman"`)**: `id`, `email` [RO], `full_name`, `photo`, `headline`, `bio`, `category` [RO], `subcategory` [RO], `category_slug` [WO], `subcategory_slug` [WO], `experience_years`, `available_now`, `next_available_days`, `price_level`, `home_location`, `service_areas` [RO], `skills` [RO], `certificates` [RO], plus read-only server metrics: `is_verified`, `verified_at`, `average_rating`, `review_count`, `response_min`, `completion_rate`, `factory_jobs_count`, `profile_completeness`.
- **Company (`role="company"`)**: `id`, `email` [RO], `company_name`, `logo`, `description`, `contact_email`, `contact_phone`, `business_location`, `industry_sector`, `commercial_registration_number`, `tax_number`, `is_verified` [RO], `verified_at` [RO], `created_at`, `updated_at`.
- **Admin / Sub-Admin**: `GET /api/v1/profiles/me` returns `{"role": "...", "email": "...", "trade_category": "<slug>|null"}`; `PATCH` returns `403`.

### Craftsman Discovery & Map
- **`GET /api/v1/craftsmen`** query params:
  `category`, `subcategory`, `city`, `district`, `lat`, `lon`, `max_distance_km` (default `60` when `lat`/`lon` given), `min_rating`, `price_min`, `price_max`, `verified` (`true`/`false`), `available_now` (`true`/`false`), `min_experience`, `skill`, `q`, `ordering`, `page`, `page_size`.
- **`GET /api/v1/craftsmen/map`** response:
  ```json
  {
    "results": [
      {
        "craftsman_id": "uuid",
        "full_name": "string",
        "category": "plumbing | null",
        "subcategory": "heater | null",
        "is_verified": true,
        "average_rating": 4.8,
        "city": "القاهرة",
        "district": "مدينة نصر",
        "latitude": 30.0561,
        "longitude": 31.33,
        "radius_km": 15
      }
    ]
  }
  ```
- **`POST /api/v1/craftsmen/me/profile-assistant`**
  - Request: `{"use_llm": false}` (boolean, optional)
  - Response (`200`): `{"headline_ar": "...", "bio_ar": "...", "suggested_skills_ar": [...], "completeness": ..., "tips_ar": [...]}` (**draft only** — frontend must let the craftsman review and `PATCH /api/v1/profiles/me` to save).

### Jobs, AI Classification, Price Estimate & Matching
- **`POST /api/v1/jobs/classify`**
  - Request: `{"text": "السخان بيسرب مية في الحمام ضروري"}`
  - Response (`200`):
    ```json
    {
      "category": "plumbing",
      "category_name_ar": "سباكة",
      "subcategory": "heater",
      "confidence": 0.97,
      "needs_clarification": false,
      "alternatives": [{"subcategory": "heater", "category": "plumbing", "sub_name_ar": "سخانات", "confidence": 0.97}],
      "missing_details": [{"field": "location", "question_ar": "انت في انهي مدينة / منطقة؟"}],
      "extracted": {"city": null, "urgency": 2, "size_level": 1},
      "follow_up_questions_ar": ["انت في انهي مدينة / منطقة؟"]
    }
    ```
    When `confidence < 0.40`, `category` and `subcategory` are `null` and `needs_clarification` is `true`.
- **`POST /api/v1/jobs`** (`JobCreateRequest`):
  - Required: `title`, `description`, `city`.
  - Optional: `category_slug`, `subcategory_slug`, `district`, `address`, `latitude`, `longitude`, `urgency` (`0..2`, default `1`), `size_level` (`0..2`, default `1`), `materials_included` (`bool`), `budget_min_egp`, `budget_max_egp` (`>= budget_min_egp`), `budget_level` (`0.40..2.00`), `status` (`"draft"` | `"open"`, default `"open"`), `run_ai_classification` (`bool`, default `true`), `workers_needed` (`1..200`, default `1`), `min_experience_years` (`0..60`, default `0`), `start_in_days`, `requested_start_date`, `industrial_requirements`.
  - Response (`201`): `Job` object (includes `ai_status`, `ai_category`, `ai_subcategory`, `ai_confidence`, `ai_needs_clarification`, `ai_alternatives`, `ai_missing_details`, `ai_follow_up_questions`, `ai_extracted`, `ai_classification_overridden`, `images[]`).
- **`POST /api/v1/jobs/{id}/images`** (`multipart/form-data`): returns `201` with `{"images": [JobImage]}`.
- **`GET /api/v1/jobs/{id}/matches?top_n=10&max_distance_km=60`** (pass `max_distance_km=null` or `none` to disable radius limit)
  - Response (`200`):
    ```json
    {
      "job_id": "uuid",
      "fallback_mode": false,
      "ranking": [
        {
          "rank": 1,
          "craftsman_id": "uuid",
          "score": 2.31,
          "distance_km": 2.4,
          "reasons_ar": ["قريب منك", "تقييم مرتفع"],
          "craftsman": { ... }
        }
      ]
    }
    ```
- **`POST /api/v1/jobs/{id}/team-match`**
  - Request: `{"top_n": 20}` (1..50, optional)
  - Response (`200`):
    ```json
    {
      "job_id": "uuid",
      "fallback_mode": false,
      "ranking": [ ... ],
      "team": [ { "craftsman_id": "uuid", "score": 1.9, "craftsman": { ... } } ],
      "shortfall": 0
    }
    ```
- **`POST /api/v1/jobs/estimate-price`**
  - Request: `text` OR structured `{subcategory, city, urgency, size_level, materials_included, craftsman_rating, craftsman_experience}`.
  - Response (`200`):
    `{"subcategory": "interior", "currency": "EGP", "low": 8350, "median": 11910, "high": 16740, "note_ar": "...", "informational_only": true}`

### Quotations & Bookings
- **`POST /api/v1/jobs/{id}/quotes`**: `{proposed_price_egp, description, estimated_duration_days, proposed_availability, expires_at}` → `201` (`Quote`).
- **`POST /api/v1/quotes/{id}/accept`**: `{scheduled_date, notes}` (both optional) → `200`:
  ```json
  {
    "quote": { ... },
    "booking": { ... }
  }
  ```
- **`POST /api/v1/bookings`**: Direct hire (`{job_id, craftsman_id, scheduled_date, start_time, end_time, notes}`) → `201` (`Booking` with `status="requested"`).
- **Booking State Transitions**:
  - `requested` → `confirmed` (`POST /confirm` by **craftsman only**) | `reschedule_requested` | `cancelled`
  - `confirmed` → `reschedule_requested` | `in_progress` (`POST /start`) | `completed` (`POST /complete`) | `cancelled`
  - `reschedule_requested` → `confirmed` (`POST /confirm` by non-requesting party) | `cancelled`
  - `in_progress` → `completed` (`POST /complete`) | `cancelled`
  - **Completion Rule:** Calling `POST /bookings/{id}/complete` sets `completion_confirmed_by_client` or `completion_confirmed_by_craftsman`; the booking becomes `completed` only when **both** parties have confirmed.
- **`GET /api/v1/jobs/{id}/assignments`**: Returns `{"workers_needed": 4, "assignments": [Booking]}`.

### Messaging & Notifications (REST)
- **`POST /api/v1/conversations`**: `{recipient_id, job_id?, booking_id?, title?}` → `201` (`Conversation`, or existing matching conversation).
- **`POST /api/v1/conversations/{id}/messages`**: `{body?, attachment?}` → `201` (`Message`; at least one of `body` or `attachment` required).
- **`POST /api/v1/conversations/{id}/read`**: `{message_id?}` → `200` `{"marked_read": <int>}`.
- **`GET /api/v1/notifications/unread-count`**: `200` `{"unread_count": <int>}`.
- **`POST /api/v1/notifications/read-all`**: `200` `{"marked_read": <int>}`.

### Reviews & Moderation
- **`POST /api/v1/bookings/{id}/reviews`**: `{rating: 1..5, text}` → `201` (`Review`). Only booking client, only when booking `status="completed"`, one review per booking (`409` on duplicate).
- **`GET /api/v1/craftsmen/{id}/reviews/summary`**: `200`
  `{"craftsman_id": "uuid", "n_used": 5, "n_excluded": 0, "avg_rating": 4.8, "aspects": {...}, "summary_ar": "...", "fallback_mode": false}`

### Verification & Administration
- **`POST /api/v1/craftsman-applications`** (`multipart/form-data` recommended):
  - Fields: `national_id` (14-digit string, write-only, never returned), `full_name`, `birth_date` (`YYYY-MM-DD`), `gender` (`"male"`|`"female"`), `governorate`, `phone`, `category_slug`, `subcategory_slug`, `experience_years`, `proof_docs_count`, `id_name_on_card`, optional file `id_image`.
  - Returns `201` (`CraftsmanApplication` with `has_id_image`, `id_image_expires_at`, `ai_trust_score`, `ai_recommendation`, `ai_verification_result`, `documents[]`).
- **`GET /api/v1/admin/dashboard`**:
  - For `main_admin`: `{"scope": "platform", "users": {...}, "verification": {...}, "marketplace": {...}, "moderation": {...}}`
  - For `sub_admin`: `{"scope": "trade", "trade_category": {"id", "slug", "name_ar"}, "craftsmen": {...}, "verification": {...}, "marketplace": {...}, "moderation": {...}}`
- **`GET /api/v1/admin/applications/{id}/id-document`**:
  - Returns raw decrypted image bytes (`Content-Type: application/octet-stream`, `Cache-Control: no-store, no-cache, must-revalidate, max-age=0`). Fetch via authenticated `fetch`/`axios` (`responseType: 'blob'`) rather than unauthenticated `<img>` tags, and display only in-memory object URLs (`URL.createObjectURL`), revoking them on unmount.

---

## 5. Required HTTP Headers & CORS

| Context | Required Headers |
|---|---|
| Standard JSON Requests | `Content-Type: application/json`, `Accept: application/json` |
| Protected Endpoints | `Authorization: Bearer <access_token>` |
| File Upload Endpoints | `Content-Type: multipart/form-data; boundary=...` (let browser/`FormData` set boundary automatically — do **not** hardcode `application/json`) |
| CORS Expectations | `Origin` must be in `CORS_ALLOWED_ORIGINS` (defaults: `http://localhost:3000,http://localhost:5173`). `CORS_ALLOW_CREDENTIALS = True`. |
| Never Send from Frontend | Do **not** invent or send `X-API-Key` (`AI_SERVICE_API_KEY`) or ID encryption secrets from client code — those stay server-to-server between Django and Flask. |

---

## 6. Error Response Format

All DRF, Django, and domain errors are normalized by `apps.common.exceptions.custom_exception_handler`:

```json
{
  "error": {
    "code": "string_machine_code",
    "message": "Human-readable summary message.",
    "details": {}
  }
}
```

### Normalization Rules & Common Codes
- If the underlying error details are a list, `details` becomes `{"errors": [...]}`.
- If details are scalar, `details` becomes `{"detail": "..."}`.
- Field validation errors (`400`) place field-keyed messages inside `details`, e.g. `{"error": {"code": "invalid", "message": "Validation failed.", "details": {"proposed_price_egp": ["..."]}}}`.
- **Common Domain / Framework `code` & HTTP Status Pairs:**
  - `400`: `validation_error`, `invalid`, `invalid_state_transition` (e.g. invalid job/booking transition; `details` includes `current_status`, `requested_status`, `allowed`)
  - `401`: `not_authenticated`, `authentication_failed`, `token_not_valid`
  - `403`: `permission_denied` (role mismatch, ownership failure, suspended/inactive user, trade-scope violation)
  - `404`: `not_found`
  - `409`: `conflict` (duplicate active booking/review/quote, workers capacity reached)
  - `429`: `throttled`
  - `500`: `internal_server_error`
  - `503`: `ai_service_unavailable` (when an AI call has no fallback, such as `classify_job_text` / `estimate_price`)

---

## 7. WebSocket URLs, Authentication & Message Formats

### Routes
- **Conversation Chat:** `ws://<host>:8001/ws/conversations/<uuid:conversation_id>/`
- **User Notifications:** `ws://<host>:8001/ws/notifications/`

### Authentication & Handshake Close Codes
Handled by `JWTAuthMiddleware` (`apps/messaging/middleware.py`):
1. Provide **valid JWT access token** either via:
   - Header: `Authorization: Bearer <access_token>`, **or**
   - Query string: `?token=<access_token>` (standard browser `WebSocket` API option).
2. Handshake rejection close codes:
   - `4001`: Missing/invalid/expired JWT, inactive user, or suspended user (`is_suspended=true`).
   - `4003`: Authenticated user is not a participant of `<conversation_id>`, or user became suspended/removed during an active session.

> [!WARNING]
> Because browser `WebSocket` constructors cannot set custom `Authorization` headers, the frontend will typically use `?token=<access_token>`. Treat that URL as sensitive (do not log full URLs client-side, and configure reverse proxies to strip/avoid logging query strings in production).

### `/ws/conversations/<uuid:conversation_id>/` Payloads

**Client → Server (`send_json`):**
- Send a text message (defaults to `action: "send_message"` if `action` omitted; attachments must be sent via `POST /api/v1/conversations/{id}/messages`):
  ```json
  {
    "action": "send_message",
    "body": "السلام عليكم، متاح بكرة الساعة 10؟"
  }
  ```
- Mark messages read:
  ```json
  {
    "action": "mark_read",
    "message_id": "optional-uuid"
  }
  ```

**Server → Client Events:**
- New message (broadcast after DB commit for both WS-sent and REST-sent messages):
  ```json
  {
    "type": "message",
    "message": {
      "id": "uuid",
      "conversation_id": "uuid",
      "sender_id": "uuid",
      "sender_email": "user@example.com",
      "body": "السلام عليكم، متاح بكرة الساعة 10؟",
      "created_at": "2026-12-04T15:10:00+00:00"
    }
  }
  ```
- Read receipt:
  ```json
  {
    "type": "read_receipt",
    "conversation_id": "uuid",
    "user_id": "uuid",
    "read_at": "2026-12-04T15:11:00+00:00"
  }
  ```
- Error frame:
  ```json
  {
    "type": "error",
    "message": "Message body cannot be empty."
  }
  ```

### `/ws/notifications/` Payloads
Read-only push stream. Server pushes notification objects whenever persisted events commit:
```json
{
  "id": "uuid",
  "event_type": "new_quotation | quote_accepted | quote_rejected | new_job_match | hiring_request | booking_confirmed | schedule_change | booking_completed | booking_cancelled | new_message | new_review | application_status | moderation_decision",
  "title": "New quotation received",
  "body": "...",
  "payload": { "job_id": "uuid", "quote_id": "uuid" },
  "is_read": false,
  "created_at": "2026-12-04T15:12:00+00:00"
}
```

---

## 8. File Upload Requirements

### Validation Rules (`apps/common/validators.py` & `config/settings/base.py`)
- **Images (`MAX_IMAGE_UPLOAD_BYTES = 5 MB`):**
  - Extensions: `jpg`, `jpeg`, `png`, `webp`.
  - Validated with **Pillow (`Image.verify()`)** — spoofed extensions or non-image bytes are rejected.
  - Accepted MIME types: `image/jpeg`, `image/png`, `image/webp`.
- **Documents (`MAX_DOCUMENT_UPLOAD_BYTES = 8 MB`):**
  - Extensions: `jpg`, `jpeg`, `png`, `webp`, `pdf`.
  - PDFs must have valid MIME (`application/pdf` / `application/x-pdf`) **and** `%PDF-` header magic bytes. Non-PDFs undergo full image validation.
- **Filenames:** Path traversal (`../`, `\`), null bytes, and leading dots are sanitized/rejected (`sanitize_upload_filename`).

### Multipart Field Names by Endpoint
| Endpoint | Multipart Field Name(s) | Rule / Limit |
|---|---|---|
| `PATCH /api/v1/profiles/me` | `photo` (customer/craftsman) or `logo` (company) | Image (`<= 5 MB`) |
| `POST /api/v1/craftsmen/me/portfolio` | `images` (multiple, optional inline) | Images (`<= 5 MB` each) |
| `POST /api/v1/craftsmen/me/portfolio/{id}/images` | `images` (list) or `image` (single), plus optional `caption` | Images (`<= 5 MB` each) |
| `POST /api/v1/craftsmen/me/certificates` | `document` (optional), plus `title`, `issuer`, `issued_year` | Document (`<= 8 MB`, image or PDF) |
| `POST /api/v1/jobs/{id}/images` | `images` (list) or `image` (single) | Images (`<= 5 MB` each) |
| `POST /api/v1/conversations/{id}/messages` | `attachment` (optional), plus `body` | Document (`<= 8 MB`, image or PDF) |
| `POST /api/v1/reports` | `evidence` (optional), plus `target_type`, `target_id`, `reason`, `description` | Document (`<= 8 MB`, image or PDF) |
| `POST /api/v1/craftsman-applications` | `id_image` (optional), plus application fields | Image (`<= 5 MB`), encrypted at rest (Fernet), purged after `ID_IMAGE_RETENTION_DAYS` (default `30`) |
| `POST /api/v1/craftsman-applications/{id}/documents` | `file` (required), plus `document_type`, `notes` | Document (`<= 8 MB`, image or PDF) |
| `POST /api/v1/company-verifications` | Any/all of: `commercial_register`, `tax_card`, `document` (+ optional `document_type`), plus form fields | Documents (`<= 8 MB` each, image or PDF) |

---

## 9. Environment Variables

### Django Backend (`backend/.env` — from `backend/.env.example`)
- **Core Django:**
  - `DJANGO_SETTINGS_MODULE` (`config.settings.dev` locally; `config.settings.prod` in production)
  - `DJANGO_SECRET_KEY` (must NOT start with `dev-only-` or `change-me` when using `prod`)
  - `DJANGO_DEBUG` (`True` / `False`)
  - `DJANGO_ALLOWED_HOSTS` (comma-separated, e.g. `localhost,127.0.0.1,0.0.0.0,backend`)
- **Database & Cache / Channels:**
  - `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`, `DATABASE_URL`
  - `USE_SQLITE` (`False` for PostgreSQL; set `True` only for local dev without PostgreSQL)
  - `REDIS_URL` (`redis://redis:6379/0` or `redis://127.0.0.1:6379/0`)
  - `USE_IN_MEMORY_CHANNELS` (`False` with Redis; set `True` only for local dev without Redis)
- **CORS & Auth:**
  - `CORS_ALLOWED_ORIGINS` (comma-separated, e.g. `http://localhost:3000,http://localhost:5173`)
  - `JWT_ACCESS_TOKEN_LIFETIME_MINUTES` (default `15`)
  - `JWT_REFRESH_TOKEN_LIFETIME_DAYS` (default `7`)
- **AI Microservice Integration:**
  - `AI_SERVICE_URL` (`http://ai-service:8000` in Docker, `http://127.0.0.1:8000` native local)
  - `AI_SERVICE_API_KEY` (must match Flask `SANAII_API_KEY` when set)
  - `AI_SERVICE_TIMEOUT_SECONDS` (default `12.0`)
  - `AI_SERVICE_CONNECT_TIMEOUT_SECONDS` (default `3.0`)
- **Encryption, Storage & Company Docs:**
  - `ID_ENCRYPTION_KEY` (valid Fernet base64 key — mandatory in `prod`)
  - `ID_HASH_SECRET` (long random hex secret — mandatory in `prod`)
  - `ID_IMAGE_RETENTION_DAYS` (default `30`)
  - `STORAGE_BACKEND` (`local` or `s3`)
  - `PRIVATE_STORAGE_ROOT`, `MEDIA_ROOT` (when `STORAGE_BACKEND=local`)
  - `AWS_STORAGE_BUCKET_NAME`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_S3_REGION_NAME`, `AWS_S3_ENDPOINT_URL` (when `STORAGE_BACKEND=s3`)
  - `COMPANY_VERIFICATION_REQUIRED_DOCS` (e.g. `commercial_register,tax_card`)

### Flask AI Service (`ai-service/.env` — from `ai-service/.env.example`)
- `PORT` (default `8000`)
- `SANAII_API_KEY`
- `SANAII_ID_SALT`
- `SANAII_REGISTRY_PATH` (default `models/registry.json`)
- `ANTHROPIC_API_KEY` (optional, blank uses deterministic templates)
- `SANAII_LLM_MODEL` (default `claude-sonnet-5-5`)
- `TESSERACT_CMD` (Windows path to `tesseract.exe` if not on `PATH`)

---

## 10. How to Start Django & Flask AI Services Locally

### Option A — Docker Compose (Recommended Full Stack: PostgreSQL 16 + Redis 7 + AI + Django ASGI)
From the repository root (`sanaii-network-main/`):
```powershell
docker compose up --build -d
# First-time Main Admin account:
docker compose exec backend python manage.py createsuperuser
# Verify health:
curl http://localhost:8001/api/v1/health/
```
`backend` automatically waits for healthy PostgreSQL/Redis/AI, runs `migrate`, runs `seed_initial_data`, runs `collectstatic`, and starts `daphne` on `:8001`.

### Option B — Native Windows PowerShell (No Docker: SQLite + InMemoryChannels + Local Flask AI)
Open **two PowerShell terminals**:

**Terminal 1 — Flask AI Microservice (`:8000`):**
```powershell
cd c:\Users\maraw\Downloads\sanaii-network-main\ai-service
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env -ErrorAction SilentlyContinue
python -m sanaii_ai.train_all --fast   # only needed once if models/ is empty
python -m sanaii_ai.api                # starts Flask on http://127.0.0.1:8000
```

**Terminal 2 — Django ASGI Backend (`:8001`):**
```powershell
cd c:\Users\maraw\Downloads\sanaii-network-main\backend
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env -ErrorAction SilentlyContinue
# Ensure backend/.env has:
#   USE_SQLITE=True
#   USE_IN_MEMORY_CHANNELS=True
#   AI_SERVICE_URL=http://127.0.0.1:8000
python manage.py migrate
python manage.py seed_initial_data
daphne -b 0.0.0.0 -p 8001 config.asgi:application
```

### Option C — Native Linux / macOS
Use `source .venv/bin/activate` and `cp .env.example .env` instead of PowerShell commands; everything else is identical (`python -m sanaii_ai.api` and `daphne -b 0.0.0.0 -p 8001 config.asgi:application`). Note: In production, schedule `python manage.py cleanup_expired_id_documents` daily for National ID retention cleanup.

---

## 11. Known Limitations, Discrepancies & Unverified Integrations

1. **Docker / PostgreSQL 16 / Redis 7 Unverified on This Windows Host:**
   - Local verification passed (`37` backend `pytest` tests including live Flask AI subprocess, `22` passed / `1` skipped AI unit tests, `manage.py check`, `makemigrations --check --dry-run`, `spectacular --validate --fail-on-warn`).
   - However, Docker CLI, `psql`, and `redis-server` are not installed on this Windows host, so PostgreSQL 16 migrations, `RedisCache`, `RedisChannelLayer`, multi-process WebSocket fan-out, and `docker compose` startup order remain **unverified live** until executed in Docker or CI.
2. **Tesseract OCR Missing on Host (AI Test Skipped):**
   - On hosts without the `tesseract` binary (including this Windows machine), `test_verify_id_with_image` is skipped and `/verify-id` reports `ocr.ok = false` / `ocr.error = "ocr_engine_unavailable"` while still running deterministic 14-digit ID parsing, form consistency checks, and hash duplicate detection. Inside `ai-service/Dockerfile`, `tesseract-ocr` is installed.
3. **Unverified Optional Cloud/External Integrations:**
   - **S3 / MinIO Private Storage (`STORAGE_BACKEND=s3`)** and **Anthropic LLM Profile Polishing (`ANTHROPIC_API_KEY`)** have not been tested against live remote services.
4. **Synthetic AI Models & Single-File Duplicate Registry:**
   - Per `ai-service/README.md`, ML models are trained on synthetic data (not production-calibrated accuracy).
   - Flask's `SANAII_REGISTRY_PATH=models/registry.json` is file-backed; under `gunicorn -w 2`, concurrent duplicate-ID writes rely on local file I/O (not shared across separate replicas).
5. **Minor OpenAPI Schema Annotations vs Runtime Payloads:**
   - Several endpoints declare `@extend_schema(responses=Serializer(many=True))` or `OpenApiTypes.OBJECT` while runtime responses actually return DRF pagination envelopes (`{count, next, previous, results}`) or `201 Created`:
     - Paginated at runtime: `GET /api/v1/jobs`, `GET /api/v1/jobs/{id}/quotes`, `GET /api/v1/bookings`, `GET /api/v1/conversations`, `GET /api/v1/conversations/{id}/messages`.
     - Wrapped object at runtime: `GET /api/v1/jobs/{id}/assignments` (`{workers_needed, assignments}`), `POST /api/v1/jobs/{id}/images` (`{images}`), `POST /api/v1/craftsmen/me/portfolio/{id}/images` (`{images}`).
     - Actual `201 Created` on creation: `POST /api/v1/jobs`, `POST /api/v1/jobs/{id}/quotes`, `POST /api/v1/bookings`, `POST /api/v1/bookings/{id}/reviews`, `POST /api/v1/conversations`, `POST /api/v1/conversations/{id}/messages`, `POST /api/v1/reports`, `POST /api/v1/craftsman-applications`, `POST /api/v1/company-verifications`, `POST /api/v1/admin/categories`, `POST /api/v1/admin/subcategories`, `POST /api/v1/admin/sub-admins`.
6. **Stale `backend/docs/API_REFERENCE.md` Note:**
   - `backend/docs/API_REFERENCE.md` omits 3 newer admin routes (`POST /api/v1/admin/company-verifications/{id}/request-documents`, `GET/POST /api/v1/admin/subcategories`, `PATCH /api/v1/admin/subcategories/{id}`) that **are** live in `apps/administration/urls.py` and documented above.
