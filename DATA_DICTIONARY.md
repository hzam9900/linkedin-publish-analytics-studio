# Public scheduling candidate data dictionary

| Field | Type | Meaning | Rule |
| --- | --- | --- | --- |
| `publication_local_date` | `datetime.date` | Date the post was published in the publisher's local calendar | Input to schedule calculation; time zone conversion must happen before this helper is called |
| `days_after` | integer | Number of calendar days after publication for the scheduled collection | Defaults to 30; negative values are invalid |
| `collection_date` | `datetime.date` | Planned calendar date for collecting a snapshot | `publication_local_date + timedelta(days=days_after)` |

This candidate contains code and synthetic test examples only. It contains no
private LinkedIn post text, performance records, identifiers, or images.
