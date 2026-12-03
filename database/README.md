# Database

PostgreSQL persistence for the RAG pipeline. This folder owns the
`financial_metrics` table: it creates the database/table, writes results
extracted by `ingestion/` and `rag/`, and reads the latest row per
company/year for the dashboard.

Unlike `ingestion/`, `vectorstore/`, `llm/` and `rag/`, this folder has **no
abstract interface** yet. It exposes plain module-level functions that callers
import directly.

## Directory layout

```
database/
├── __init__.py        # empty package marker
├── postgres_sql.py    # get_engine() / create_database()
├── create_tables.py   # create_tables() + __main__ bootstrap
├── metrics.py         # get_metrics() — read latest row per company/year
└── save_metrics.py    # save_metrics() — insert extracted KPIs
```

## Responsibilities

| File | Public API | Purpose |
| --- | --- | --- |
| `postgres_sql.py` | `get_engine(database=None)` | Build a SQLAlchemy engine from env vars |
| `postgres_sql.py` | `create_database()` | Create `POSTGRES_DATABASE` if it does not exist |
| `create_tables.py` | `create_tables()` | Create the `financial_metrics` table if missing |
| `metrics.py` | `get_metrics()` | Return the newest row per company/year |
| `save_metrics.py` | `save_metrics(company, year, metrics)` | Insert one extracted-metrics row |

## Schema

`create_tables.py` creates:

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `SERIAL PRIMARY KEY` | Surrogate key |
| `company` | `VARCHAR(100)` | Company name |
| `year` | `VARCHAR(10)` | Stored as text, even though callers pass an `int` |
| `revenue` | `TEXT` | KPI value as extracted |
| `net_income` | `TEXT` | KPI value as extracted |
| `operating_income` | `TEXT` | KPI value as extracted |
| `cash_flow` | `TEXT` | Cash flow from operating activities |
| `total_assets` | `TEXT` | KPI value as extracted |
| `total_liabilities` | `TEXT` | KPI value as extracted |
| `risk_factors` | `TEXT` | Newline-joined list of risks |
| `growth_drivers` | `TEXT` | Newline-joined list of drivers |
| `created_at` | `TIMESTAMP` | Defaults to `CURRENT_TIMESTAMP` |

KPI columns are `TEXT` because the extractor returns formatted strings (for
example `"$391,035"`); no numeric coercion happens here.

## Usage

Initialize the database and table (runs both bootstrap steps):

```powershell
.\.venv\python.exe -m database.create_tables
```

Programmatic use:

```python
from database.create_tables import create_tables
from database.metrics import get_metrics
from database.save_metrics import save_metrics

create_tables()

save_metrics(
    company="Apple",
    year=2024,
    metrics={
        "Revenue": "$391,035",
        "Net Income": "$93,736",
        "Operating Income": "$123,216",
        "Cash Flow from Operating Activities": "$118,254",
        "Total Assets": "$364,980",
        "Total Liabilities": "$308,030",
        "Top Risk Factors": ["..."],
        "Top Growth Drivers": ["..."],
    },
)

rows = get_metrics()
```

### `save_metrics` key handling

`save_metrics` accepts both the extraction model's capitalised keys
(`"Net Income"`) and snake_case keys (`"net_income"`). Each field falls back
from one to the other, and list values (`"Top Risk Factors"` /
`"Top Growth Drivers"`) are joined with newlines. `year` is cast to `str`
before insert.

### `get_metrics` query

Returns the most recent row per `(company, year)` by partitioning on
`company, year` and ordering by `created_at DESC`, then `ORDER BY company`.
The helper `rn` column used for the window is included in each returned dict;
`routes/dashboard.py` drops it when validating into its response model.

## Environment

`postgres_sql.py` calls `load_dotenv()` at import time and reads:

| Variable | Purpose |
| --- | --- |
| `POSTGRES_HOST` | Server host |
| `POSTGRES_PORT` | Server port |
| `POSTGRES_USER` | Username |
| `POSTGRES_PASSWORD` | Password (URL-encoded before use) |
| `POSTGRES_DATABASE` | Target database name |

The connection string forces `sslmode=require`:

```
postgresql+psycopg2://<user>:<password>@<host>:<port>/<database>?sslmode=require
```

`get_engine()` builds credentials with `urllib.parse.quote`, so passwords
containing `@`, `:`, `/` and similar characters work. `create_database()`
connects with raw `psycopg2` to the default `postgres` database and sets
`autocommit = True`, because `CREATE DATABASE` cannot run inside a
transaction.

## Consumers

| Caller | Uses |
| --- | --- |
| `ingestion/pdf_ingester.py` | `save_metrics` (lazy import, only when company + year parsed) |
| `rag/main.py` | `save_metrics` (lazy import, only with `--company` and `--year`) |
| `routes/dashboard.py` | `get_metrics` via the `load_metric_rows` dependency |

Both ingestion and RAG import `save_metrics` lazily, so a missing `database/`
package logs a warning instead of failing extraction.

## Dependencies

| Package | Used by |
| --- | --- |
| `sqlalchemy` | `create_engine`, `text` |
| `psycopg2-binary` | `create_database()` and the SQLAlchemy driver |
| `python-dotenv` | `load_dotenv()` |

See the repository `requirements.txt` for pins.

## Limitations / next steps

1. **No interface** — callers depend on module functions. A `MetricsRepository`
   protocol would let storage backends be swapped and make route testing
   override-based rather than import-based.
2. **No migrations** — `create_tables()` only creates the table; schema changes
   are not versioned (consider Alembic).
3. **Duplicates** — every `save_metrics` call inserts a new row; re-ingesting a
   document appends another row. `get_metrics` hides this by selecting the
   newest, but the table grows without bound.
4. **`CREATE DATABASE` interpolation** — `create_database()` interpolates the
   database name from env into the statement. It is trusted config, but a
   quoted identifier would be safer.
5. **No connection pooling config / retries** — `get_engine()` uses SQLAlchemy
   defaults with no pool tuning, timeouts or retry logic.
6. **Text KPIs** — values are stored as formatted strings; consumers must parse
   them before numeric aggregation.
