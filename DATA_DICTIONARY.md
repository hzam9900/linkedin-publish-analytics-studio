# Public scheduling data dictionary

| Field | Type | Meaning | Rule |
| --- | --- | --- | --- |
| publication_local_date | datetime.date | Date the post was published in the publisher's local calendar | Input to the schedule; supplied in local calendar time |
| snapshot_interval | string | Planned collection milestone | Initial snapshot, 24 hours, 72 hours, 7 days, or 30 days |
| interval_days | integer | Calendar-day offset for a milestone | Initial = 0; 24 hours = 1; 72 hours = 3; 7 days = 7; 30 days = 30 |
| collection_date | datetime.date | Planned date for collecting a snapshot | publication_local_date + timedelta(days=interval_days) |

The 72-hour milestone is three calendar days after the publication local date.
The 30-day milestone is exactly 30 calendar days after publication, rather
than the corresponding date one month later.

This repository uses synthetic dates and test examples only. It contains no
private LinkedIn post text, performance records, identifiers, or images.
