"""These run on a real SQL Server. They are skipped when DB_HOST is not set, unless REQUIRE_DATABASE is."""
import os
from decimal import Decimal

import pandas as pd
import pytest
from sqlalchemy import text

import pipeline

pytestmark = pytest.mark.skipif(
    not os.environ.get("DB_HOST") and not os.environ.get("REQUIRE_DATABASE"), reason="DB_HOST is not set"
)
TABLES = ["fact_orders", "dim_date", "dim_product", "dim_location", "rejected_orders", "etl_runs", "stg_orders"]


@pytest.fixture(scope="module")
def engine():
    os.environ["DB_NAME"] = "retail_test"  # never the real database: these tests drop its tables
    return pipeline.connect()


@pytest.fixture
def empty(engine):
    with engine.begin() as conn:
        for table in TABLES:
            conn.execute(text(f"DROP TABLE IF EXISTS {table}"))
    return engine


def value(engine, sql):
    with engine.connect() as conn:
        return conn.execute(text(sql)).scalar()


def test_the_real_file_loads_once_and_the_reports_match_the_csv(empty):
    path = pipeline.ROOT / "data/orders.csv"
    first = pipeline.run(path, empty)
    second = pipeline.run(path, empty)
    assert first == {"rows_read": 9994, "inserted": 9487, "updated": 0, "unchanged": 0, "rejected": 507}
    assert second == {"rows_read": 9994, "inserted": 0, "updated": 0, "unchanged": 9487, "rejected": 507}
    assert value(empty, "SELECT COUNT(*) FROM rejected_orders") == 507
    assert value(empty, "SELECT COUNT(*) FROM etl_runs") == 2

    # Work the answers out again from the CSV, without using the pipeline's code
    raw = pd.read_csv(path, parse_dates=["Order Date"])
    raw["sales"] = raw["List Price"] * (100 - raw["Discount Percent"]) / 100
    assert float(value(empty, "SELECT SUM(sale_amount) FROM fact_orders")) == pytest.approx(raw["sales"].sum())

    reports = pipeline.reports(empty)
    assert len(reports) == 6
    assert not any(table.empty for table in reports.values())

    products = raw.groupby("Product Id")["sales"].sum().nlargest(10)
    assert list(reports["1_top_products"]["product_id"]) == list(products.index)

    regions = raw.groupby(["Region", "Product Id"])["sales"].sum()
    for region, table in reports["2_top_products_by_region"].groupby("region"):
        assert list(table["sales"].astype(float)) == pytest.approx(list(regions[region].nlargest(5)))

    monthly = raw.groupby(raw["Order Date"].dt.to_period("M"))["sales"].sum()
    growth = reports["3_monthly_growth"]
    assert len(growth) == 12
    assert list(growth["sales"].astype(float)) == pytest.approx(list(monthly["2023"]))
    assert list(growth["sales_year_before"].astype(float)) == pytest.approx(list(monthly["2022"]))

    peaks = raw.groupby(["Category", raw["Order Date"].dt.strftime("%Y-%m")])["sales"].sum()
    for row in reports["4_category_peak_month"].itertuples():
        assert str(row.peak_month)[:7] == peaks[row.category].idxmax()

    yearly = raw.pivot_table(index="Sub Category", columns=raw["Order Date"].dt.year, values="sales", aggfunc="sum")
    assert reports["5_sub_category_growth"]["sub_category"][0] == (yearly[2023] - yearly[2022]).idxmax()

    margin = reports["6_margin_by_sub_category"]
    assert float(margin["profit"].sum()) == pytest.approx((raw["sales"] - raw["cost price"]).sum())
    assert margin["orders_below_cost"].sum() == (raw["sales"] < raw["cost price"]).sum()


def test_a_later_file_corrects_and_adds_orders(empty, orders_csv):
    pipeline.run(orders_csv({}, {"id": "2", "price": "0"}, {"id": "3", "ship": "unknown"}, name="day1.csv"), empty)
    result = pipeline.run(
        orders_csv({"price": "300"}, {"id": "2"}, {"id": "3", "ship": "unknown"}, {"id": "4"}, name="day2.csv"), empty
    )
    assert result == {"rows_read": 4, "inserted": 2, "updated": 1, "unchanged": 1, "rejected": 0}
    assert value(empty, "SELECT list_price FROM fact_orders WHERE order_id = 1") == Decimal("300.00")
    assert value(empty, "SELECT COUNT(*) FROM rejected_orders") == 0  # order 2 was fixed


def test_two_cities_can_share_a_postal_code(empty, orders_csv):
    pipeline.run(orders_csv({}, {"id": "2", "city": "Weehawken"}), empty)
    assert value(empty, "SELECT COUNT(*) FROM dim_location") == 2
    assert value(empty, "SELECT COUNT(*) FROM fact_orders") == 2


def test_a_failed_load_changes_nothing(empty, orders_csv):
    pipeline.run(orders_csv({}), empty)
    path = orders_csv({"price": "999"}, {"id": "2", "price": "0"}, name="bad.csv")
    good, rejected = pipeline.split_bad_rows(pipeline.clean(pipeline.extract(path)))
    # The file name is too long for its column, so this fails after fact_orders has already been updated
    with pytest.raises(Exception, match="truncated"):
        pipeline.load(empty, good, rejected, "x" * 201)
    assert value(empty, "SELECT list_price FROM fact_orders") == Decimal("260.00")
    assert value(empty, "SELECT COUNT(*) FROM rejected_orders") == 0
    assert value(empty, "SELECT COUNT(*) FROM etl_runs") == 1
