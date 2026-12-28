"""Cleaning rules for ShopFlow orders."""


def parse_amount(value: str) -> float | None:
    try:
        return round(float(value.replace(",", "").replace("£", "").strip()), 2)
    except (ValueError, AttributeError):
        return None


def clean_customer_id(value: str) -> str:
    return value.strip().upper()
