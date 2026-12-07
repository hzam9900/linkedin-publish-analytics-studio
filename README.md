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

The app opens in your browser. On first run, it creates the SQLite database at
`%USERPROFILE%/LinkedInAnalyticsPrivate/analytics.db` on Windows, outside this
repository. You can override that location by setting `LINKEDIN_ANALYTICS_DB`
to a full database file path before starting the app. The database is ignored
by Git.

## Current features

- Import one Notion LinkedIn analytics CSV into the local database. Re-importing
  updates matching snapshot IDs instead of duplicating them.
- Add a post once, with its local publication date, text, topic, notes, and an
  optional path to private media.
- Record multiple performance snapshots for each post.
- View saved posts and snapshots.
- Calculate a 30-day collection date as the publication local date plus 30
  calendar days.

To import, select **Import CSV** in the app and choose one LinkedIn database CSV
from the Notion export. Do not import both the regular CSV and the alternate
`_all.csv` view. The app processes the selected file locally and saves
records to the SQLite database on this computer.

## Data model

- `posts`: one record per publication.
- `snapshots`: one record per measurement, linked to a post by `post_id`.

The app is an early local version. Charts, editing and deleting records,
database backup, and CSV export are planned follow-up features.

## Privacy

Keep real analytics, SQLite files, exports, post text, and media out of this
public repository. The `.gitignore` excludes common local database and data
paths. Use synthetic records for examples and tests.

## Scheduling helper

`scheduling.py` calculates a collection date using a fixed number of calendar
days. Synthetic tests are in `tests/test_scheduling.py`.
