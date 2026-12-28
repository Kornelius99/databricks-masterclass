import re

AMOUNT = re.compile(r"^-?\d{1,3}(,\d{3})*(\.\d+)?$|^-?\d+(\.\d+)?$")


def parse_amount(value: str | None) -> float | None:
    """'1,234.50' -> 1234.5 ; unparseable or ambiguous -> None (quarantined later)."""
    if value is None:
        return None
    v = value.replace("£", "").strip()
    if not AMOUNT.match(v):
        return None
    return round(float(v.replace(",", "")), 2)


def dedupe_latest(rows: list[dict], key: str, order_by: str) -> list[dict]:
    """Keep the row with the highest `order_by` per `key`."""
    best: dict = {}
    for r in rows:
        if r[key] not in best or r[order_by] > best[r[key]][order_by]:
            best[r[key]] = r
    return list(best.values())
