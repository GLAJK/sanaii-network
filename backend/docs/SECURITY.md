# Security & Sensitive Data Handling

## National-ID Protection

1. **Zero Raw Storage:** Raw 14-digit national ID numbers are never stored in PostgreSQL, never serialized in API responses, and never logged.
2. **Keyed Duplicate Digest:** `apps.common.storage.compute_id_hmac` computes `HMAC-SHA256(ID_HASH_SECRET, digits)` stored in `CraftsmanApplication.national_id_hmac` with a partial unique DB constraint (`uniq_active_national_id_hmac`) blocking concurrent duplicate active/approved submissions.
3. **Encrypted Private Storage:** Uploaded `id_image` files are encrypted in memory via Fernet (`cryptography.fernet.Fernet` using `ID_ENCRYPTION_KEY`) and written via `PrivateEncryptedStorage` outside `MEDIA_ROOT` (local `PRIVATE_STORAGE_ROOT` in dev, private S3 bucket with `AES256` SSE in prod).
4. **Strict Admin Access & Audit Trail:** Decrypted ID images are served only at `GET /api/v1/admin/applications/{id}/id-document` to `Main Admin` or the assigned trade's `Sub-Admin`, with `Cache-Control: no-store` and mandatory `AuditLog` recording.
5. **Retention Cleanup:** `id_image_expires_at` defaults to `ID_IMAGE_RETENTION_DAYS` (30 days). Run `python manage.py cleanup_expired_id_documents` via cron/scheduler to purge expired blobs.
6. **Log Scrubbing:** `apps.common.logging_filters.SensitiveDataFilter` redacts any 14-digit national IDs or `password`/`token`/`secret` key-value pairs from application logs.

## Platform Hardening Controls

- **JWT Security:** Short-lived access tokens (`15m`), rotating refresh tokens (`7d`) with blacklisting on refresh/logout, and `ActiveUserJWTAuthentication` rejecting suspended/inactive accounts immediately.
- **Mass Assignment & Trust Boundaries:** Read-only profile metrics (`is_verified`, `average_rating`, `review_count`, `completion_rate`) and user roles cannot be modified via profile or registration endpoints. Behavioral metadata for `/analyze-review` is always computed server-side.
- **Rate Limiting:** DRF throttling scopes (`anon`, `user`, `auth`, `verification`, `ai`).
- **Upload Validation:** Extension (`jpg`, `jpeg`, `png`, `webp`, `pdf`), max byte size (`5 MB` images / `8 MB` documents), MIME content-type check, Pillow `img.format` (`JPEG`/`PNG`/`WEBP`) + `Image.verify()`, PDF `%PDF-` header check, and path-traversal filename sanitization (`sanitize_upload_filename`) applied prior to serializer/model persistence.
- **CORS & Headers:** Restricted to configured `CORS_ALLOWED_ORIGINS`; production settings enforce `ID_ENCRYPTION_KEY` (valid Fernet key), `ID_HASH_SECRET`, strong `DJANGO_SECRET_KEY` (rejecting `dev-`/`change-me` placeholders), `X_FRAME_OPTIONS = "DENY"`, and `SECURE_CONTENT_TYPE_NOSNIFF = True`.
- **Network Isolation (Docker Compose):** PostgreSQL 16 and Redis 7 are bound strictly to the internal Docker network with no public host ports; `ai-service` is bound to `127.0.0.1:8000` for local diagnostics.
