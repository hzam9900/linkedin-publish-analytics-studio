"""Calendar-day collection schedule and reminder helpers."""
from datetime import date, timedelta
from typing import Any

SNAPSHOT_INTERVAL_DAYS = {
    "Initial snapshot": 0,
    "24 hours": 1,
    "72 hours": 3,
    "7 days": 7,
    "30 days": 30,
}

SNAPSHOT_METRIC_FIELDS = (
    "impressions",
    "reach",
    "reactions",
    "comments",
    "reposts",
    "saves",
    "sends",
    "profile_views",
    "new_followers",
    "clicks",
    "in_network_pct",
    "out_of_network_pct",
    "core_interactions",
    "core_engagement_rate",
)


def collection_date(publication_local_date: date, days_after: int = 30) -> date:
    """Return a date a fixed number of calendar days after publication."""
    if days_after < 0:
        raise ValueError("days_after must be non-negative")
    return publication_local_date + timedelta(days=days_after)


def snapshot_schedule(publication_local_date: date) -> dict[str, date]:
    """Return dates for the agreed snapshot milestones."""
    return {
        interval: collection_date(publication_local_date, days)
        for interval, days in SNAPSHOT_INTERVAL_DAYS.items()
    }


def missing_snapshot_schedule(
    publication_local_date: date,
    snapshots: list[dict[str, Any]],
) -> dict[str, date]:
    """Return milestones with no saved metrics; zero-valued metrics count as recorded."""
    complete_intervals = {
        row.get("interval")
        for row in snapshots
        if any(row.get(field) is not None for field in SNAPSHOT_METRIC_FIELDS)
    }
    return {
        interval: due_date
        for interval, due_date in snapshot_schedule(publication_local_date).items()
        if interval not in complete_intervals
    }
