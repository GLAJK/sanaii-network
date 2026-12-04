# API & WebSocket Reference (`/api/v1/`)

Live OpenAPI 3 documentation is served automatically at:
- Swagger UI: `/api/v1/docs/`
- ReDoc: `/api/v1/redoc/`
- OpenAPI JSON/YAML: `/api/v1/schema/`

## Standard Formats

### Pagination
`GET` collection endpoints use page-number pagination (`page`, `page_size` up to 100):
```json
{
  "count": 42,
  "next": "http://.../api/v1/craftsmen?page=2",
  "previous": null,
  "results": [...]
}
```

### Error Envelope
All error responses return:
```json
{
  "error": {
    "code": "validation_error",
    "message": "Validation failed.",
    "details": {}
  }
}
```

---

## REST Endpoints

### System, Categories & Locations
| Method | Path | Auth | Role | Summary |
|---|---|---|---|---|
| `GET` | `/api/v1/health/` | Public | Any | Database & AI service health check |
| `GET` | `/api/v1/categories` | Public | Any | Active trade categories & subcategories |
| `GET` | `/api/v1/locations/cities` | Public | Any | Seeded AI-supported Egyptian cities & coordinates |

### Authentication
| Method | Path | Auth | Role | Summary |
|---|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Public | Customer / Craftsman / Company | Register account & initialize role profile (`201`) |
| `POST` | `/api/v1/auth/login` | Public | Active non-suspended | Authenticate email/password & return JWT pair (`200`/`401`) |
| `POST` | `/api/v1/auth/token/refresh` | Public | Active non-suspended | Rotate & blacklist refresh token |
| `POST` | `/api/v1/auth/logout` | Bearer | Any authenticated | Blacklist refresh token |
| `GET` | `/api/v1/auth/me` | Bearer | Any authenticated | Current user metadata & Sub-Admin trade scope |
| `POST` | `/api/v1/auth/change-password` | Bearer | Any authenticated | Change password with validator checks |

### Profiles, Portfolios & Discovery
| Method | Path | Auth | Role | Summary |
|---|---|---|---|---|
| `GET` | `/api/v1/profiles/me` | Bearer | Any | Retrieve role-specific profile |
| `PATCH` | `/api/v1/profiles/me` | Bearer | Customer / Craftsman / Company | Update own editable profile fields (read-only metrics ignored) |
| `GET` | `/api/v1/craftsmen` | Public | Any | Filter craftsmen (`category`, `subcategory`, `city`, `district`, `lat`, `lon`, `max_distance_km`, `min_rating`, `price_min`, `price_max`, `verified`, `available_now`, `min_experience`, `skill`, `q`, `ordering`) |
| `GET` | `/api/v1/craftsmen/map` | Public | Any | Geo-coordinates of craftsman service areas for map display |
| `GET` | `/api/v1/craftsmen/{id}` | Public | Any | Public craftsman profile |
| `GET` | `/api/v1/companies/{id}` | Public | Any | Public company profile |
| `GET/POST` | `/api/v1/craftsmen/me/service-areas` | Bearer | Craftsman | List or add service area |
| `DELETE` | `/api/v1/craftsmen/me/service-areas/{id}` | Bearer | Craftsman (owner) | Delete service area |
| `POST` | `/api/v1/craftsmen/me/profile-assistant` | Bearer | Craftsman | Generate draft Arabic bio, headline, skills & tips via AI |
| `GET/POST` | `/api/v1/craftsmen/me/portfolio` | Bearer | Craftsman | List or create portfolio items |
| `GET/PATCH/DELETE` | `/api/v1/craftsmen/me/portfolio/{id}` | Bearer | Craftsman (owner) | Manage own portfolio item |
| `POST` | `/api/v1/craftsmen/me/portfolio/{id}/images` | Bearer | Craftsman (owner) | Upload multiple portfolio photos |
| `DELETE` | `/api/v1/craftsmen/me/portfolio/{id}/images/{image_id}` | Bearer | Craftsman (owner) | Delete portfolio photo |
| `GET/POST` | `/api/v1/craftsmen/me/skills` | Bearer | Craftsman | List or add skills |
| `DELETE` | `/api/v1/craftsmen/me/skills/{id}` | Bearer | Craftsman (owner) | Remove skill |
| `GET/POST` | `/api/v1/craftsmen/me/certificates` | Bearer | Craftsman | List or upload certificates |
| `DELETE` | `/api/v1/craftsmen/me/certificates/{id}` | Bearer | Craftsman (owner) | Remove certificate |

