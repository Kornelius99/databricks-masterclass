import pytest
from shopflow.clean import parse_amount, dedupe_latest


@pytest.mark.parametrize("raw, expected", [
    ("120.50",    120.5),
    ("1,234.50",  1234.5),
    (" £45 ",     45.0),
    ("abc",       None),
    ("",          None),
    (None,        None),
    ("1.234,50",  None),     # European format: ambiguous, must NOT be guessed
])
def test_parse_amount(raw, expected):
    assert parse_amount(raw) == expected


def test_dedupe_keeps_latest(orders):
    result = {r["order_id"]: r["amount"] for r in dedupe_latest(orders, "order_id", "loaded_at")}
    assert result == {"O1": 125.0, "O2": 80.0}
