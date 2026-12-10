"""Load the data, run the golden set with both metric definitions, write the eval report.
   python -m assistant.pipeline --landing landing --root lakehouse --report docs/eval_report.md [--planner claude]"""
from __future__ import annotations

from assistant import evaluate, generate, semantic
from assistant.assistant import Assistant
from assistant.compiler import RAW_COLUMN_METRICS
from assistant.lake import Lake
from assistant.planner import ClaudePlanner, RulePlanner

TABLES = ("fact_order_lines", "dim_product", "dim_store", "dim_customer")


def run(lake: Lake, landing: str | None, planner: str = "rules") -> dict:
    if landing:
        generate.load(lake, landing)
    if not lake.catalog:
        for t in TABLES:
            lake.read(t).createOrReplaceTempView(t)
    prefix = f"{lake.catalog}." if lake.catalog else ""
    m = semantic.load()
    values = semantic.dimension_values(lake.spark, m, lambda t: prefix + t)
    g = evaluate.load_golden()
    P = ClaudePlanner if planner == "claude" else RulePlanner
    out = {}
    for label, kw in (("semantic layer", {}), ("raw-column definitions (same parser)", {"metric_sql": RAW_COLUMN_METRICS})):
        res = evaluate.run(Assistant(lake, m, values, P(m, values, g["today"]), **kw), g, prefix)
        out[label] = (res, evaluate.score(res))
    return out


def main(argv=None) -> None:
    import argparse
    from assistant.lake import get_spark
    ap = argparse.ArgumentParser()
    ap.add_argument("--landing")
    ap.add_argument("--root", default="lakehouse")
    ap.add_argument("--catalog")
    ap.add_argument("--planner", choices=["rules", "claude"], default="rules")
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    lake = Lake(get_spark(), root=None if a.catalog else a.root, catalog=a.catalog)
    out = run(lake, a.landing, a.planner)
    text = f"# Golden-set evaluation ({a.planner} planner)\n\n" + "\n".join(evaluate.report(r, s, k) for k, (r, s) in out.items())
    if a.report:
        with open(a.report, "w") as f:
            f.write(text)
    print(text)
    if out["semantic layer"][1]["wrong_total"] > 0:
        raise SystemExit("the assistant gave wrong answers on the golden set")


if __name__ == "__main__":
    main()
