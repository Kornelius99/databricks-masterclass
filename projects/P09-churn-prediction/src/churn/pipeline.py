"""Monthly run: features for the new snapshot, (re)train, score, monitor. `python -m churn.pipeline --as-of 2026-12-01`."""
from __future__ import annotations

from datetime import date

from churn import features, monitor, score, train
from churn.lake import Lake


def month_starts(first: date, last: date) -> list[date]:
    out, d = [], first
    while d <= last:
        out.append(d)
        d = date(d.year + d.month // 12, d.month % 12 + 1, 1)
    return out


def run(lake: Lake, landing: str, as_of: date, tracking_uri: str, history_months: int = 8) -> dict:
    """Train on the oldest labelled months, validate on the newest two, score `as_of`, and check drift."""
    known_until = date.fromordinal(as_of.toordinal() - 1)
    snaps = month_starts(date.fromordinal(as_of.toordinal() - 31 * history_months).replace(day=1), as_of)
    out = {"silver": features.build_silver(lake, landing), "snapshots": features.write_snapshots(lake, snaps, known_until)}
    labelled = [d for d in snaps if date.fromordinal(d.toordinal() + features.HORIZON_DAYS - 1) <= known_until]
    tr, va = labelled[:-2], labelled[-2:]
    model = f"{lake.catalog}.{train.MODEL_NAME}" if lake.catalog else train.MODEL_NAME   # UC models are 3-level names
    out["train"] = train.train(lake, tr, va, tracking_uri, model_name=model,
                               experiment=f"/Shared/churn/{lake.catalog}" if lake.catalog else "churn")
    out["score"] = score.score(lake, as_of, model_name=model)
    out["drift"] = monitor.feature_drift(lake, tr, as_of).head(5).to_dict("records")
    return out


def main(argv=None) -> None:
    import argparse
    from churn.lake import get_spark
    ap = argparse.ArgumentParser()
    ap.add_argument("--landing", default="landing")
    ap.add_argument("--root", default="lakehouse")
    ap.add_argument("--catalog")
    ap.add_argument("--as-of", default=str(date.today().replace(day=1)))
    ap.add_argument("--tracking-uri", default="sqlite:///mlflow.db")
    a = ap.parse_args(argv)
    lake = Lake(get_spark(), root=None if a.catalog else a.root, catalog=a.catalog)
    print(run(lake, a.landing, date.fromisoformat(a.as_of), a.tracking_uri))


if __name__ == "__main__":
    main()
