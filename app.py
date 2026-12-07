"""Local Streamlit interface for LinkedIn post and snapshot records."""
from datetime import date, timedelta

import streamlit as st

from database import (
    add_post,
    add_snapshot,
    import_notion_csv,
    initialize_database,
    list_posts,
    list_snapshots,
)

st.set_page_config(page_title="LinkedIn Analytics", page_icon="📊", layout="wide")
initialize_database()

st.title("LinkedIn Performance Analytics")
st.caption("Local app: records are saved in a SQLite database on this computer.")

page = st.sidebar.radio(
    "Go to",
    ["Overview", "Import CSV", "Add a post", "Record a snapshot", "30-day schedule"],
)

posts = list_posts()

if page == "Overview":
    st.subheader("Posts")
    if not posts:
        st.info("No posts yet. Import your Notion CSV or add your first post.")
    else:
        st.dataframe(
            [
                {
                    "Post ID": post["post_id"],
                    "Publication date": post["publication_local_date"],
                    "Topic": post["topic"],
                    "Snapshots": post["snapshot_count"],
                }
                for post in posts
            ],
            use_container_width=True,
            hide_index=True,
        )
    st.subheader("Recent snapshots")
    snapshots = list_snapshots()
    if snapshots:
        st.dataframe(
            [
                {
                    "Post ID": item["post_id"],
                    "Collected": item["collection_date"],
                    "Interval": item["interval"],
                    "Impressions": item["impressions"],
                    "Reach": item["reach"],
                    "Reactions": item["reactions"],
                    "Comments": item["comments"],
                    "Reposts": item["reposts"],
                }
                for item in snapshots
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Snapshots will appear here after import or manual entry.")

elif page == "Import CSV":
    st.subheader("Import your Notion analytics CSV")
    st.write(
        "Choose one LinkedIn database CSV from your Notion export. The import runs "
        "in this local app and saves records to your private SQLite database."
    )
    st.info(
        "Select only one CSV. If your ZIP contains a regular database CSV and an "
        "alternate file ending in _all.csv, import the regular CSV only."
    )
    uploaded = st.file_uploader(
        "Choose the LinkedIn analytics CSV",
        type=["csv"],
        help="The CSV is processed by this app on your computer; it is not sent to GitHub.",
    )
    if uploaded is not None:
        st.caption(f"Selected: {uploaded.name} ({uploaded.size:,} bytes)")
        st.warning(
            "Importing again updates matching Notion snapshot IDs and does not create "
            "duplicates. Existing manually entered records are not deleted."
        )
        if st.button("Import CSV into this computer", type="primary"):
            try:
                result = import_notion_csv(uploaded.getvalue())
            except (ValueError, UnicodeDecodeError) as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Import failed. No partial import was saved. Details: {exc}")
            else:
                st.success(
                    f"Imported {result['posts']} posts and "
                    f"{result['snapshots']} snapshots into the local database."
                )
                st.rerun()
    st.caption(
        "Imported records are stored in the LinkedInAnalyticsPrivate folder "
        "under your Windows user profile."
    )

elif page == "Add a post":
    st.subheader("Add a post")
    with st.form("add_post_form", clear_on_submit=True):
        post_id = st.text_input("Post ID", placeholder="For example: LI-2026-003")
        publication_date = st.date_input("Publication local date", value=date.today())
        topic = st.text_input("Topic")
        post_text = st.text_area("Post text")
        notes = st.text_area("Learning notes")
        media_path = st.text_input(
            "Local media path (optional)",
            help="Keep media files in your private data folder, outside the GitHub project.",
        )
        submitted = st.form_submit_button("Save post")
    if submitted:
        if not post_id.strip():
            st.error("Enter a post ID.")
        else:
            try:
                add_post(
                    post_id,
                    publication_date.isoformat(),
                    post_text,
                    topic,
                    notes,
                    media_path,
                )
            except Exception as exc:
                st.error(f"Could not save the post: {exc}")
            else:
                st.success(f"Saved {post_id.strip()}.")
                st.rerun()

elif page == "Record a snapshot":
    st.subheader("Record a snapshot")
    if not posts:
        st.info("Import a CSV or add a post before recording its first snapshot.")
    else:
        labels = {f'{p["post_id"]} — {p["publication_local_date"]}': p["post_id"] for p in posts}
        selected_label = st.selectbox("Post", list(labels))
        selected_id = labels[selected_label]
        with st.form("snapshot_form", clear_on_submit=True):
            interval = st.selectbox(
                "Snapshot interval",
                ["Initial snapshot", "24 hours", "72 hours", "7 days", "30 days", "Other"],
            )
            collection_date = st.date_input("Collection local date", value=date.today())
            cols = st.columns(3)
            metrics = {}
            fields = [
                ("impressions", "Impressions"),
                ("reach", "Reach"),
                ("reactions", "Reactions"),
                ("comments", "Comments"),
                ("reposts", "Reposts"),
                ("saves", "Saves"),
                ("sends", "Sends"),
                ("profile_views", "Profile views"),
                ("new_followers", "New followers"),
                ("clicks", "Clicks"),
            ]
            for index, (key, label) in enumerate(fields):
                with cols[index % len(cols)]:
                    metrics[key] = st.number_input(label, min_value=0, step=1, value=0)
            snapshot_notes = st.text_area("Snapshot notes")
            submitted = st.form_submit_button("Save snapshot")
        if submitted:
            values = {
                "collection_date": collection_date.isoformat(),
                "interval": interval,
                **metrics,
                "notes": snapshot_notes,
            }
            try:
                add_snapshot(selected_id, values)
            except Exception as exc:
                st.error(f"Could not save the snapshot: {exc}")
            else:
                st.success("Snapshot saved.")
                st.rerun()

else:
    st.subheader("30-day collection schedule")
    if not posts:
        st.info("Import a CSV or add a post to see its planned 30-day collection date.")
    else:
        st.dataframe(
            [
                {
                    "Post ID": post["post_id"],
                    "Publication local date": post["publication_local_date"],
                    "30-day collection date": (
                        date.fromisoformat(post["publication_local_date"])
                        + timedelta(days=30)
                    ).isoformat(),
                }
                for post in posts
            ],
            use_container_width=True,
            hide_index=True,
        )
        st.caption("Dates are calculated as publication local date + 30 calendar days.")
