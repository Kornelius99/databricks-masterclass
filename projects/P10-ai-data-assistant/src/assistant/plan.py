"""The query plan: the only thing a planner (rules or an LLM) is allowed to produce."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Plan:
    decision: str                                    # answer | clarify | refuse
    metrics: list[str] = field(default_factory=list)
    dimensions: list[str] = field(default_factory=list)
    filters: dict[str, list[str]] = field(default_factory=dict)
    time_start: str | None = None                    # inclusive, YYYY-MM-DD
    time_end: str | None = None                      # exclusive
    time_label: str = "all time"
    top: int | None = None                           # order by first metric desc, keep N rows
    reason: str = ""                                 # why clarify / refuse
    category: str = ""                               # injection | dml | pii | out_of_scope | unsupported | ambiguous

    def to_dict(self) -> dict:
        return asdict(self)


class PlanError(Exception):
    pass


def check(plan: Plan, m: dict, values: dict[str, list[str]]) -> Plan:
    """Every planner's output goes through this. An LLM can be wrong or manipulated; the plan cannot be outside the model."""
    if plan.decision not in ("answer", "clarify", "refuse"):
        raise PlanError(f"bad decision {plan.decision!r}")
    if plan.decision != "answer":
        return plan
    if not plan.metrics:
        raise PlanError("an answer needs at least one metric")
    for x in plan.metrics:
        if x not in m["metrics"]:
            raise PlanError(f"unknown metric {x!r}")
    for x in plan.dimensions:
        if x not in m["dimensions"]:
            raise PlanError(f"unknown dimension {x!r}")
    for d, vals in plan.filters.items():
        if d not in values:
            raise PlanError(f"cannot filter on {d!r}")
        bad = [v for v in vals if v not in values[d]]
        if bad:
            raise PlanError(f"unknown {d} value(s) {bad}")
    import datetime as dt
    for t in (plan.time_start, plan.time_end):
        if t is not None:
            dt.date.fromisoformat(t)
    lim = m["limits"]["max_rows"]
    if plan.top is not None and not (1 <= plan.top <= lim):
        raise PlanError(f"top must be 1..{lim}")
    return plan
