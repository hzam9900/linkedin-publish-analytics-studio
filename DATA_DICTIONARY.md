# Scheduling data dictionary

Each post has one scheduled row for each standard milestone.

| Field | Type | Meaning |
| --- | --- | --- |
| `publication_local_date` | date | Publication day in the creator's local calendar. The app does not store posting time. |
| `interval` | string | `Initial snapshot`, `24 hours`, `72 hours`, `7 days`, or `30 days`. |
| `collection_date` | date | Planned date for an empty row; actual collection date when metrics are recorded. |
| `collection_status` | string | `planned` (empty placeholder), `recorded` (metrics entered), or `pending` (marked Not collected yet). |

| Milestone | Calendar-day offset | Snapshot code |
| --- | ---: | --- |
| Initial snapshot | 0 | S01 |
| 24 hours | 1 | S02 |
| 72 hours | 3 | S03 |
| 7 days | 7 | S04 |
| 30 days | 30 | S05 |

Dates are calculated as `publication_local_date + interval_days`. Thirty days means 30 calendar days, not one month.

New posts receive all five rows. Missing rows for existing posts are created when the app starts. Planned rows appear in reminders and are excluded from metric-quality warnings. Pending rows are excluded from reminders and warnings, and can be edited later.

This public repository uses fictional examples only. Keep real LinkedIn content, metrics, exports, and media in your private local data.
