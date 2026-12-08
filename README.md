# LinkedIn Performance Analytics

A local Streamlit app for recording LinkedIn posts and performance snapshots. The app uses a SQLite database on your computer; real posts, metrics, and media are not included in this repository.

## Choose how to start

### 1. Starting fresh

You do not need a Notion export or an existing CSV.

1. Install and run the app using the instructions below.
2. In the sidebar, choose **Add a post** and enter a post ID, its publication local date, and any post details you want to track.
3. After publishing, choose **Record a snapshot** and select the missing milestone. Enter the metrics from LinkedIn and save.
4. Repeat when each milestone is due. **Collection reminders** and **30-day schedule** show pending dates while the app is open.

The planned milestones are **Initial snapshot**, **24 hours**, **72 hours**, **7 days**, and **30 days**. These use calendar days from the publication local date. The 72-hour milestone is day 3; the 30-day date is publication date + 30 calendar days, not one month later.

### 2. Bringing data from an existing tool

If your records live in Excel, Monday.com, Notion, or another database, export or copy them into a spreadsheet and adapt them to the app's CSV format. The importer does not accept every software export as-is. The current app screen still uses some legacy Notion wording, but the CSV format in this guide can be prepared from any source.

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

## Current features

- Add posts manually and record their local publication dates.
- Import a single CSV using the supported format in the import guide.
- Record missing snapshots from a dropdown showing snapshot ID, due date, and interval.
- View overdue and upcoming collection reminders while the app is open; these are not desktop notifications.
- View saved posts and snapshots.
- Calculate the 30-day collection date as publication local date + 30 calendar days.

The app is an early local version. Charts, editing and deleting records, database backup, and CSV export are planned follow-up features.

## Privacy

Keep real analytics, SQLite files, exports, post text, and media out of this public repository. Store those in the app's private local data folder. The .gitignore excludes common local database and data paths. Use synthetic records in examples and tests.

## Scheduling helper

scheduling.py defines the planned snapshot milestones and calculates their dates from a publication local date. Synthetic scheduling tests are in tests/test_scheduling.py.
