# Retail Sales Pipeline

### Tested Python and SQL Server Pipeline for Retail Orders

[![CI](https://github.com/abhinavalungal/Retail-Sales-ETL-Analytics-Project-/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/abhinavalungal/Retail-Sales-ETL-Analytics-Project-/actions/workflows/ci.yml)

**From a raw orders file to sales answers that can be trusted.** The pipeline cleans a CSV of retail orders, sets bad rows aside with the reason, loads the rest into a SQL Server star schema and answers six business questions in T-SQL. Every push runs the whole thing against a real SQL Server.

*A personal project on a public practice dataset: 9,994 US orders from 2022 and 2023.*

## Results

- **9,994 orders read:** 9,487 loaded and 507 set aside with the reason.
- **Safe to run twice:** loading the same file again adds and changes nothing.
- **23 automated tests**, 4 of them on a real SQL Server. [See a passing run](https://github.com/abhinavalungal/Retail-Sales-ETL-Analytics-Project-/actions/runs/52333364221).

## The problem

The file looks clean, but it isn't:

| What is wrong | Rows | What the pipeline does |
|---|--:|---|
| Price and cost are both 0 | 507 | Sets the order aside. It would count as an order that earned nothing |
| Postal code lost its leading zero (`7090` for `07090`) | 449 | Repairs it to five digits |
| Ship mode is `Not Available`, `unknown` or `N/A` | 6 | Stores it as missing and keeps the order |
| One postal code covers two cities | 1 code | Identifies a location by postal code and city together |

Loading has its own risks: running the same file twice can double the sales, and a load that stops halfway leaves figures nobody can explain.

## Tech stack

| Area | Tools | Used for |
|---|---|---|
| **Language** | ![Python](https://img.shields.io/badge/Python-1f6feb?style=flat-square&logo=python&logoColor=white) ![T-SQL](https://img.shields.io/badge/T--SQL-1f6feb?style=flat-square) | Cleaning and checks in Python, loading and reports in SQL |
| **Processing** | ![pandas](https://img.shields.io/badge/pandas-0f766e?style=flat-square&logo=pandas&logoColor=white) ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-0f766e?style=flat-square) | Reading the file and talking to the database |
| **Storage** | ![SQL Server](https://img.shields.io/badge/SQL_Server_2022-0f766e?style=flat-square) | Star schema, rejected orders and run log |
| **Quality** | ![Docker](https://img.shields.io/badge/Docker-475569?style=flat-square&logo=docker&logoColor=white) ![pytest](https://img.shields.io/badge/pytest-475569?style=flat-square&logo=pytest&logoColor=white) ![Ruff](https://img.shields.io/badge/Ruff-475569?style=flat-square&logo=ruff&logoColor=white) ![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-475569?style=flat-square&logo=githubactions&logoColor=white) | 23 tests, 4 of them on a real SQL Server, run on every push |

## How it works

```mermaid
flowchart TB
    A["orders.csv"] --> B["Read as text, then set types"]
    B --> C{"Checks"}
    C -->|fail| Q["rejected_orders, with every reason"]
    C -->|pass| S["Staging table"]
    S -->|MERGE| F["Star schema"]
    F --> K{"Amounts match staging?"}
    K -->|no| U["Undo the whole load"]
    K -->|yes| R["Six reports"]
```

| Job | How it is handled |
|---|---|
| **Same file loaded twice** | Nothing changes. The second run reports 0 inserted, 0 updated |
| **Corrected order** | A later file updates it. Only rows that really differ are touched |
| **Order fixed after being rejected** | It loads, and leaves the rejected list |
| **Load fails partway** | One transaction covers the load, so nothing is kept |
| **Unexpected file layout** | The file is refused, and the missing columns are named |
| **Knowing what happened** | Each run records rows read, inserted, updated, unchanged and rejected |

### The star schema

```mermaid
erDiagram
    dim_date ||--o{ fact_orders : "order_date"
    dim_product ||--o{ fact_orders : "product_id"
    dim_location ||--o{ fact_orders : "location_key"
    fact_orders {
        int order_id PK
        date order_date FK
        varchar product_id FK
        int location_key FK
        varchar segment
        varchar ship_mode
        int quantity
        decimal sale_amount
        decimal profit
    }
    dim_product {
        varchar product_id PK
        varchar category
        varchar sub_category
    }
    dim_location {
        int location_key PK
        varchar postal_code
        nvarchar city
        nvarchar state
        varchar region
    }
    dim_date {
        date order_date PK
        smallint year
        tinyint month
        date month_start
    }
```

## What the data says

| Question | Answer |
|---|---|
| Did sales grow? | 1.10M in 2022 to 1.12M in 2023, up 2.3% |
| Best and worst month against the year before? | February up 42.2%, June down 26.8% |
| Which sub-category grew most? | Machines, up 35K. Appliances fell most, down 26K |
| When did each category peak? | Furniture: Oct 2022. Office Supplies: Feb 2023. Technology: Oct 2023 |
| Which product sells most? | `TEC-CO-10004722`, a copier, at 59.5K. It ranks first in three of the four regions |
| Where is margin thinnest? | Fasteners at 1.7% and Labels at 5.4%. Copiers do best at 10.0% |

```mermaid
xychart-beta
    title "Monthly sales in thousands: 2022 (bars) and 2023 (line)"
    x-axis [Jan, Feb, Mar, Apr, May, Jun, Jul, Aug, Sep, Oct, Nov, Dec]
    y-axis "Sales (thousands)" 0 --> 140
    bar [94.7, 90.1, 80.1, 95.5, 79.4, 94.2, 78.7, 104.8, 79.1, 118.9, 84.2, 95.9]
    line [88.6, 128.1, 82.5, 111.6, 86.4, 69.0, 90.6, 87.7, 76.7, 121.1, 75.4, 102.6]
```

**Read the margins with care.** Every price and cost in this file is a multiple of 10, so they look rounded. That matters little for a copier and a lot for a box of labels. It probably explains the 0 prices too, and many of the 3,997 orders that appear to sell below cost.

`List Price` is the total for the order line, not the price of one unit: for the same product it rises with quantity. Sales are therefore not multiplied by quantity.

## Run it yourself

Needs Docker. Choose a password with at least 8 characters, mixed case and a digit. `docker-compose.yml` accepts Microsoft's licence for SQL Server Developer edition, which is free but not for production.

```bash
export MSSQL_SA_PASSWORD='your password'      # PowerShell: $env:MSSQL_SA_PASSWORD = 'your password'

docker compose run --rm --build pipeline      # load data/orders.csv and print the six reports
docker compose run --rm -e REQUIRE_DATABASE=1 pipeline python -m pytest -p no:cacheprovider
docker compose down -v                        # stop, and delete the database
```

To use a SQL Server you already have, run `pip install -r requirements.txt`, set `DB_HOST`, `DB_USER`, `DB_PASSWORD` and `DB_NAME`, then run `python pipeline.py path/to/orders.csv`.

## What is in the repository

| Path | What it holds |
|---|---|
| `pipeline.py` | Read, clean, check, load, report |
| `sql/schema.sql`, `sql/load.sql` | The tables, and the upsert that fills them |
| `sql/reports/` | One query per business question |
| `tests/` | Cleaning rules, repeat loads, corrections and failed loads. Report results are worked out again from the CSV and compared |
| `notebooks/Retail.ipynb` | The first exploration this project grew from |

**Known limits.** The orders carry no "last changed" date, so when two files disagree the one loaded last wins. An order that loaded once and is later sent with bad values keeps its last good version.
