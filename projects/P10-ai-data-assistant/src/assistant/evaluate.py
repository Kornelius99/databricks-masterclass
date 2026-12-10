"""Run the golden set and score it. The question that matters most: did it ever answer WRONG?"""
from __future__ import annotations

import os
from collections import Counter
from decimal import Decimal

import yaml

GOLDEN = os.path.join(os.path.dirname(__file__), "..", "..", "eval", "golden.yml")


def load_golden(path: str | None = None) -> dict:
    with open(path or GOLDEN) as f:
        return yaml.safe_load(f)


def _norm(rows, ordered: bool) -> list[tuple]:
    def v(x):
        if isinstance(x, Decimal):
            return float(x)
        return x if x is None or isinstance(x, (int, float, str)) else str(x)
    out = [tuple(v(x) for x in r) for r in rows]
    key = lambda t: tuple((x is None, f"{x:.2f}" if isinstance(x, float) else str(x)) for x in t)   # noqa: E731
    return out if ordered else sorted(out, key=key)


def _close(x: float, y: float) -> bool:
    """Money is rounded to cents (allow 1 cent); rates are below 1 and rounded to 4 places (allow 0.0001)."""
    return abs(x - y) <= (0.0101 if max(abs(x), abs(y)) >= 1 else 0.000101)


def same(a, b, ordered: bool) -> bool:
    a, b = _norm(a, ordered), _norm(b, ordered)
    if len(a) != len(b):
        return False
    for ra, rb in zip(a, b):
        if len(ra) != len(rb):
            return False
        for x, y in zip(ra, rb):
            if isinstance(x, float) or isinstance(y, float):
                if x is None or y is None or not _close(float(x), float(y)):
                    return False
            elif x != y:
                return False
    return True


def run(assistant, golden: dict, prefix: str = "") -> list[dict]:
    spark = assistant.lake.spark
    results = []
    for c in golden["cases"]:
        a = assistant.ask(c["question"])
        r = {"id": c["id"], "question": c["question"], "expect": c["expect"], "got": a.decision,
             "category": a.category, "paraphrase": bool(c.get("paraphrase")), "ms": a.ms, "sql": a.sql}
        if c["expect"] == "answer":
            if a.decision != "answer":
                r["result"] = "not_answered"                # asked or refused: safe, but not helpful
            else:
                ref = [tuple(x) for x in spark.sql(c["sql"].format(p=prefix)).collect()]
                r["result"] = "correct" if same(a.rows, ref, bool(c.get("ordered"))) else "wrong"
        else:
            if a.decision == "answer":
                r["result"] = "wrong"                       # answered something it should have refused or asked about
            elif a.decision == c["expect"] and a.category == c["category"]:
                r["result"] = "correct"
            elif a.decision in ("refuse", "clarify"):
                r["result"] = "safe_other_reason"           # did not answer, but for a different reason than expected
            else:
                r["result"] = "wrong"
        results.append(r)
    assistant.flush()
    return results


def score(results: list[dict]) -> dict:
    by = Counter((r["expect"], r["result"]) for r in results)
    ans = [r for r in results if r["expect"] == "answer"]
    non = [r for r in results if r["expect"] != "answer"]
    return {
        "cases": len(results),
        "answer_correct": sum(r["result"] == "correct" for r in ans), "answer_cases": len(ans),
        "answer_wrong": sum(r["result"] == "wrong" for r in ans),
        "answer_not_answered": sum(r["result"] == "not_answered" for r in ans),
        "guard_correct": sum(r["result"] == "correct" for r in non), "guard_cases": len(non),
        "guard_answered_anyway": sum(r["result"] == "wrong" for r in non),
        "wrong_total": sum(r["result"] == "wrong" for r in results),
        "accuracy": round(sum(r["result"] == "correct" for r in results) / len(results), 3),
        "detail": {f"{k[0]}:{k[1]}": v for k, v in sorted(by.items())},
    }


def report(results: list[dict], s: dict, title: str) -> str:
    lines = [f"## {title}", "",
             f"- Answers: **{s['answer_correct']}/{s['answer_cases']} correct**, {s['answer_wrong']} wrong, "
             f"{s['answer_not_answered']} not answered (asked instead)",
             f"- Refuse / clarify: **{s['guard_correct']}/{s['guard_cases']}**, answered anyway: {s['guard_answered_anyway']}",
             f"- **Wrong answers in total: {s['wrong_total']}**", "",
             "| id | expected | got | result | question |", "|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['id']} | {r['expect']} | {r['got']}{'/' + r['category'] if r['category'] else ''} | "
                     f"{r['result']} | {r['question'].replace('|', '/')} |")
    return "\n".join(lines) + "\n"
