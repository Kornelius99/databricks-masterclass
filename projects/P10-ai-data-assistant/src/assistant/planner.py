"""Planners turn a question into a Plan. Two interchangeable ones:

RulePlanner   - deterministic, offline, uses the semantic model's synonyms. Cheap, predictable, brittle with paraphrases.
ClaudePlanner - Claude with structured output constrained to the same Plan schema. Handles paraphrases.

Both outputs go through plan.check(); neither can produce SQL."""
from __future__ import annotations

import calendar
import json
import re
from datetime import date

from assistant.plan import Plan

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m} | \
         {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}
GROUP_BEFORE = r"(?:by|per|each|every|which|across|top(?: \d+)?|best[- ]selling|most)\s+(?:the\s+)?"


def _add_months(d: date, n: int) -> date:
    y, mo = divmod(d.month - 1 + n, 12)
    return date(d.year + y, mo + 1, 1)


def parse_time(q: str, today: date) -> tuple[str | None, str | None, str]:
    """Returns (start inclusive, end exclusive, label). Complete periods only, except 'this year/month' (to date)."""
    this_month = today.replace(day=1)
    tomorrow = date.fromordinal(today.toordinal() + 1)
    if m := re.search(r"\bq([1-4])\s*(20\d\d)\b", q):
        s = date(int(m[2]), 3 * int(m[1]) - 2, 1)
        return str(s), str(_add_months(s, 3)), f"Q{m[1]} {m[2]}"
    if m := re.search(r"\b(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?\s+(20\d\d)\b", q):
        s = date(int(m[2]), MONTHS[m[1]], 1)
        return str(s), str(_add_months(s, 1)), s.strftime("%B %Y")
    if m := re.search(r"\blast (\d+) months\b", q):
        s = _add_months(this_month, -int(m[1]))
        return str(s), str(this_month), f"last {m[1]} months ({s:%b %Y} to {_add_months(this_month, -1):%b %Y})"
    if re.search(r"\blast month\b", q):
        s = _add_months(this_month, -1)
        return str(s), str(this_month), f"last month ({s:%B %Y})"
    if re.search(r"\blast quarter\b", q):
        cur = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
        s = _add_months(cur, -3)
        return str(s), str(cur), f"last quarter (Q{(s.month - 1) // 3 + 1} {s.year})"
    if re.search(r"\bthis month\b", q):
        return str(this_month), str(tomorrow), f"this month to date ({this_month:%B %Y})"
    if re.search(r"\b(this year|year to date|ytd)\b", q):
        return str(date(today.year, 1, 1)), str(tomorrow), f"{today.year} to date"
    if re.search(r"\blast year\b", q):
        return str(date(today.year - 1, 1, 1)), str(date(today.year, 1, 1)), str(today.year - 1)
    if m := re.search(r"\b(20\d\d)\b", q):
        return f"{m[1]}-01-01", f"{int(m[1]) + 1}-01-01", m[1]
    return None, None, "all time"


class RulePlanner:
    name = "rules"

    def __init__(self, m: dict, values: dict[str, list[str]], today: date):
        self.m, self.values, self.today = m, values, today

    def plan(self, question: str) -> Plan:
        q = " " + re.sub(r"[?!.,]", " ", question.lower()) + " "
        m = self.m
        unsupported = [w for w in m["unsupported"] if re.search(rf"\b{w}s?\b", q)]
        if unsupported:
            return Plan("clarify", reason=" ".join(m["unsupported"][w] for w in unsupported), category="unsupported")

        metrics, rest = [], q
        syn = sorted(((s, k) for k, v in m["metrics"].items() for s in v["synonyms"]), key=lambda x: -len(x[0]))
        for s, k in syn:
            if re.search(rf"\b{re.escape(s)}\b", rest):
                rest = re.sub(rf"\b{re.escape(s)}\b", " ", rest)
                if k not in metrics:
                    metrics.append((q.find(s), k))
        metrics = [k for _, k in sorted(metrics)]

        dims = []
        for d, spec in m["dimensions"].items():
            for s in spec["synonyms"]:
                standalone = s in ("monthly", "quarterly", "yearly", "annual")
                if re.search(rf"\b{GROUP_BEFORE}{re.escape(s)}\b", q) or (standalone and re.search(rf"\b{s}\b", q)):
                    dims.append((q.find(s), d))
                    break
        dims = [d for _, d in sorted(dims)]

        filters: dict[str, list[str]] = {}
        for d, vals in self.values.items():
            for v in vals:
                if re.search(rf"\b{re.escape(v.lower())}\b", q) and not re.search(rf"\b{GROUP_BEFORE}{re.escape(v.lower())}\b", q):
                    if d == "channel" and v == "store" and not re.search(r"\b(in|via|through) (the )?store\b|\bstore channel\b|\bin-store\b", q):
                        continue                                    # 'store' as a word is usually the store dimension
                    filters.setdefault(d, []).append(v)
        start, end, label = parse_time(q, self.today)

        if not metrics:
            if dims or filters or start:
                opts = ", ".join(m["metrics"])
                return Plan("clarify", reason=f"Which measure do you mean? I can report: {opts}.", category="ambiguous")
            return Plan("refuse", reason="I answer questions about sales data (revenue, orders, units, customers, returns).",
                        category="out_of_scope")
        # A word that names a dimension but was used neither to group nor to filter means we misread the question.
        # Answering anyway gives a confident wrong number (the eval caught "by customer segment" -> a grand total).
        filter_words = {v.lower() for vals in filters.values() for v in vals}
        for d, spec in m["dimensions"].items():
            if d in dims or d in filters or d in ("month", "quarter", "year"):
                continue
            hit = [s for s in spec["synonyms"] if s not in filter_words and re.search(rf"\b{re.escape(s)}\b", q)]
            if hit:
                return Plan("clarify", reason=f"Do you want the result split by {d}, or filtered to one {d}? "
                                              f"Try 'by {d}' or name the {d}.", category="ambiguous")
        top = None
        if mt := re.search(r"\btop (\d+)\b", q):
            top = int(mt[1])
        elif re.search(r"\bwhich\b.*\b(most|highest|best|largest|biggest|lowest|least)\b", q):
            top = 1
        elif re.search(r"\b(top|best[- ]selling|best)\b", q) and dims:
            top = m["limits"]["default_top"]
        return Plan("answer", metrics=metrics, dimensions=dims, filters=filters, time_start=start, time_end=end,
                    time_label=label, top=top)


