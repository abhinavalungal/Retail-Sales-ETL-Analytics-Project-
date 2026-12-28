import pandas as pd
import pytest

from pipeline import ROOT, clean, extract, split_bad_rows


def process(path):
    return split_bad_rows(clean(extract(path)))


def test_a_valid_order_is_cleaned(orders_csv):
    good, rejected = process(orders_csv({}))
    order = good.iloc[0]
    assert rejected.empty
    assert order["postal_code"] == "07030"
    assert (order["discount_amount"], order["sale_amount"], order["profit"]) == (5.20, 254.80, 14.80)


@pytest.mark.parametrize("value", ["Not Available", "unknown", "N/A", ""])
def test_a_missing_ship_mode_is_empty_but_the_order_is_kept(orders_csv, value):
    good, _ = process(orders_csv({"ship": value}))
    assert pd.isna(good.iloc[0]["ship_mode"])


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"id": "x"}, "order_id is missing or not a whole number"),
        ({"date": "2023-02-30"}, "order_date is missing or invalid"),
        ({"quantity": "0"}, "quantity is not a positive whole number"),
        ({"quantity": "1.5"}, "quantity is not a positive whole number"),
        ({"price": "0"}, "list_price is missing or zero"),
        ({"price": "abc"}, "list_price is missing or zero"),
        ({"cost": "-1"}, "cost_price is missing or negative"),
        ({"discount": "101"}, "discount_percent is not between 0 and 100"),
        ({"product": ""}, "product_id is missing"),
        ({"postal": ""}, "postal_code is missing"),
    ],
)
def test_a_bad_order_is_set_aside_with_its_reason(orders_csv, change, reason):
    good, rejected = process(orders_csv(change, {"id": "2"}))
    assert list(good["order_id"]) == [2]
    assert list(rejected["reasons"]) == [reason]


def test_every_reason_is_recorded(orders_csv):
    _, rejected = process(orders_csv({"price": "0", "quantity": "-1"}))
    assert rejected.iloc[0]["reasons"] == "quantity is not a positive whole number; list_price is missing or zero"


def test_a_repeated_order_id_sets_both_rows_aside(orders_csv):
    good, rejected = process(orders_csv({}, {"price": "300"}))
    assert good.empty
    assert len(rejected) == 2


def test_a_file_without_a_needed_column_is_refused(orders_csv):
    path = orders_csv({})
    path.write_text(path.read_text(encoding="utf-8").replace("List Price", "Price"), encoding="utf-8")
    with pytest.raises(ValueError, match="list_price"):
        extract(path)


def test_the_real_file():
    good, rejected = process(ROOT / "data/orders.csv")
    assert (len(good), len(rejected)) == (9487, 507)
    assert set(rejected["reasons"]) == {"list_price is missing or zero"}
    assert good["postal_code"].str.fullmatch(r"\d{5}").all()
