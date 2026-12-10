"""Checks that P01's queries still give the numbers quoted in the video."""
from decimal import Decimal
from run_sql import run_folder

import pathlib
R = run_folder(pathlib.Path(__file__).parent.parent / "prerequisites/P01-sql-foundations", show=False)


def rows(fragment):
    return next(r for q, r, e in R if fragment in q and e is None)


def test_null_trap_returns_nothing():
    assert rows("WHERE amount = NULL") == []


def test_count_star_vs_count_column():
    r = rows("COUNT(*)")[0]
    assert (r[0], r[1], r[2]) == (10, 9, Decimal("5850.00"))


def test_every_query_runs():
    assert [q for q, r, e in R if e is not None] == []


def test_alias_in_where_fails():
    import pytest
    from run_sql import spark
    with pytest.raises(Exception, match="UNRESOLVED_COLUMN"):
        spark.sql("SELECT order_id, amount * 0.10 AS bonus FROM sales_orders WHERE bonus > 50").collect()


def test_inner_join_drops_orphan_and_left_join_keeps_priya():
    assert len(rows("INNER JOIN")) == 9
    assert any(r.employee_name == "Priya" and r.order_id is None for r in rows("ORDER BY e.employee_name, o.order_id"))


def test_orphan_order_found():
    assert [r.order_id for r in rows("WHERE e.employee_id IS NULL")] == [1009]


def test_commission_report():
    rep = {r.employee_name: (r.orders, r.revenue, r.commission) for r in rows("AS commission")}
    assert rep["Mei"] == (3, Decimal("1950.00"), Decimal("25.50"))
    assert rep["Diego"][0] == 1 and rep["Priya"][1] == 0


def test_reconciliation_finds_missing_300():
    r = rows("source_total")[0]
    assert r.source_total - r.report_total == Decimal("300.00")
