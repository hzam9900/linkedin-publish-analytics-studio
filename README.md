# LinkedIn Performance Analytics

A local Streamlit app for recording LinkedIn posts and performance snapshots. The app uses a SQLite database on your computer; real posts, metrics, and media are not included in this repository.

## Choose how to start

### 1. Starting fresh

You do not need a Notion export or an existing CSV.

1. Install and run the app using the instructions below.
2. In the sidebar, choose **Add a post** and enter a post ID, its publication local date, and any post details you want to track. Saving a post automatically creates five scheduled snapshot rows.
3. Choose **Record a snapshot** to fill a milestone row. Mark it **Recorded** when you enter metrics. If you are unavailable or LinkedIn has not surfaced the analytics, mark it **Not collected yet**; the app saves the milestone without treating blank values as zero.
4. When metrics are available, use **Overview → Recent snapshots → Edit snapshot**, switch the status to **Recorded**, and enter the values. Blank metric fields stay blank; enter 0 only when LinkedIn reports an actual zero.
5. Core metrics are calculated automatically. **Collection reminders** and **30-day schedule** show milestones while the app is open.

The planned milestones are **Initial snapshot**, **24 hours**, **72 hours**, **7 days**, and **30 days**. These use calendar days from the publication local date. The 72-hour milestone is day 3; the 30-day date is publication date + 30 calendar days, not one month later. Existing posts are backfilled with any missing schedule rows when the app starts; recorded or explicitly pending snapshots are preserved.

### 2. Bringing data from an existing tool

If your records live in Excel, Monday.com, Notion, or another database, export or copy them into a spreadsheet and adapt them to the app's CSV format. The importer does not accept every software export as-is. The Import CSV page accepts this prepared format; it does not require a Notion account or export.

1. Keep an untouched copy of your original export.
2. Reshape the data to one row per snapshot, with the required IDs, dates, and interval labels.
3. Map column names to the importer's supported headers.
4. Save a single UTF-8 CSV and import it from the app's **Import CSV** page.

See the [CSV preparation and import guide](docs/csv-import-guide.md) for exact headers, supported fields, a synthetic example, and the import steps. Data imported through the CSV currently includes post text, post URL, snapshot metrics, and snapshot notes. Topic, post-level learning notes, images/media, and other extra columns are not imported automatically.

The selected CSV is processed by the local app and saved to the SQLite database on this computer. Re-importing rows with the same snapshot IDs updates those rows instead of duplicating them. Keep IDs stable when correcting an import.

## Run locally

1. Install Python 3.10 or newer.
2. Download or clone this repository, then open a terminal in the project folder.
3. Create and activate a virtual environment (optional but recommended):

   ~~~powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ~~~

4. Install the app dependency and start Streamlit:

   ~~~powershell
   py -m pip install -r requirements.txt
   py -m streamlit run app.py
   ~~~

The app is configured to listen on localhost on this computer only. On first run, it creates the SQLite database at
%USERPROFILE%/LinkedInAnalyticsPrivate/analytics.db on Windows, outside this repository. You can override that location by setting LINKEDIN_ANALYTICS_DB to a full database file path before starting the app. The database is ignored by Git.

To stop the app, return to the terminal and press Ctrl+C.

## Use, copy, or customize the project

- **Use the app on your computer:** download or clone the repository. You do not need to fork it just to run it.
- **Make your own independent GitHub copy and change it:** fork the repository, then clone your fork to your computer. A fork is a separate GitHub repository connected to the original project; your changes stay in your fork unless you propose them back to the original.
- **Change this repository directly:** if you have write access, you can work in a branch in this repository.

GitHub explains [how forks work](https://docs.github.com/en/pull-requests/reference/forks) and [how to create a fork](https://docs.github.com/en/pull-requests/how-tos/work-with-forks/fork-a-repo).

## First MVP features

- Add and edit posts, including the post ID and LinkedIn URL; delete a post with its snapshots after confirming.
- Import one prepared CSV, or enter posts and snapshots manually.
- Automatically create all five scheduled milestone rows when a post is added, and backfill missing rows for existing posts when the app starts. Empty future milestones show as **Upcoming**; overdue planned rows remain available for recording or marking **Not collected yet** and are excluded from metric quality checks.
- Enter impressions, reach, reactions, comments, reposts, saves, sends, profile views, new followers, clicks, in-network percentage, out-of-network percentage, and snapshot notes. Blank fields remain unknown; enter 0 only when LinkedIn reports a true zero.
- Calculate core interactions and core engagement rate automatically.
- Flag missing or inconsistent network percentages and incomplete core metrics.
- Compare posts at the same milestone with filters for publication date, topic, and post.
- Download posts and snapshot CSVs, or a complete SQLite backup.

## Metric definitions

- **Core interactions** = reactions + comments + reposts.
- **Core engagement rate** = core interactions ÷ impressions × 100.
- Both core metrics are recalculated when you import, add, or edit a snapshot. The app leaves core interactions blank until reactions, comments, and reposts are all entered; it leaves the rate blank until impressions are greater than zero.
- Each post has five scheduled snapshot rows: Initial, 24 hours, 72 hours, 7 days, and 30 days. Empty future or same-day rows are labeled **Upcoming**; overdue planned rows are labeled **Awaiting collection**. Planned rows stay out of data-quality warnings until metrics are entered. A **Not collected yet** snapshot stores no metric values and is excluded from quality warnings and missing-milestone reminders until edited.
- In-network and out-of-network values are percentages of impressions, not raw view counts. For recorded snapshots, the app flags a split when either value is missing or the two values do not total approximately 100% (within one percentage point).

The app is a local first MVP. It does not connect to LinkedIn or provide automatic desktop notifications.

## Backups and privacy

The SQLite database is stored outside the repository at
%USERPROFILE%/LinkedInAnalyticsPrivate/analytics.db on Windows. **Backup & export** provides a full SQLite backup and readable CSV exports. The SQLite backup contains private posts, metrics, notes, URLs, and local media paths; store it privately. To restore it, stop Streamlit, save a copy of the current database elsewhere, and replace the local analytics.db with the backup.

Keep real analytics, SQLite files, exports, post text, and media out of this public repository. The .gitignore excludes common local database and data paths. Use synthetic records in examples and tests.

## Scheduling helper

scheduling.py defines the planned snapshot milestones and calculates their dates from a publication local date. Synthetic scheduling tests are in tests/test_scheduling.py.
