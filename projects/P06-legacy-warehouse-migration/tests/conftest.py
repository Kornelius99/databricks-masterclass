import os, sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from migration.lake import Lake, get_spark                    # noqa: E402
from migration.legacy import apply_day2_changes, build_legacy  # noqa: E402
from migration import migrate, recon                          # noqa: E402


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """Full load -> recon -> legacy keeps changing -> incremental -> recon -> rerun."""
    base = tmp_path_factory.mktemp("migration")
    db = str(base / "legacy.db")
    url = f"jdbc:sqlite:{db}"
    build_legacy(db)
    lake = Lake(get_spark("migration-tests"), root=str(base / "lakehouse"))
    full = migrate.run(lake, url)
    recon_full = recon.reconcile_all(lake, url)
    changes = apply_day2_changes(db)
    inc = migrate.run(lake, url)
    recon_inc = recon.reconcile_all(lake, url)
    again = migrate.run(lake, url)
    return {"lake": lake, "url": url, "db": db, "full": full, "inc": inc, "again": again, "changes": changes,
            "recon": [recon_full, recon_inc]}
