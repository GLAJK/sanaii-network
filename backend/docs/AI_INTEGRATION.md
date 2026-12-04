# AI Microservice Integration

The Django backend communicates with the existing Flask AI service over HTTP (`AI_SERVICE_URL`) using `apps/ai_integration/client.py` (`AIClient`).

## Endpoint Mapping

| Backend Feature | AI Endpoint | Timeout / Retry | Degradation Behavior |
|---|---|---|---|
| System health | `GET /health` | No retry | Reports `unavailable` if unreachable or `503` |
| Job classification | `POST /classify-job` | Retry up to `AI_SERVICE_MAX_RETRIES` | Falls back to manual category selection (`ai_status="manual_fallback"`) |
| Job matching | `POST /match` | Retry safe | Falls back to local DB distance + rating + verification ranking (`fallback_mode: true`) |
| Company team match | `POST /match-company` | Retry safe | Falls back to local verified-only DB ranking + shortfall (`fallback_mode: true`) |
| Price estimation | `POST /estimate-price` | Retry safe | Surfaces `503 ai_service_unavailable`; prices marked `informational_only: true` |
| Review analysis | `POST /analyze-review` | Retry safe | Holds review in `pending_moderation` (`ai_suggested_action="manual_fallback"`) |
| Review summary | `POST /summarize-reviews` | Retry safe | Falls back to DB average & count of published reviews (`fallback_mode: true`) |
| Profile assistant | `POST /profile-assistant` | Retry safe | Returns `503 ai_service_unavailable`; craftsman retains manual bio editing |
| ID verification | `POST /verify-id` | **No retry** (`commit=true` only after DB persist) | Persists application with `ai_recommendation="manual_review"` for human Sub-Admin review |

## Important Data Integrity Notes

- **Synthetic Training Data:** As documented in `ai-service/README.md`, all AI models are trained on synthetic data. Returned scores and price ranges are informational estimates and decision-support signals, never guaranteed real-world accuracy or automated approvals.
- **No Raw National-ID Echo:** Security fixes in `ai-service` ensure `/validate-national-id` and `/verify-id` strip `national_id`, `serial`, and `ocr.candidates`, and reject underage (<18) IDs. Django additionally validates age >= 18 locally and sanitizes AI payloads before saving.
- **Persistence Volume for Duplicate Registry:** In `docker-compose.yml`, `ai_registry_data` is mounted to `/app/registry/registry.json` (`SANAII_REGISTRY_PATH`) so the AI service's salted-hash duplicate registry persists across container restarts, backed by PostgreSQL's `uniq_active_national_id_hmac` constraint.
