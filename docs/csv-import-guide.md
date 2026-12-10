# CSV import and preparation guide

The app can import a single CSV containing posts and their snapshot rows. The CSV can come from Excel, Monday.com, Notion, or another system, but it must be reshaped to the column names and structure below first. The importer does not automatically understand arbitrary exports.

Keep your original export as a backup. Prepare and import the CSV while running the app on your own computer. Do not commit your real CSV, post text, images, metrics, or SQLite database to a public GitHub repository.

## Choose your starting path

- **Starting from zero:** You do not need a CSV. Run the app, choose **Add a post** for each LinkedIn post, then use **Record a snapshot** for each collection milestone.
- **Bringing in existing records:** Export or copy your data to a spreadsheet, map it to the format below, save one CSV, then choose **Import CSV** in the app.

The app records one post row in its posts table and one row per measurement in its snapshots table. A post can therefore have several snapshot rows. Keep the post text on one row only (normally the initial snapshot row); it is stored once per post.

## Required columns

Your CSV must include these four headers exactly:

| CSV header | Meaning |
| --- | --- |
| snapshot_id | A stable, unique ID for this snapshot row, such as LI-2026-003-S01. Reuse the same ID when re-importing an updated row. |
| post_id | A stable ID shared by every snapshot for the same LinkedIn post, such as LI-2026-003. |
| collection_date | The date the metrics were collected. Accepted formats include YYYY-MM-DD and MM/DD/YYYY. |
| interval | The milestone label. Use one of the exact labels below so the app recognizes the planned milestone. |

The planned labels are **Initial snapshot**, **24 hours**, **72 hours**, **7 days**, and **30 days**. The schedule uses calendar days from the post's local publication date: initial is day 0; 24 hours is day 1; 72 hours is day 3; 7 days is day 7; and 30 days is day 30. The 30-day date means publication date + 30 calendar days, not one month later.

## Optional columns the importer recognizes

Use these exact, case-sensitive headers. Unrecognized columns are ignored.

| CSV header | Imported as |
| --- | --- |
| Post Content (Text) | Post text, saved once on the post. Include it on one row for that post. |
| post_url | LinkedIn post URL. |
| impressions | Impressions |
| reach | Reach |
| reactions | Reactions |
| comments | Comments |
| reposts | Reposts |
| saves | Saves |
| sends | Sends |
| prof_views | Profile views |
| new_follow | New followers |
| clicks | Clicks |
| in_network_pct | In-network percentage |
| out_of_network_pct | Out-of-network percentage |
| core_interactions | Recalculated on import as reactions + comments + reposts. |
| core_engagement_rate | Recalculated on import as core interactions ÷ impressions × 100. |
| notes | Notes for this snapshot |

The current importer does not map topic, post-level learning notes, image/media files, or arbitrary extra columns. Keep those in your source records; add support in the app before relying on the CSV import to bring them across.

## Metric calculations and data checks

The importer and manual snapshot forms calculate these derived values from raw snapshot metrics:

- **Core interactions** = reactions + comments + reposts.
- **Core engagement rate** = core interactions ÷ impressions × 100.

All three interaction counts must be present before core interactions are calculated. Impressions must be greater than zero before the rate is calculated. Any supplied core_interactions or core_engagement_rate CSV values are replaced with the calculated values.

Enter in-network and out-of-network percentages as percentage values (for example, 70 and 30), not as view counts. When both are available, they should total approximately 100%. The app flags missing values or totals outside a one-percentage-point tolerance; it does not change the entered values.

For a planned snapshot that has not been collected yet, include its row with the correct snapshot_id, post_id, collection_date, and interval, and leave metric cells blank. This lets the app show the missing milestone for collection. Enter a numeric zero only when the measured value was actually zero; blank means not collected / unknown.

## Synthetic example

This example uses made-up data. For a real post, replace the IDs, dates, and values. The five rows below represent one post and its five scheduled milestones; the 30-day metrics are blank because they have not been collected yet.

~~~csv
snapshot_id,post_id,collection_date,interval,Post Content (Text),post_url,impressions,reach,reactions,comments,reposts,saves,sends,prof_views,new_follow,clicks,in_network_pct,out_of_network_pct,core_interactions,core_engagement_rate,notes
LI-2026-003-S01,LI-2026-003,2026-12-01,Initial snapshot,"A synthetic example post.",https://www.linkedin.com/posts/example,10,8,1,0,0,0,0,0,0,0,70,30,1,10,synthetic
LI-2026-003-S02,LI-2026-003,2026-12-02,24 hours,,,,,,,,,,,,,,,,,
LI-2026-003-S03,LI-2026-003,2026-12-04,72 hours,,,,,,,,,,,,,,,,,
LI-2026-003-S04,LI-2026-003,2026-12-08,7 days,,,,,,,,,,,,,,,,,
LI-2026-003-S05,LI-2026-003,2026-12-31,30 days,,,,,,,,,,,,,,,,,
~~~

Dates in the example follow a publication local date of 2026-12-01. Keep each post's publication date in the **Initial snapshot** row; the importer uses that row's collection_date as the post's publication local date.

## Prepare a CSV from another tool

1. Export or copy the source table into Excel or another spreadsheet.
2. Keep one row per snapshot. Repeat post_id on each snapshot row and assign a different snapshot_id to each row.
3. Rename or map the source columns to the exact headers above. For example, map “Profile views” to prof_views and “New followers” to new_follow.
4. Set the initial row's collection_date to the post's publication local date. Use the exact milestone labels above.
5. Put post text on one row for the post; leave it blank on its other snapshot rows.
6. Leave uncollected metrics blank. Use numbers for measured metrics; percentages may include a percent sign.
7. Save as UTF-8 CSV and import that one CSV in the app's **Import CSV** page. If your export contains multiple CSV files or alternate “all rows” views, choose only the one you prepared.

## Re-import behavior

The importer matches rows by snapshot_id. Re-importing a row with the same ID updates that snapshot instead of making a duplicate. Keep the IDs stable when correcting data. Rows without both snapshot_id and post_id are skipped. The import is transactional: if a row is invalid, the import reports an error and does not partially save the batch.
