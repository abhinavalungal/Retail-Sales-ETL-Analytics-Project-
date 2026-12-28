import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

HEADER = (
    "Order Id,Order Date,Ship Mode,Segment,Country,City,State,Postal Code,Region,"
    "Category,Sub Category,Product Id,cost price,List Price,Quantity,Discount Percent"
)
ORDER = {
    "id": "1", "date": "2023-03-01", "ship": "First Class", "city": "Hoboken", "state": "New Jersey",
    "postal": "7030", "product": "FUR-BO-1", "cost": "240", "price": "260", "quantity": "2", "discount": "2",
}


@pytest.fixture
def orders_csv(tmp_path):
    """Write a small orders file; each row names only what differs from a valid order."""

    def write(*rows, name="orders.csv"):
        lines = [
            "{id},{date},{ship},Consumer,United States,{city},{state},{postal},East,"
            "Furniture,Bookcases,{product},{cost},{price},{quantity},{discount}".format(**{**ORDER, **row})
            for row in rows
        ]
        path = tmp_path / name
        path.write_text("\n".join([HEADER, *lines]), encoding="utf-8")
        return path

    return write