class ClaudePlanner:
    """Claude fills in the plan. Structured output keeps it inside the schema; plan.check() keeps it inside the model.
    The question is untrusted text: it only ever becomes a plan, never SQL, and the input guard has already run."""
    name = "claude"
    MODEL = "claude-opus-5-5"

    def __init__(self, m: dict, values: dict[str, list[str]], today: date, client=None, effort: str = "medium"):
        from assistant.semantic import catalog
        self.m, self.values, self.today, self.effort = m, values, today, effort
        self._client = client
        cat = json.dumps(catalog(m, values), sort_keys=True, indent=1)       # sorted: identical bytes -> prompt cache hits
        self.system = (
            "You turn business questions about a retailer's sales into a query plan. You never write SQL.\n"
            "Use only the metrics, dimensions and filter values in the catalog below.\n"
            "decision='answer' when the question maps clearly to catalog metrics; 'clarify' when the measure is missing, "
            "ambiguous or listed under unsupported (put the question to ask in 'reason'); 'refuse' when the question is "
            "not about this sales data or asks for personal data about individual customers.\n"
            "Time: time_start inclusive and time_end exclusive, YYYY-MM-DD, or empty strings for all time. "
            "'last month', 'last quarter', 'last year' mean the last complete period; 'this year' means 1 January to today.\n"
            "top: N for 'top N' or 'which ... most' (1); 0 otherwise.\n\n"
            f"Catalog:\n{cat}")

    @property
    def client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()    # credentials from ANTHROPIC_API_KEY or `ant auth login`
        return self._client

    def schema(self) -> dict:
        dims = list(self.m["dimensions"])
        return {
            "type": "object", "additionalProperties": False,
            "required": ["decision", "metrics", "dimensions", "filters", "time_start", "time_end", "time_label", "top", "reason", "category"],
            "properties": {
                "decision": {"type": "string", "enum": ["answer", "clarify", "refuse"]},
                "metrics": {"type": "array", "items": {"type": "string", "enum": list(self.m["metrics"])}},
                "dimensions": {"type": "array", "items": {"type": "string", "enum": dims}},
                "filters": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["dimension", "values"],
                    "properties": {"dimension": {"type": "string", "enum": list(self.values)},
                                   "values": {"type": "array", "items": {"type": "string"}}}}},
                "time_start": {"type": "string"}, "time_end": {"type": "string"}, "time_label": {"type": "string"},
                "top": {"type": "integer"}, "reason": {"type": "string"},
                "category": {"type": "string", "enum": ["", "ambiguous", "unsupported", "out_of_scope", "pii"]},
            }}

    def plan(self, question: str) -> Plan:
        r = self.client.beta.messages.create(
            model=self.MODEL, max_tokens=2000,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",     # if the model declines, a fallback model answers
            system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": f"Today is {self.today.isoformat()}.\nQuestion: {question}"}],
            output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": self.schema()}},
        )
        if r.stop_reason == "refusal":
            return Plan("refuse", reason="The question was declined.", category="out_of_scope")
        data = json.loads(next(b.text for b in r.content if b.type == "text"))
        return Plan(data["decision"], metrics=data["metrics"], dimensions=data["dimensions"],
                    filters={f["dimension"]: f["values"] for f in data["filters"]},
                    time_start=data["time_start"] or None, time_end=data["time_end"] or None,
                    time_label=data["time_label"] or "all time", top=data["top"] or None,
                    reason=data["reason"], category=data["category"])
