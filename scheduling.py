"""Calendar-day collection schedule helpers for the public analytics app."""

from datetime import date, timedelta


def collection_date(publication_local_date: date, days_after: int = 30) -> date:
    """Return a collection date a fixed number of calendar days after publication.

    ``publication_local_date`` must already be the publication date in the
    publisher's local calendar. No month arithmetic or UTC conversion occurs.
    """
    if days_after < 0:
        raise ValueError("days_after must be non-negative")
    return publication_local_date + timedelta(days=days_after)