### Jobs, Matching & Price Estimation
| Method | Path | Auth | Role | Summary |
|---|---|---|---|---|
| `POST` | `/api/v1/jobs/classify` | Bearer | Any | Preview AI classification for Arabic job text |
| `POST` | `/api/v1/jobs/estimate-price` | Bearer | Any | Informational EGP price range via AI (`informational_only: true`) |
| `POST` | `/api/v1/jobs` | Bearer | Customer / Company | Create job / workforce request with AI classification & fallback |
| `GET` | `/api/v1/jobs` | Bearer | Scoped by role | List visible jobs |
| `GET/PATCH` | `/api/v1/jobs/{id}` | Bearer | Owner / Eligible | View or update job / override AI classification |
| `POST` | `/api/v1/jobs/{id}/images` | Bearer | Owner | Upload job photos |
| `POST` | `/api/v1/jobs/{id}/close` | Bearer | Owner | Close job |
| `POST` | `/api/v1/jobs/{id}/cancel` | Bearer | Owner | Cancel job |
| `GET` | `/api/v1/jobs/{id}/matches` | Bearer | Owner | AI craftsman ranking (`top_n`, `max_distance_km=60`) |
| `POST` | `/api/v1/jobs/{id}/team-match` | Bearer | Company owner / Main Admin | Verified-only company team matching & shortfall |

### Quotations & Bookings
| Method | Path | Auth | Role | Summary |
|---|---|---|---|---|
| `POST` | `/api/v1/jobs/{id}/quotes` | Bearer | Craftsman | Submit quotation (`409` on duplicate active quote) |
| `GET` | `/api/v1/jobs/{id}/quotes` | Bearer | Job owner / Quoting craftsman | List quotes |
| `GET` | `/api/v1/quotes/{id}` | Bearer | Job owner / Quoting craftsman | Quote details |
| `POST` | `/api/v1/quotes/{id}/accept` | Bearer | Job owner | Accept quote & atomically create booking |
| `POST` | `/api/v1/quotes/{id}/reject` | Bearer | Job owner | Reject quote |
| `POST` | `/api/v1/quotes/{id}/withdraw` | Bearer | Quoting craftsman | Withdraw pending quote |
| `GET` | `/api/v1/jobs/{id}/assignments` | Bearer | Company owner / Main Admin | Workforce bookings for company request |
| `GET/POST` | `/api/v1/bookings` | Bearer | Customer / Company / Craftsman | List my bookings or create direct booking |
| `GET/PATCH` | `/api/v1/bookings/{id}` | Bearer | Participant / Scoped Admin | Get or update booking schedule |
| `POST` | `/api/v1/bookings/{id}/confirm` | Bearer | Participant | Craftsman confirms request or other party confirms reschedule |
| `POST` | `/api/v1/bookings/{id}/reschedule` | Bearer | Participant | Request reschedule date/time |
| `POST` | `/api/v1/bookings/{id}/start` | Bearer | Participant | Mark work in progress |
| `POST` | `/api/v1/bookings/{id}/complete` | Bearer | Participant | Craftsman marks done; Client confirms completion |
| `POST` | `/api/v1/bookings/{id}/cancel` | Bearer | Participant | Cancel booking |

### Messaging & Notifications
| Method | Path | Auth | Role | Summary |
|---|---|---|---|---|
| `GET/POST` | `/api/v1/conversations` | Bearer | Participant | List or open conversation |
| `GET/POST` | `/api/v1/conversations/{id}/messages` | Bearer | Participant | Load history or send message |
| `POST` | `/api/v1/conversations/{id}/read` | Bearer | Participant | Mark messages read |
| `GET` | `/api/v1/notifications` | Bearer | Any | List persistent notifications |
| `GET` | `/api/v1/notifications/unread-count` | Bearer | Any | Unread count |
| `POST` | `/api/v1/notifications/{id}/read` | Bearer | Recipient | Mark one notification read |
| `POST` | `/api/v1/notifications/read-all` | Bearer | Recipient | Mark all read |

