# LinkedIn Performance Analytics

A local Streamlit app for recording LinkedIn post details and performance snapshots. The app uses SQLite on your computer; real posts, metrics, and media are not included in this repository.

## Run locally

1. Install Python 3.10 or newer.
2. Open a terminal in this project folder.
3. Create and activate a virtual environment (optional but recommended):

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

4. Install the app dependency and start Streamlit:

   ```powershell
   py -m pip install -r requirements.txt
   py -m streamlit run app.py
   ```

The app is configured to listen on localhost on this computer only. On first run,
it creates the SQLite database at
`%USERPROFILE%/LinkedInAnalyticsPrivate/analytics.db` on Windows, outside this
repository. You can override that location by setting `LINKEDIN_ANALYTICS_DB`
to a full database file path before starting the app. The database is ignored
by Git.

## Import your existing Notion data

1. Export the LinkedIn database from Notion as CSV.
2. If the export is a ZIP, extract it locally.
3. In the app, select **Import CSV** and choose the main LinkedIn database CSV.
   Do not import both the regular CSV and the alternate `_all.csv` view.
4. Review the success message; the app reports how many posts and snapshots it
   imported.

The selected file is processed by the local app and saved to the SQLite
database on this computer. Importing the same export again updates matching
snapshot IDs instead of duplicating them. Existing manually entered records are
not deleted.

## Snapshot protocol

The planned collection milestones are **initial**, **24 hours**, **72 hours**,
**7 days**, and **30 calendar days** from the publication local date. The
72-hour milestone is three calendar days after publication. The 30-day date is
calculated as publication local date plus 30 days, not as one month later.

For a post published on 2026-11-26, the milestones fall on November 26, 27,
29, December 3, and December 26, 2026.

## Current features

- Import one Notion LinkedIn analytics CSV into the local database.
- Add a post once, with its local publication date, text, topic, notes, and an
  optional path to private media.
- Record missing protocol snapshots from a dropdown showing the snapshot ID, due date, and interval; saving fills an imported empty row when one exists.
- View in-app reminders for overdue and upcoming missing collection milestones (the app must be open; these are not desktop notifications).
- Record multiple performance snapshots for each post.
- View saved posts and snapshots.
- Calculate a 30-day collection date as the publication local date plus 30
  calendar days.

## Data model

- `posts`: one record per publication.
- `snapshots`: one record per measurement, linked to a post by `post_id`.

The app is an early local version. Charts, editing and deleting records,
database backup, and CSV export are planned follow-up features.

## Privacy

Keep real analytics, SQLite files, exports, post text, and media out of this
public repository. The app's file uploader is intended for local use with the
server bound to localhost. The `.gitignore` excludes common local database and
data paths. Use synthetic records for examples and tests.

## Scheduling helper

`scheduling.py` defines the agreed snapshot milestones and calculates their
dates from a publication local date. Synthetic tests are in
`tests/test_scheduling.py`.
