"""The seed records every fresh store starts with."""

from datetime import UTC, datetime, timedelta

from app.models.dataset import Dataset


def build_seed_records(now: datetime | None = None) -> list[Dataset]:
    """The three records from the brief, oldest first.

    Oldest first keeps the insertion sequence in step with the newest-first
    listing order (id 1, 2, 3), and every record added later is newer than all
    of them.
    """
    if now is None:
        now = datetime.now(UTC)
    return [
        Dataset(
            id="3",
            name="Employee Directory",
            owner="HR Team",
            description=(
                "List of current employees with name, department, role, and office "
                "location. Updated weekly."
            ),
            tags=["HR", "PII", "employees", "weekly"],
            summary=(
                "A weekly-refreshed directory of employees including role, department, "
                "and location."
            ),
            created_at=now - timedelta(seconds=3),
        ),
        Dataset(
            id="2",
            name="Product Inventory",
            owner="Operations Team",
            description=(
                "Snapshot of warehouse stock levels by SKU, including product name, "
                "quantity on hand, and reorder threshold."
            ),
            tags=["inventory", "operations", "warehouse"],
            summary=(
                "A warehouse snapshot tracking stock levels and reorder thresholds per product SKU."
            ),
            created_at=now - timedelta(seconds=2),
        ),
        Dataset(
            id="1",
            name="Customer Transactions",
            owner="Finance Team",
            description=(
                "Contains daily transaction records including transaction ID, "
                "customer ID, amount, currency, and timestamp."
            ),
            tags=["finance", "transactions", "PII", "daily"],
            summary=(
                "A daily feed of customer transaction records covering amounts, "
                "currencies, and timestamps."
            ),
            created_at=now - timedelta(seconds=1),
        ),
    ]
