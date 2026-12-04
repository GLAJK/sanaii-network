# Architecture & Design Decisions

## System Topology

```mermaid
flowchart LR
    FE[React Frontend] -->|HTTPS REST /api/v1/*| BE[Django + DRF + Daphne ASGI]
    FE -->|WSS /ws/conversations & /ws/notifications| BE
    BE -->|Django ORM| PG[(PostgreSQL 16)]
    BE -->|Channel Layer| RD[(Redis 7)]
    BE -->|JSON / Multipart over HTTP + X-API-Key| AI[Flask AI Microservice]
    BE -->|Encrypted Blobs| PRIV[(Private Encrypted Storage)]
```

## Architectural Boundaries

1. **Microservice separation:** The Flask AI service (`ai-service/`) remains an independent service. The Django backend owns persistence, authentication, RBAC, workflows, state machines, and orchestration; the AI service owns ML inference and OCR.
2. **Modular Django apps (`backend/apps/`):**
   - `common`: Base UUID models, standard error envelope (`{"error":{"code","message","details"}}`), pagination, centralized permissions, Fernet/HMAC storage, file & phone validators, log scrubbing filter.
   - `accounts`: Custom `User` model, `AdminProfile`, `SubAdminScope`, SimpleJWT auth with active/non-suspended verification on every request.
   - `categories` & `locations`: Seeded AI trade taxonomy (7 categories, 19 subcategories) and 9 AI-supported Egyptian cities plus coordinate validation.
   - `profiles`, `companies`, `portfolios`: Role-specific profiles, multi-area craftsman coverage, portfolio/skills/certificate CRUD, discovery search, map coordinates.
   - `jobs`, `matching`, `quotations`, `bookings`: Unified customer & company job model, job & booking state machines, AI matching orchestration, concurrency-safe quote acceptance (`select_for_update`), and scheduling (no payment processing).
   - `messaging` & `notifications`: JWT-authenticated WebSocket consumers (`/ws/conversations/{id}/`, `/ws/notifications/`) backed by Redis and persisted in PostgreSQL before broadcast (`transaction.on_commit`).
   - `reviews` & `moderation`: Booking-gated reviews with server-computed behavioral metadata, AI moderation triage, abuse reporting.
   - `verification`: Craftsman National-ID verification (encrypted private image storage, HMAC duplicate check, AI trust score decision support) and separate Company verification.
   - `administration`: Main Admin & trade-scoped Sub-Admin dashboards, approvals, category/sub-admin management, and `AuditLog`.
   - `ai_integration`: Centralized `httpx` `AIClient` with connect/read timeouts, safe retries, error mapping, and graceful degradation.

## Documented Assumptions

1. **No Raw National-ID Persistence:** Raw 14-digit national IDs are validated transiently in memory, hashed with HMAC-SHA256 (`ID_HASH_SECRET`) for duplicate checks, and forwarded only to `/verify-id`; the raw 14-digit number is never stored in PostgreSQL or returned in API payloads.
2. **Normalized Pricing & Budget Levels:** AI `/match` uses relative factors (`price_level` / `budget_level` around `1.0`). When clients provide EGP budgets (`budget_max_egp`), the backend normalizes them against subcategory reference medians rather than passing raw EGP amounts.
3. **Company Verification Policy:** Because exact legal document requirements vary, `COMPANY_VERIFICATION_REQUIRED_DOCS` is configurable via environment variable (default: `commercial_register,tax_card`).
4. **Multi-Worker Company Hiring:** Company jobs (`workers_needed > 1`) remain open/matching as partial quotes are accepted until accepted positions reach `workers_needed`, creating one `Booking` assignment per hired craftsman.
5. **Booking Completion:** Craftsmen may mark work finished (`completion_confirmed_by_craftsman`), while the client's completion confirmation transitions the booking to `completed` and unlocks review eligibility.
6. **Sub-Admin Scope:** Each Sub-Admin maps 1-to-1 to a single trade `Category` via `SubAdminScope`. Company verifications and platform-wide category/user management are restricted to `Main Admin`.
