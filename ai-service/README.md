<div align="center">

# AI Service

**The AI engine of [Sanai'i Network](../README.md): Arabic job understanding, matching, pricing, review analysis and ID verification support**

![Python](https://img.shields.io/badge/python-3.12-blue)
![scikit-learn](https://img.shields.io/badge/scikit--learn-ML-orange)
![Flask](https://img.shields.io/badge/API-Flask-lightgrey)
![Tests](https://img.shields.io/badge/tests-19%20passing-brightgreen)
[![CI](https://github.com/GLAJK/sanaii-network/actions/workflows/ai-service-ci.yml/badge.svg)](https://github.com/GLAJK/sanaii-network/actions/workflows/ai-service-ci.yml)

</div>

Sanai'i Network connects mechanics, plumbers, electricians, carpenters, blacksmiths, painters and factory technicians with
customers and companies. This folder is the **AI service** behind it: seven models/assistants, synthetic data generators, a
REST API for the web back-end, and a reproducible evaluation pipeline.

> ⚠️ **All data in this repo is synthetic.** Reported scores show the pipeline works and beats simple baselines on simulated
> data; they are **not** real-world accuracy. See [Limitations](#limitations).

## Architecture

```mermaid
flowchart LR
    FE[React front end] --> BE[Back end<br/>Node / Django + PostgreSQL]
    BE -->|JSON over HTTP| API[AI service · Flask]
    API --> A[Job assistant<br/>classify · missing details]
    API --> B[Smart matching<br/>customers · companies]
    API --> C[Price range]
    API --> D[Review analysis<br/>fake / abusive · summaries]
    API --> E[ID verification support<br/>OCR · validation · trust score]
    API --> F[Profile assistant]
```

## Modules

| # | Module | Method | Baseline |
|---|---|---|---|
| 1 | **Job-description assistant** (Arabic / Egyptian dialect) | TF-IDF + keyword-lexicon features → Logistic Regression; asks follow-up questions when unsure or details are missing | keyword rules |
| 2 | **Smart matching** (customer job → craftsmen) | Gradient-boosted ranker: distance, Bayesian-adjusted rating, response time, availability, price fit, urgency; Arabic reason codes | hand-weighted formula |
| 3 | **ID verification support** | OCR → 14-digit ID → validation (century, real date, governorate, age) → consistency with form → salted-hash duplicate check → explainable trust score | – |
| 4 | **Price range** | median + P10/P90 gradient-boosting models on log price | per-sub-category median |
| 5 | **Review analysis** | text + behaviour metadata → genuine / fake / abusive; aspect-based summary | rule baseline |
| 6 | **Profile assistant** | templates (only facts the craftsman supplied) + optional LLM polish; completeness score | – |
| 7 | **Company matching** | same engine with company features; returns a `team` and `shortfall`; verified craftsmen only | hand-weighted formula |

**Human in the loop:** ID verification is *decision support only*. The Sub-Admin makes every approval decision, and hard red flags
(invalid ID, duplicate, data contradicting the card) cap the trust score regardless of the model. The full national ID is never
returned by the API, and the duplicate registry stores only salted hashes (ID, phone, name + birth date), never plaintext personal data.

## Quick start

```bash
git clone https://github.com/GLAJK/sanaii-network.git
cd sanaii-network/ai-service
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env                 # Windows: copy .env.example .env   (then edit the values)

python -m sanaii_ai.train_all        # ≈2 min: generate synthetic data, train, evaluate -> models/ and reports/
python -m unittest discover -s tests # 19 tests
python demo.py                       # end-to-end demo, no server needed
python -m sanaii_ai.api              # REST API on http://localhost:8000
```
`make train | test | demo | run` are shortcuts for the same commands (Linux/macOS; on Windows just use the Python commands).

**OCR needs the Tesseract program** (not just the Python package). Without it everything else still works: the OCR benchmark and the
one OCR test are skipped, and `/verify-id` returns `ocr.error = "ocr_engine_unavailable"` while still validating the typed ID.
Install it for full functionality:
- Fedora: `sudo dnf install tesseract` · Debian/Ubuntu: `sudo apt install tesseract-ocr` · Arch: `sudo pacman -S tesseract`
- Windows: install it from the [UB Mannheim builds](https://github.com/UB-Mannheim/tesseract/wiki) and set `TESSERACT_CMD` in `.env`
  to the full path of `tesseract.exe`.

Check with `tesseract --version`. In a hurry, `python -m sanaii_ai.train_all --fast` skips the OCR benchmark.
Use a virtual environment (`python -m venv .venv`) rather than installing into your user site-packages.

**Docker** (Linux-based image; uses `.env`)
```bash
make docker-build && make docker-run
# or: docker build -t sanaii-ai-service . && docker run --rm -p 8000:8000 --env-file .env sanaii-ai-service
```
Production on Linux: `gunicorn -w 2 -b 0.0.0.0:8000 "sanaii_ai.api:create_app()"` (gunicorn does not run on Windows; use Docker there).

### Try the API
```bash
curl -s localhost:8000/classify-job -H 'Content-Type: application/json' \
     -d '{"text":"السخان بيسرب مية في الحمام ضروري"}'

curl -s localhost:8000/estimate-price -H 'Content-Type: application/json' \
     -d '{"text":"عايز ادهن 4 اوض في القاهرة"}'
```
Full contract for the back-end team: **[docs/API.md](docs/API.md)**.

### Database scripts (`../data/`)
The SQL Server scripts live in the repo-level [`data/`](../data) folder: run
[`data/Ssms_sani_source.sql`](../data/Ssms_sani_source.sql) (schema) first, then
[`data/SQL_Data_Row.sql`](../data/SQL_Data_Row.sql) (synthetic seed rows) in SSMS. The AI service points to them as
`SQL_SCHEMA_FILE` and `SQL_SEED_FILE` in `sanaii_ai/config.py`, and are linked from [`ai-service/data/README.md`](data/README.md). (They are outside `ai-service/`, so they are not copied into the Docker image.)

### Configuration (`ai-service/.env`)
| Variable | Purpose |
|---|---|
| `SANAII_API_KEY` | if set, every request except `/health` must send `X-API-Key` |
| `SANAII_ID_SALT` | secret salt for hashing national IDs (**required in production**; a warning is raised if missing) |
| `SANAII_REGISTRY_PATH` | location of the duplicate registry (hashes only; safe with several workers; the directory must be writable, which `docker-compose` handles with a volume) |
| `SANAII_ENV` | set to `production` on the server: the service refuses to start with a missing or default `SANAII_API_KEY` / `SANAII_ID_SALT` |
| `TESSERACT_CMD` | full path to `tesseract.exe` (Windows only, when not on PATH) |
| `ANTHROPIC_API_KEY`, `SANAII_LLM_MODEL` | optional LLM polishing for profile bios |

`ai-service/.env` is loaded automatically at start-up; real environment variables take precedence. Never commit `.env`.

## Results

Generated by `python -m sanaii_ai.train_all` — full tables in [`reports/results.md`](reports/results.md).

| Module | Result | Baseline |
|---|---|---|
| Job classifier (phrasings **never seen** in training) | 88.6% sub-category · 97.7% category | 80.7% · 91.3% |
| Job matching | NDCG@5 0.957 · Hit@1 0.87 | 0.851 · 0.64 |
| Company matching | NDCG@5 0.951 · Hit@1 0.90 | 0.871 · 0.71 |
| Price estimation | MAPE 14.9% (80% interval covers 76.5%) | 43.1% |
| Review analysis | accuracy 94.6% · macro-F1 0.93 | 74.1% · 0.65 |
| Trust score | AUC 0.92 | – |
| OCR (synthetic cards) | 40/40 exact, ≈1.3 s/image on CPU | – |

<p align="center">
  <img src="reports/cm_job_classifier.png" width="48%" alt="Job classifier confusion matrix">
  <img src="reports/cm_review_analysis.png" width="30%" alt="Review analysis confusion matrix"><br>
  <img src="reports/importance_job_matching.png" width="46%" alt="Matching feature importance">
  <img src="reports/price_pred_vs_actual.png" width="32%" alt="Price predicted vs actual">
</p>

## Repository layout

```
ai-service/
  sanaii_ai/                       the Python package
    config.py                      trade taxonomy (7 categories / 19 sub-categories), cities, governorate codes, .env loader
    text_utils.py                  Arabic normalisation
    data_jobs.py, data_matching.py, data_ids.py     synthetic data generators
    job_classifier.py  [1]         matching.py  [2][7]      id_verify.py  [3]
    price.py  [4]                  reviews.py  [5]          profile_assistant.py  [6]   llm.py (optional polish)
    api.py                         Flask REST service       train_all.py   train + evaluate everything
  tests/                           19 unit + API tests
  docs/API.md                      API contract for the back-end team
  reports/                         metrics + figures (committed)
  data/, models/                   regenerated by train_all (git-ignored)
  demo.py  Makefile  Dockerfile  requirements.txt  .env.example
```

## Replacing synthetic data with real data
Each generator produces the same columns a real table would have: `data_jobs.generate_jobs` (text, category, subcategory),
`data_matching.generate_job_ranking` (pair features + graded `relevance`), `price.generate_price_data` (completed jobs + price),
`reviews.generate_reviews` (text, rating, metadata, label), `id_verify.generate_trust_data` (checks → approved).
Swap in a DataFrame with the same columns and re-run `python -m sanaii_ai.train_all`.

## Limitations
1. **Synthetic data only.** Ranking and trust labels come from hidden simulated rules; real labels would be outcomes (quote accepted,
   job completed, reviewer decision).
2. The random-split job-classifier score (~99.7%) mostly reflects repeated template phrasings — quote the *unseen-phrasing* numbers.
3. **OCR was tested only on synthetic Latin-digit cards.** Real Egyptian cards use Arabic-Indic digits, glare and perspective.
   Install `easyocr` (used automatically if present) and validate on mock cards first.
4. The last (14th) digit of the Egyptian national ID is **not validated** — its algorithm is not publicly documented.
5. The keyword lexicon was written with all training phrasings in view, so baseline/hybrid classifier numbers are slightly optimistic.
6. The optional LLM path and the EasyOCR path, and the Dockerfile, have not been exercised in the build environment.
7. EGP price levels are illustrative, not market research.

---
Part of **[Sanai'i Network](../README.md)** — team, project overview and license are in the repository root.
