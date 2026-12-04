<div align="center">

# Sanai'i Network
### صنايعي — an AI-powered professional networking and job-matching web platform for skilled craftsmen

[![AI service CI](https://github.com/GLAJK/sanaii-network/actions/workflows/ai-service-ci.yml/badge.svg)](https://github.com/GLAJK/sanaii-network/actions/workflows/ai-service-ci.yml)

</div>

Skilled craftsmen in Egypt — mechanics, plumbers, blacksmiths, electricians, carpenters, painters and factory technicians —
mostly find customers by word of mouth, and customers have no reliable way to compare skills, prices and past work before
hiring. **Sanai'i Network** is a LinkedIn-style web platform where craftsmen build professional profiles with their skills and
photos of completed work, and customers and companies find, compare and hire the right craftsman in their area.

Graduation project · Higher Institute of Computer Science and Information Systems, Culture & Science City, 6th October · 2026/2027.

## Features

**Platform**
- Craftsman profiles and work portfolios · customer and company job posts with text and photos
- Search and filters by trade, location, rating and price, with a map of service areas
- Quotes, hiring requests and scheduling · real-time messaging and notifications
- Ratings and reviews tied to completed jobs · abuse reporting
- Trade categories and sub-categories · two-level administration (main Admin + a Sub-Admin per trade)
- Craftsman application workflow with national-ID verification and a "Verified" badge · verified company accounts
- Dashboards with platform statistics for the Admin and each Sub-Admin

**Smart features** (implemented in [`ai-service/`](ai-service))
1. Smart matching of craftsmen to jobs (trade, distance, rating, availability, response time)
2. Arabic / Egyptian-dialect job-description assistant (suggests the trade, sub-category and missing details)
3. Price-range estimation from similar completed jobs
4. Review analysis: fake / abusive detection and feedback summaries
5. Profile assistant for craftsmen
6. Application verification support: ID OCR, format and consistency checks, duplicate detection, trust score
7. Company-to-craftsman matching

**Scope:** a fully responsive web application (no mobile app). It is a connection and information tool: it does not process payments
and does not certify or guarantee the quality of any work. ID documents are used only for verification and stored encrypted with
restricted access; testing uses synthetic and manually seeded data, and no personal data is scraped.

## Architecture

```mermaid
flowchart LR
    U[Customers · Companies · Craftsmen<br/>Admin · Sub-Admins] --> FE[Front end<br/>React]
    FE --> BE[Back end<br/>REST API · WebSockets · RBAC]
    BE --> DB[(PostgreSQL)]
    BE -->|JSON over HTTP| AI[AI service<br/>Flask · scikit-learn · OCR]
```

## Repository structure

| Folder | What | Status |
|---|---|---|
| [`ai-service/`](ai-service) | AI models, REST API, evaluation, tests ([README](ai-service/README.md), [API contract](ai-service/docs/API.md)) | ✅ implemented |
| [`backend/`](backend) | REST API, database, auth, chat | 🚧 to do |
| [`frontend/`](frontend) | React web app | 🚧 to do |
| [`design/`](design) | Figma links, wireframes, design system | 🚧 to do |
| [`data/`](data) | Seed data and scripts (SQL Server schema + seed rows already here) | 🚧 in progress |
| [`docs/`](docs) | Thesis, diagrams, meeting notes | 🚧 to do |

`docker-compose.yml` runs the services together (`docker compose up --build`); add each service as it is built.

## Getting started

Each folder has its own README. To try the AI service right now:

```bash
git clone https://github.com/GLAJK/sanaii-network.git
cd sanaii-network/ai-service
pip install -r requirements.txt && python -m sanaii_ai.train_all && python demo.py
```

## Team

| Member | Role |
|---|---|
| محمود عبدالرحمن محمد اسماعيل | Data |
| زياد عبدالعليم مصطفى | Front end |
| خالد محمد السيد امين | Front end |
| محمد فرج الششتاوي شرف الدين | UI/UX |
| محمد محمد محمود حسن عالم حموده | AI |
| محمد بدوي احمد الرفاعي | Back end |
| مروان احمد حامد | Back end |

Supervisor: _to be added_

## Working together
- Branch per feature (`ai/…`, `backend/…`, `frontend/…`), open a pull request into `main`, and get one teammate to review.
- Commit messages: `feat(scope): …`, `fix(scope): …`, `docs: …`, `chore: …`.
- **Never commit** `.env` files, API keys, database dumps or real ID images (`.gitignore` already blocks `.env`).
- Each service documents its own setup; CI (`.github/workflows/ai-service-ci.yml`) runs on every push to `main` and every pull request; wait for a green check before merging. Dependabot opens weekly update PRs.

## License
See [LICENSE](LICENSE).