### Reviews, Reports & Verification
| Method | Path | Auth | Role | Summary |
|---|---|---|---|---|
| `POST` | `/api/v1/bookings/{id}/reviews` | Bearer | Completed booking client | Submit review (AI moderated) |
| `GET` | `/api/v1/craftsmen/{id}/reviews` | Public | Any | Published reviews for craftsman |
| `GET` | `/api/v1/craftsmen/{id}/reviews/summary` | Public | Any | AI summary of genuine published reviews |
| `POST` | `/api/v1/reports` | Bearer | Any | File abuse report |
| `GET` | `/api/v1/reports/me` | Bearer | Reporter | List own reports |
| `POST` | `/api/v1/craftsman-applications` | Bearer | Craftsman | Submit National-ID verification application |
| `GET` | `/api/v1/craftsman-applications/me` | Bearer | Craftsman | List own applications |
| `GET` | `/api/v1/craftsman-applications/{id}` | Bearer | Owner / Scoped Admin | Application details (never returns raw national ID) |
| `POST` | `/api/v1/craftsman-applications/{id}/documents` | Bearer | Applicant | Upload supporting proof documents |
| `POST` | `/api/v1/company-verifications` | Bearer | Company | Submit business verification documents |
| `GET` | `/api/v1/company-verifications/me` | Bearer | Company | List own company verification submissions |

### Administration (Main Admin & Trade-Scoped Sub-Admin)
| Method | Path | Auth | Role | Summary |
|---|---|---|---|---|
| `GET` | `/api/v1/admin/dashboard` | Bearer | Main Admin / Sub-Admin | Platform or trade-scoped metrics |
| `GET` | `/api/v1/admin/applications` | Bearer | Main Admin / Sub-Admin | List craftsman applications |
| `POST` | `/api/v1/admin/applications/{id}/approve` | Bearer | Main Admin / Sub-Admin | Approve application & grant verified badge |
| `POST` | `/api/v1/admin/applications/{id}/reject` | Bearer | Main Admin / Sub-Admin | Reject application |
| `POST` | `/api/v1/admin/applications/{id}/request-documents` | Bearer | Main Admin / Sub-Admin | Request more documents |
| `GET` | `/api/v1/admin/applications/{id}/id-document` | Bearer | Main Admin / Sub-Admin | Decrypt & stream applicant ID image |
| `GET` | `/api/v1/admin/company-verifications` | Bearer | Main Admin | List company verifications |
| `POST` | `/api/v1/admin/company-verifications/{id}/approve` | Bearer | Main Admin | Approve company verification |
| `POST` | `/api/v1/admin/company-verifications/{id}/reject` | Bearer | Main Admin | Reject company verification |
| `GET` | `/api/v1/admin/reports` | Bearer | Main Admin / Sub-Admin | List abuse reports |
| `POST` | `/api/v1/admin/reports/{id}/resolve` | Bearer | Main Admin / Sub-Admin | Resolve/dismiss report |
| `GET` | `/api/v1/admin/reviews/pending` | Bearer | Main Admin / Sub-Admin | List pending/hidden reviews |
| `POST` | `/api/v1/admin/reviews/{id}/moderate` | Bearer | Main Admin / Sub-Admin | Publish, hide, or reject review |
| `GET/POST` | `/api/v1/admin/categories` | Bearer | Main Admin | List all or create trade categories |
| `PATCH` | `/api/v1/admin/categories/{id}` | Bearer | Main Admin | Activate/deactivate or rename category |
| `GET/POST` | `/api/v1/admin/sub-admins` | Bearer | Main Admin | List or create Sub-Admin assigned to 1 trade |
| `GET` | `/api/v1/admin/users` | Bearer | Main Admin | List platform users |
| `POST` | `/api/v1/admin/users/{id}/suspend` | Bearer | Main Admin | Suspend user account |
| `POST` | `/api/v1/admin/users/{id}/activate` | Bearer | Main Admin | Activate user account |
| `GET` | `/api/v1/admin/audit-logs` | Bearer | Main Admin / Sub-Admin | Audit log history |

---

## WebSocket Events

Authenticate via `Authorization: Bearer <access_token>` header or `?token=<access_token>` query parameter.

- **Chat:** `ws://<host>/ws/conversations/{conversation_id}/`
  - Client -> Server:
    - `{"action": "send_message", "body": "..."}`
    - `{"action": "mark_read", "message_id": "<uuid-optional>"}`
  - Server -> Client:
    - `{"type": "message", "message": {"id", "conversation_id", "sender_id", "sender_email", "body", "created_at"}}`
    - `{"type": "read_receipt", "conversation_id", "user_id", "read_at"}`
- **Notifications:** `ws://<host>/ws/notifications/`
  - Server -> Client: `{"id", "event_type", "title", "body", "payload", "is_read", "created_at"}`
