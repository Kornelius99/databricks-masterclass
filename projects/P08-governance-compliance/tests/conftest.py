import os, sys
from datetime import datetime, timedelta

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from governance import access, pipeline, policy     # noqa: E402
from governance.generate import generate            # noqa: E402
from governance.lake import Lake, get_spark         # noqa: E402

POLICY = os.path.join(os.path.dirname(__file__), "..", "policy", "policy.yml")


def _history(lake):
    """30 days of past access log (normal behaviour), written directly: re-running thousands of reads would be slow."""
    rows = []
    day0 = datetime(2026, 11, 1)
    for d in range(30):
        day = day0 + timedelta(days=d)
        for h in (9, 11, 15):
            rows.append((day.replace(hour=h), "sara@insure.example", "claims_adjusters", "silver_claims", "claim handling",
                         "allowed", 40, "national_id,notes", "", True))
        for h in (10, 14):
            rows.append((day.replace(hour=h), "omar@insure.example", "analysts", "silver_claims", "monthly report",
                         "allowed", 3000, "amount", "notes", False))
            rows.append((day.replace(hour=h, minute=30), "li@insure.example", "claims_adjusters", "silver_customers",
                         "claim handling", "allowed", 90, "national_id", "", True))
        if d == 27:                     # 28 Nov, 02:00-02:40: the analyst exports customers 40 times at night
            for m in range(40):
                rows.append((day.replace(hour=2, minute=m), "omar@insure.example", "analysts", "silver_customers",
                             "export", "allowed", 400, "full_name,email", "national_id", False))
    rows.append((datetime(2026, 9, 1, 10), "audit@firm.example", "external_auditors", "gold_claims_monthly", "annual audit",
                 "allowed", 1400, "", "", False))
    df = lake.spark.createDataFrame(rows, "event_time timestamp, user_name string, groups string, table_name string, "
                                          "purpose string, decision string, rows_returned long, columns_masked string, "
                                          "columns_hidden string, row_filter_applied boolean")
    lake.write(df, "audit_access_log", mode="append")


class _BusinessHoursReader(access.SecureReader):
    """Reads in tests happen at a fixed weekday 11:00, so the off-hours anomaly rule never depends on when the suite runs."""
    def read(self, user, table, purpose="unspecified", at=None):
        return super().read(user, table, purpose, at or datetime(2026, 12, 10, 11, 0))


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    base = tmp_path_factory.mktemp("gov")
    truth = generate(str(base / "landing"))
    lake = Lake(get_spark("governance-tests"), root=str(base / "lakehouse"))
    pipeline.run(lake, str(base / "landing"))
    p = policy.load(POLICY)
    _history(lake)
    return {"lake": lake, "p": p, "truth": truth, "reader": _BusinessHoursReader(lake, p)}
