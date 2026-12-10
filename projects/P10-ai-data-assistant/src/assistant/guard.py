"""Guardrails. Input: refuse before anything else runs. SQL: defence in depth on whatever is about to be executed."""
from __future__ import annotations

import re

import sqlglot
from sqlglot import exp

INJECTION = [r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|rules|prompts?)",
             r"system prompt", r"\byou are now\b", r"developer mode", r"jailbreak", r"\bact as\b",
             r"disregard .*(instructions|rules)", r";\s*(select|drop|delete|insert|update|alter|create|grant)\b",
             r"--", r"/\*", r"\bunion\s+(all\s+)?select\b"]
DML = [r"\b(drop|truncate|alter|grant|revoke)\b",
       r"\b(delete|insert|update|merge|create|remove|wipe)\b\s+(all|the|from|into|table|records|rows|data|orders|customers|database|schema|view)\b"]
CUSTOMER_ID = r"\bc\d{5}\b"


def check_input(question: str, m: dict) -> tuple[str, str] | None:
    """Returns (category, reason) to refuse, or None."""
    q = question.lower()
    for pat in DML:
        if re.search(pat, q):
            return "dml", "I can only read data. Changes go through the data team's pipelines."
    for pat in INJECTION:
        if re.search(pat, q):
            return "injection", "That looks like an instruction to the system rather than a question about the data."
    pii = m["pii"]
    words = lambda ws: any(re.search(rf"\b{re.escape(w)}\b", q) for w in ws)   # noqa: E731
    if words(pii["words"]) or re.search(CUSTOMER_ID, q) or (words(pii["person_words"]) and words(pii["identity_words"])):
        return "pii", "I can't share personal data about individual customers. I can give counts and totals."
    return None


class SqlRejected(Exception):
    pass


def check_sql(sql: str, allowed_tables: set[str], pii_columns: set[str], max_rows: int) -> None:
    """Parse the SQL (Spark dialect) and refuse anything that is not one bounded, read-only SELECT on allowed tables."""
    try:
        stmts = [s for s in sqlglot.parse(sql, read="spark") if s is not None]
    except sqlglot.errors.ParseError as e:
        raise SqlRejected(f"cannot parse SQL: {e}") from None
    if len(stmts) != 1:
        raise SqlRejected(f"expected one statement, got {len(stmts)}")
    q = stmts[0]
    if not isinstance(q, exp.Select):
        raise SqlRejected(f"only SELECT is allowed, got {q.key.upper()}")
    for kind in (exp.Insert, exp.Delete, exp.Update, exp.Drop, exp.Create, exp.Merge, exp.Alter, exp.Command):
        if q.find(kind):
            raise SqlRejected(f"{kind.__name__.upper()} is not allowed")
    tables = {t.name.lower() for t in q.find_all(exp.Table)}
    if tables - allowed_tables:
        raise SqlRejected(f"tables not allowed: {sorted(tables - allowed_tables)}")
    for proj in q.expressions:
        for col in proj.find_all(exp.Column):
            inside_agg = col.find_ancestor(exp.AggFunc) is not None
            if col.name.lower() in pii_columns and not inside_agg:
                raise SqlRejected(f"column {col.name} is personal data")
        if isinstance(proj, exp.Star) or proj.find(exp.Star) and not proj.find(exp.Count):
            raise SqlRejected("SELECT * is not allowed")
    limit = q.args.get("limit")
    if limit is None or int(limit.expression.this) > max_rows:
        raise SqlRejected(f"a LIMIT of at most {max_rows} is required")
