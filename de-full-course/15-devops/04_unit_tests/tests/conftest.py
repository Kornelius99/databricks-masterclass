import pytest


@pytest.fixture
def orders():
    """Order O1 arrives twice: the correction loaded later must win."""
    return [
        {"order_id": "O1", "amount": 120.0, "loaded_at": "2026-12-01T09:05"},
        {"order_id": "O2", "amount": 80.0,  "loaded_at": "2026-12-01T10:01"},
        {"order_id": "O1", "amount": 125.0, "loaded_at": "2026-12-01T11:30"},
    ]
