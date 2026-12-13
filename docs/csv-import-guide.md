# Prepare and import a CSV

Use this guide to bring records from Excel, Monday.com, Notion, or another system into the local app. The importer needs one prepared CSV; it cannot interpret arbitrary exports automatically.

## Prepare the file

1. Keep an untouched copy of the source export.
2. Make one UTF-8 CSV with at most one row per milestone per post. Reuse the same `post_id` for a post and give every row a unique `snapshot_id`.
3. Include these exact required headers:

| Header | Meaning |
| --- | --- |
| `snapshot_id` | Stable unique ID for the snapshot row. Keep it when correcting or re-importing. |
| `post_id` | Stable ID for the LinkedIn post. |
| `collection_date` | Planned date or actual collection date. Accepted: `YYYY-MM-DD`, `MM/DD/YYYY`, or month-name dates. |
| `interval` | Exact label: `Initial snapshot`, `24 hours`, `72 hours`, `7 days`, or `30 days`. |

For each post, include either an **Initial snapshot** row dated on the publication local date, or the optional `publication_local_date` column on its row(s). If both are supplied, the dates must match. You can use a `planned` Initial snapshot row when you have no initial analytics.

The schedule uses calendar dates: initial = day 0; 24 hours = day 1; 72 hours = day 3; 7 days = day 7; 30 days = day 30. The app stores dates, not times.

## Optional headers

Headers are case-sensitive. Other columns are ignored.

| Header | Meaning |
| --- | --- |
| `publication_local_date` | Publication date; repeat it on each row if you use it instead of an Initial snapshot row. |
| `Post Content (Text)` | Post text, stored once per post. Put it on one row only. |
| `post_url` | LinkedIn post URL. |
| `collection_status` | `planned`, `recorded`, or `pending`. Blank means `recorded`. |
| `impressions`, `reach`, `reactions`, `comments`, `reposts`, `saves`, `sends`, `prof_views`, `new_follow`, `clicks` | Non-negative whole-number counts. |
| `in_network_pct`, `out_of_network_pct` | Percentages from 0 to 100, not counts. |
| `notes` | Notes for this snapshot. |
| `core_interactions`, `core_engagement_rate` | Accepted but recalculated from the raw metrics. |

Use `planned` for an empty scheduled row and `pending` for a milestone marked **Not collected yet**. Both require blank metric cells. Use `recorded` when at least one metric was captured; an all-blank row is treated as planned. Blank means unknown; 0 means LinkedIn reported zero.

## What the app does

- It creates any missing standard milestones for every imported post. You do not need to add future placeholder rows to the CSV.
- It rejects missing publication dates, unknown intervals, duplicate IDs or milestones within the file, and invalid numeric values before saving.
- Matching `snapshot_id` rows are updated. Records absent from the CSV are kept; they are not deleted.
- The import is local and transactional: an invalid batch is not partially saved.
- It imports post text, post URL, snapshot metrics, and snapshot notes. Topic, post-level learning notes, and media files are not imported.

## Metrics

- **Core interactions** = reactions + comments + reposts.
- **Core engagement rate** = core interactions ÷ impressions × 100.
- Core interactions stay blank until all three interaction counts are present. The rate stays blank until impressions are greater than zero.
- In-network and out-of-network percentages should total approximately 100% (within one percentage point).

## Example

This fictional file has no initial analytics. The app creates the other four scheduled rows from the publication date.

~~~csv
snapshot_id,post_id,publication_local_date,collection_date,interval,collection_status
POST-DEMO-001-S01,POST-DEMO-001,2031-04-10,2031-04-10,Initial snapshot,planned
~~~

## Import and re-import

1. In the app, choose **Import CSV** and select the prepared file.
2. Review the success summary or correct any validation message.
3. Keep IDs stable when fixing data and importing again. Matching snapshot IDs update existing rows.

Do not upload real CSVs, post text, media, or SQLite backups to this public repository.
