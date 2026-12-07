"""Calendar-day collection schedule helpers for the LinkedIn analytics app."""
from datetime import date, timedelta

# The 72-hour milestone is three calendar days after publication.
SNAPSHOT_INTERVAL_DAYS = {
    "Initial snapshot": 0,
    "24 hours": 1,
    "72 hours": 3,
    "7 days": 7,
    "30 days": 30,
}


def collection_date(publication_local_date: date, days_after: int = 30) -> date:
    """Return a date a fixed number of calendar days after publication.

    publication_local_date must already be expressed in the publisher's local
    calendar. No month arithmetic or UTC conversion occurs.
    """
    if days_after < 0:
        raise ValueError("days_after must be non-negative")
    return publication_local_date + timedelta(days=days_after)


def snapshot_schedule(publication_local_date: date) -> dict[str, date]:
    """Return dates for the agreed snapshot milestones."""
    return {
        interval: collection_date(publication_local_date, days)
        for interval, days in SNAPSHOT_INTERVAL_DAYS.items()
    }
