import duckdb, pytest
from pipeline import validate, run

ROW = {"order_id": "1", "order_date": "2026-12-01", "customer_id": " C001 ",
       "product_id": "P01", "quantity": "2", "unit_price": "49.0"}

def test_valid_row_is_cleaned():
    good, bad = validate([ROW])
    assert bad == [] and good[0]["customer_id"] == "C001" and good[0]["quantity"] == 2

@pytest.mark.parametrize("field, value", [("quantity", "-1"), ("customer_id", ""),
                                          ("order_date", "2026-13-01"), ("unit_price", "n/a")])
def test_bad_rows_go_to_quarantine(field, value):
    good, bad = validate([ROW | {field: value}])
    assert good == [] and bad[0]["_reason"] == field

def test_duplicate_order_ids_are_dropped():
    good, _ = validate([ROW, ROW | {"quantity": "5"}])
    assert len(good) == 1

def test_rerun_is_idempotent(tmp_path):
    cfg = {"landing": "landing", "db": str(tmp_path / "t.duckdb"), "max_bad_share": 0.10}
    run("2026-12-01", cfg); run("2026-12-01", cfg)
    n, d = duckdb.connect(cfg["db"]).execute("select count(*), count(distinct order_id) from orders").fetchone()
    assert n == d == 56
