# LinkedIn Performance Analytics

A local Streamlit app for tracking LinkedIn posts and performance snapshots. Your records are stored in a SQLite database on your computer; this public repository contains no personal post data.

## Start the app on Windows

1. Install [Python 3.10 or newer](https://www.python.org/downloads/) and [GitHub Desktop](https://desktop.github.com/).
2. In GitHub Desktop, choose **File → Clone Repository → URL**. Paste:
   `https://github.com/hzam9900/linkedin-publish-analytics-studio.git`
   Choose a local folder and select **Clone**.
3. Choose **Repository → Show in Explorer**. In File Explorer, open the project folder, select the address bar, type `powershell`, and press Enter.
4. In PowerShell, create an isolated Python environment, install the app, and start it:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m streamlit run app.py
   ```

   This uses the environment's Python directly; activation is not required. If `py` is not recognized, use `python` for the first command.

5. Open the local address Streamlit prints, usually `http://localhost:8501`.

Stop the app by returning to PowerShell and pressing **Ctrl+C**.

For macOS or Linux, use `python3 -m venv .venv`, then `.venv/bin/python -m pip install -r requirements.txt` and `.venv/bin/python -m streamlit run app.py`.

The app is designed for local use. You do not need the **Deploy** button. Do not deploy real analytics to a hosted service without first designing private access and persistent storage.

## Start tracking

### Starting from scratch

1. Choose **Add a post**. Enter a post ID, its publication date in your local calendar, and any details you want to keep.
2. Saving the post creates five scheduled rows: **Initial snapshot** (day 0), **24 hours** (day 1), **72 hours** (day 3), **7 days**, and **30 days**. These are calendar dates; the app does not store a time of day. Thirty days means publication date + 30 calendar days, not one month.
3. Choose **Record a snapshot** to enter a milestone's metrics. Leave unavailable values blank; use 0 only when LinkedIn reported a real zero. Choose **Not collected yet** if you missed the collection or analytics were unavailable.
4. In **Overview**, **Metrics captured** shows recorded milestones out of the scheduled total; empty placeholders do not count as captured analytics.
5. If you record a missed snapshot later, use **Overview → Recent snapshots → Edit snapshot**, mark it **Recorded**, and enter the metrics.
6. Use **Collection reminders** while the app is open, **Performance analysis** to compare posts at the same milestone, and **Backup & export** to save a private copy.

**Core interactions** = reactions + comments + reposts.  
**Core engagement rate** = core interactions ÷ impressions × 100.

### Importing existing records

You can adapt a spreadsheet from Excel, Monday.com, Notion, or another system. You do not need Notion. Prepare one UTF-8 CSV with at most one row per milestone per post, then choose **Import CSV**. The app creates any missing standard milestones for each imported post.

See the [CSV preparation guide](docs/csv-import-guide.md) for exact headers and a synthetic example. The importer includes post text, post URL, snapshot metrics, and snapshot notes. Topic, post-level learning notes, and media files are not imported. Matching snapshot IDs update existing rows; other local records are kept.

## Keep your data private

- The local database is stored outside the project folder in `LinkedInAnalyticsPrivate/analytics.db` under your home folder (on Windows: `%USERPROFILE%\LinkedInAnalyticsPrivate\analytics.db`). Set `LINKEDIN_ANALYTICS_DB` to choose another file.
- Real CSV exports, post text, media, and SQLite backups are private. Keep them out of GitHub; `.gitignore` excludes CSV, spreadsheet, ZIP, and database files.
- The SQLite file has no app password or app-level encryption. Protect your Windows account and private backups.
- **Backup & export** downloads the complete SQLite database and readable CSVs. Store them privately. To restore a backup, stop Streamlit, keep a copy of the current database, and replace `analytics.db` with the backup.
- **Collection reminders** appear only while the app is running; they are not desktop notifications.
- The app does not connect to LinkedIn. You enter analytics manually.

## Get code updates

In GitHub Desktop, choose **Fetch origin**, then **Pull origin**. Stop and restart Streamlit. Your database is outside the cloned project, so pulling code updates does not replace your records.

## Fork and license

A fork is a separate GitHub copy for your own changes. It does not change the original repository unless you submit a pull request. The MIT License permits reuse for any purpose when copies retain the original copyright and license notice. See [LICENSE](LICENSE).

## Project map

- `app.py`: interface and workflows.
- `database.py`: SQLite storage, CSV import, and export.
- `scheduling.py`: fixed calendar-day milestones.
- `docs/csv-import-guide.md`: CSV format and import steps.
- `DATA_DICTIONARY.md`: schedule fields and statuses.
- `tests/test_scheduling.py`: synthetic date-calculation tests.
