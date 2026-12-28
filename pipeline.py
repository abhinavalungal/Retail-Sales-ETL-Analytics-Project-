"""Retail sales pipeline: clean an orders CSV, set bad rows aside, load a SQL Server star schema, print the reports.

Set DB_HOST and DB_PASSWORD (DB_USER and DB_NAME have defaults), then:  python pipeline.py [orders.csv]
"""
import logging
import os
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import URL, Date, Integer, Numeric, String, Unicode, create_engine, text

ROOT = Path(__file__).resolve().parent
log = logging.getLogger("retail")

MISSING = ["Not Available", "unknown", "N/A", ""]
NUMBERS = ["order_id", "quantity", "cost_price", "list_price", "discount_percent"]
REQUIRED = ["product_id", "category", "sub_category", "city", "state", "region", "postal_code", "segment"]
STAGING = {
    "order_id": Integer, "order_date": Date, "ship_mode": String(20), "segment": String(20),
    "city": Unicode(60), "state": Unicode(40), "postal_code": String(5), "region": String(10),
    "category": String(30), "sub_category": String(30), "product_id": String(20), "quantity": Integer,
    "list_price": Numeric(10, 2), "discount_amount": Numeric(10, 2), "sale_amount": Numeric(10, 2),
    "cost_price": Numeric(10, 2), "profit": Numeric(10, 2),
}


def extract(path):
    """Read every column as text, so nothing is guessed (or loses a leading zero) before it is checked."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=MISSING)
    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")
    absent = {*NUMBERS, *REQUIRED, "order_date", "ship_mode"} - set(df.columns)
    if absent:
        raise ValueError(f"{path} is missing columns: {', '.join(sorted(absent))}")
    return df


def clean(raw):
    """Set types, repair postal codes and derive the money columns. Unreadable values become empty."""
    df = raw.copy()
    for column in NUMBERS:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    df["order_date"] = pd.to_datetime(df["order_date"], format="%Y-%m-%d", errors="coerce")
    df["postal_code"] = df["postal_code"].str.zfill(5)  # the export dropped leading zeros: 7090 is 07090
    # list_price is the total for the order line, not one unit, so it is not multiplied by quantity
    df["discount_amount"] = (df["list_price"] * df["discount_percent"] / 100).round(2)
    df["sale_amount"] = (df["list_price"] - df["discount_amount"]).round(2)
    df["profit"] = (df["sale_amount"] - df["cost_price"]).round(2)
    return df


def split_bad_rows(df):
    """Return (good, rejected). A rejected row carries every reason it failed."""
    rules = {
        "order_id is missing or not a whole number": df["order_id"].isna() | (df["order_id"] % 1 != 0),
        "order_id is repeated in the file": df["order_id"].notna() & df["order_id"].duplicated(keep=False),
        "order_date is missing or invalid": df["order_date"].isna(),
        "quantity is not a positive whole number": ~((df["quantity"] > 0) & (df["quantity"] % 1 == 0)),
        "list_price is missing or zero": ~(df["list_price"] > 0),
        "cost_price is missing or negative": ~(df["cost_price"] >= 0),
        "discount_percent is not between 0 and 100": ~df["discount_percent"].between(0, 100),
        **{f"{column} is missing": df[column].isna() for column in REQUIRED},
    }
    reasons = pd.Series("", index=df.index)
    for reason, failed in rules.items():
        reasons = reasons.where(~failed, reasons + "; " + reason)
    bad = reasons != ""
    good = df[~bad].astype({"order_id": int, "quantity": int})
    return good, df[bad].assign(reasons=reasons[bad].str.removeprefix("; "))


def connect():
    """Connect to the target database, creating it on the first run."""
    server = URL.create(
        "mssql+pymssql", username=os.environ.get("DB_USER", "sa"), password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"], database="master",
    )
    name = os.environ.get("DB_NAME", "retail")
    master = create_engine(server, isolation_level="AUTOCOMMIT")
    with master.connect() as conn:
        conn.execute(
            text("DECLARE @sql nvarchar(300) = N'CREATE DATABASE ' + QUOTENAME(:name); IF DB_ID(:name) IS NULL EXEC(@sql)"),
            {"name": name},
        )
    master.dispose()
    return create_engine(server.set(database=name))


def load(engine, good, rejected, source):
    """Upsert one file in a single transaction: it loads completely or changes nothing."""
    with engine.begin() as conn:
        conn.exec_driver_sql((ROOT / "sql/schema.sql").read_text(encoding="utf-8"))
        good[list(STAGING)].to_sql("stg_orders", conn, index=False, if_exists="replace", dtype=STAGING)
        inserted, updated = conn.exec_driver_sql((ROOT / "sql/load.sql").read_text(encoding="utf-8")).one()
        conn.execute(text("DELETE FROM rejected_orders WHERE source_file = :source"), {"source": source})
        rejected[["order_id", "product_id", "reasons"]].assign(source_file=source).to_sql(
            "rejected_orders", conn, index=False, if_exists="append"
        )
        result = {
            "rows_read": len(good) + len(rejected), "inserted": inserted, "updated": updated,
            "unchanged": len(good) - inserted - updated, "rejected": len(rejected),
        }
        conn.execute(
            text("""INSERT INTO etl_runs (source_file, rows_read, inserted, updated, unchanged, rejected)
                    VALUES (:source, :rows_read, :inserted, :updated, :unchanged, :rejected)"""),
            {"source": source, **result},
        )
    return result


def run(path, engine):
    good, rejected = split_bad_rows(clean(extract(path)))
    result = load(engine, good, rejected, Path(path).name)
    log.info("%s: %s", Path(path).name, result)
    return result


def reports(engine):
    """Run every report in sql/reports and return {name: table}."""
    with engine.connect() as conn:
        return {
            file.stem: pd.read_sql(text(file.read_text(encoding="utf-8")), conn)
            for file in sorted((ROOT / "sql/reports").glob("*.sql"))
        }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    database = connect()
    run(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data/orders.csv", database)
    for name, table in reports(database).items():
        print(f"\n== {name} ==\n{table.to_string(index=False)}")
