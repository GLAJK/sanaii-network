# Sanai'i AI service - API contract (for the back-end team)

Base URL: `http://<host>:8000` · JSON in / JSON out (UTF-8) · Optional header `X-API-Key` if `SANAII_API_KEY` is set on the service.
Errors: `{"error": "..."}` with HTTP 400 (bad input), 401, 413 (file > 8 MB), 422 (cannot infer trade), 500, 503 (models missing).

**Trades**: `mechanics, electricity, plumbing, carpentry, blacksmith, painting, factory` with sub-categories listed in `sanaii_ai/config.py`.
**Cities** (`city` accepts these exact strings, or send `lat`/`lon`): القاهرة، الجيزة، 6 اكتوبر، الاسكندرية، المنصورة، طنطا، الزقازيق، اسيوط، اسوان.

---
## GET /health
`{"status":"ok","categories":[...],"cities":[...]}` (503 if models are not trained yet)

## POST /classify-job
```json
{"text": "السخان بيسرب مية في الحمام ضروري"}
```
```json
{"category":"plumbing","category_name_ar":"سباكة","subcategory":"heater","confidence":0.97,
 "needs_clarification":false,
 "alternatives":[{"subcategory":"heater","category":"plumbing","sub_name_ar":"سخانات","confidence":0.97}],
 "missing_details":[{"field":"location","question_ar":"انت في انهي مدينة / منطقة؟"}],
 "extracted":{"city":null,"urgency":2,"size_level":1},
 "follow_up_questions_ar":["انت في انهي مدينة / منطقة؟"]}
```
`category`/`subcategory` are `null` and `needs_clarification` is `true` when confidence < 0.40 - show `follow_up_questions_ar` to the customer.
`urgency`: 0 relaxed, 1 normal, 2 urgent. `size_level`: 0 small, 1 medium, 2 large.

## POST /match  (customer job -> craftsmen)
Send the candidates you already filtered (e.g. same trade, active); the service drops anyone farther than `max_distance_km` (default 60, send `null` to disable) and ranks the rest.
```json
{"job": {"category":"plumbing","subcategory":"heater","city":"القاهرة","urgency":2,"budget_level":1.0},
 "top_n": 5,
 "candidates": [{"craftsman_id":17,"category":"plumbing","subcategory":"heater","city":"القاهرة",
                 "lat":30.05,"lon":31.24,"rating":4.7,"n_reviews":42,"experience_years":8,"response_min":12,
                 "available_now":1,"price_level":0.9,"verified":1,"completion_rate":0.96}]}
```
`job` may carry `"text"` instead of `category` (the service classifies it). Missing candidate fields get safe defaults.
Response: `{"job":{...},"ranking":[{"rank":1,"craftsman_id":17,"score":2.31,"distance_km":2.4,"reasons_ar":["قريب منك","تقييم مرتفع"]}]}`

## POST /match-company  (company request -> verified craftsmen)
```json
{"request":{"category":"factory","subcategory":"welding","city":"القاهرة","workers_needed":4,"start_in_days":5,"min_experience":3},
 "candidates":[{"craftsman_id":3,"category":"factory","subcategory":"welding","city":"الجيزة","verified":1,
                "rating":4.5,"n_reviews":20,"experience_years":9,"next_available_days":2,"completion_rate":0.93,"factory_jobs":6}]}
```
Response: `{"ranking":[...],"team":[{"craftsman_id":3,"score":1.9}],"shortfall":3}` - `team` = top `workers_needed` of the right trade; `shortfall` > 0 means not enough verified craftsmen. Unverified candidates are ignored.

## POST /estimate-price
Either `{"text": "..."}` or `{"subcategory":"interior","city":"القاهرة","urgency":1,"size_level":2,"materials_included":0}`.
Response: `{"subcategory":"interior","currency":"EGP","low":8350,"median":11910,"high":16740,"note_ar":"..."}` (low/high = 10th/90th percentile).

## POST /analyze-review
```json
{"text":"...", "rating":5, "account_age_days":1, "reviews_last_24h":6, "minutes_since_job":4, "existing_reviews":["..."]}
```
Only `text` is required. Response: `{"label":"genuine|fake|abusive","probabilities":{...},"suggested_action":"publish|hold_for_moderator|hide_and_notify_moderator","reasons_ar":[...]}`.
The platform should only accept reviews tied to a completed job; this endpoint is a second line of defence. A human moderator decides on held reviews.

## POST /summarize-reviews
`{"reviews":[{"text":"...","rating":5}]}` -> `{"n_used":..,"n_excluded":..,"avg_rating":..,"aspects":{...},"summary_ar":"..."}` (fake/abusive reviews are excluded).

## POST /profile-assistant
`{"profile":{"name":"...","subcategory":"wiring","experience_years":10,"skills":[],"areas":[],"portfolio_photos":[],"certificates":[]},"use_llm":false}`
-> `{"headline_ar","bio_ar","suggested_skills_ar","completeness","tips_ar"}`. Only facts from the profile are written into the bio.

## POST /validate-national-id
`{"national_id":"29001010100135"}` -> `{"valid":true,"birth_date":"1990-01-01","age":36,"governorate":"القاهرة","gender":"male","errors":[]}`

## POST /verify-id  (Sub-Admin review support - never auto-approves)
`multipart/form-data` with fields: `form` (JSON string), `id_image` (file, optional), `application_id`, `commit` (`"true"` stores **salted hashes** of the ID, phone and name + birth date for duplicate detection; sending the same `application_id` again replaces its record, and an application is never flagged as a duplicate of itself).
```json
{"national_id":"29001010100135","full_name":"...","birth_date":"1990-01-01","gender":"male","governorate":"القاهرة",
 "phone":"01012345678","experience_years":8,"proof_docs_count":3,"id_name_on_card":"(optional)"}
```
Response: `parsed_id`, `ocr` (`ok`, `engine`, `confidence`), `consistency`, `duplicate`, `checks[]`, `trust` =
`{"trust_score":0-100,"recommendation":"recommend_approve|manual_review|recommend_reject_or_request_more_documents","positive_factors_ar":[],"risk_factors_ar":[],"guard_rails_applied":false}`.
The full national ID is never returned. **Back-end responsibilities**: encrypt stored ID images, restrict access (Admin/Sub-Admin of the trade only), delete images after the retention period.
