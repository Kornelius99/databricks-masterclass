"""Cleaning rules for ShopFlow orders."""


def parse_amount(value: str) -> float | None:
    """'1,234.50' -> 1234.5; anything unparseable -> None (quarantined later)."""
    try:
        return float(value.replace(",", "").strip())
    except (ValueError, AttributeError):
        return None


def clean_customer_id(value: str) -> str:
    return value.strip().upper()


def normalize_email(value: str | None) -> str | None:
    """' Alice@Example.COM ' -> 'alice@example.com'; empty -> None."""
    if value is None or not value.strip():
        return None
    return value.strip().lower()
