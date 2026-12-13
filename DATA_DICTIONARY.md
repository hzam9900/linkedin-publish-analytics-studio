# Public scheduling data dictionary

| Field | Type | Meaning | Rule |
| --- | --- | --- | --- |
| publication_local_date | datetime.date | Date the post was published in the publisher's local calendar | Input to the schedule; supplied in local calendar time |
| snapshot_interval | string | Planned collection milestone | Initial snapshot, 24 hours, 72 hours, 7 days, or 30 days |
| interval_days | integer | Calendar-day offset for a milestone | Initial = 0; 24 hours = 1; 72 hours = 3; 7 days = 7; 30 days = 30 |
| collection_date | datetime.date | Planned date for collecting a snapshot | publication_local_date + timedelta(days=interval_days) |
| collection_status | string | State of a scheduled milestone | planned = an automatically created empty placeholder; recorded = metrics entered; pending = explicitly marked Not collected yet. Planned and pending rows store unknown metrics and are excluded from data-quality warnings. Pending rows are excluded from reminders; planned rows remain in reminders until recorded or marked pending. |

The 72-hour milestone is three calendar days after the publication local date.
The 30-day milestone is exactly 30 calendar days after publication, rather
than the corresponding date one month later.

This repository uses synthetic dates and test examples only. It contains no
private LinkedIn post text, performance records, identifiers, or images.

When a post is created, the app creates five scheduled snapshot rows: Initial snapshot (day 0), 24 hours (day 1), 72 hours (day 3), 7 days, and 30 days. Existing posts receive any missing rows when the app starts. Recorded analytics and explicitly pending snapshots are preserved.

A pending snapshot marks a planned collection attempt that was not captured (for example, the user was unavailable or LinkedIn analytics were not visible). Edit it to Recorded and enter the actual metrics later. Blank metric inputs remain blank; zero is reserved for an actual reported zero.
