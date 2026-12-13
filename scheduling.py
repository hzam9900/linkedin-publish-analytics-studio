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

SNAPSHOT_INTERVAL_CODES = {
    "Initial snapshot": "S01",
    "24 hours": "S02",
    "72 hours": "S03",
    "7 days": "S04",
    "30 days": "S05",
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
    """Return milestones without metrics or an explicit Not collected yet status."""
    complete_intervals = {
        row.get("interval")
        for row in snapshots
        if row.get("collection_status") == "pending"
        or any(row.get(field) is not None for field in SNAPSHOT_METRIC_FIELDS)
    }
    return {
        interval: due_date
        for interval, due_date in snapshot_schedule(publication_local_date).items()
        if interval not in complete_intervals
    }


def snapshot_code(post_id: str, interval: str) -> str:
    """Return a stable S01-S05 snapshot code for a post and planned interval."""
    code = SNAPSHOT_INTERVAL_CODES.get(interval)
    if code is None:
        raise ValueError(f"Unknown planned snapshot interval: {interval}")
    return f"{post_id}-{code}"
