# `ai-service/data/`

Generated training data (`synthetic_*.csv`, git-ignored) is written here by `python -m sanaii_ai.train_all`.

## Database scripts (stored in the main [`data/`](../../data) folder)

| File | What | Order |
|---|---|---|
| [`Ssms_sani_source.sql`](../../data/Ssms_sani_source.sql) | SQL Server schema | run first |
| [`SQL_Data_Row.sql`](../../data/SQL_Data_Row.sql) | synthetic seed rows | run second |

In code: `from sanaii_ai.config import SQL_SCHEMA_FILE, SQL_SEED_FILE`.
