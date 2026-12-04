# Data

Seed data for the platform (trade categories and sub-categories, cities, sample craftsmen, jobs and reviews) and the scripts
that produce it. Testing uses synthetic and manually seeded data only; no personal data is scraped.

**Owner:** محمود عبدالرحمن محمد اسماعيل (Data)

The AI service generates its own synthetic training data (see [`../ai-service`](../ai-service)); align the category list
with `ai-service/sanaii_ai/config.py`.

## SQL Server scripts

| File | What | Order |
|---|---|---|
| [`Ssms_sani_source.sql`](Ssms_sani_source.sql) | T-SQL **schema** (schemas and tables) | run **first** in SSMS |
| [`SQL_Data_Row.sql`](SQL_Data_Row.sql) | **Seed rows**: Egyptian cities, trade categories, synthetic people | run **second**, on empty tables |

All names, phones, emails and national IDs are fake. The AI service references these files as `SQL_SCHEMA_FILE` and
`SQL_SEED_FILE` in [`ai-service/sanaii_ai/config.py`](../ai-service/sanaii_ai/config.py).
