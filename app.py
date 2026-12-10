"""Local Streamlit interface for LinkedIn post and snapshot records."""
import re
from datetime import date, timedelta

import streamlit as st

from database import (
    add_post,
    add_snapshot,
    calculate_core_metrics,
    delete_post,
    import_notion_csv,
    initialize_database,
    list_posts,
    list_snapshots,
    update_post,
    update_snapshot,
)
from scheduling import missing_snapshot_schedule, snapshot_code

st.set_page_config(page_title="LinkedIn Analytics", page_icon="📊", layout="wide")
initialize_database()

st.title("LinkedIn Performance Analytics")
st.caption("Local app: records are saved in a SQLite database on this computer.")

page = st.sidebar.radio(
    "Go to",
    [
        "Overview",
        "Import CSV",
        "Add a post",
        "Record a snapshot",
        "Collection reminders",
        "30-day schedule",
    ],
)


def recommended_post_id(existing_posts):
    """Suggest the next post ID from the existing ID pattern."""
    current_year = date.today().year
    dated_ids = []
    numeric_ids = []

    for post in existing_posts:
        post_id = str(post.get("post_id", "")).strip()
        created_at = post.get("created_at", "")
        dated_match = re.fullmatch(r"(.+)-(\d{4})-(\d+)", post_id)
        if dated_match:
            dated_ids.append(
                (dated_match.group(1), int(dated_match.group(2)),
                 int(dated_match.group(3)), created_at)
            )
        else:
            numeric_match = re.fullmatch(r"(.+?)(\d+)", post_id)
            if numeric_match:
                numeric_ids.append(
                    (numeric_match.group(1), int(numeric_match.group(2)),
                     len(numeric_match.group(2)), created_at)
                )

    if dated_ids:
        prefix = max(dated_ids, key=lambda item: item[3])[0]
        next_number = max(
            (
                number for item_prefix, year, number, _ in dated_ids
                if item_prefix == prefix and year == current_year
            ),
            default=0,
        ) + 1
        return f"{prefix}-{current_year}-{next_number:03d}"

    if numeric_ids:
        prefix, _, width, _ = max(numeric_ids, key=lambda item: item[3])
        next_number = max(
            (number for item_prefix, number, _, _ in numeric_ids if item_prefix == prefix),
            default=0,
        ) + 1
        return f"{prefix}{next_number:0{width}d}"

    return f"LI-{current_year}-001"


SNAPSHOT_METRIC_SPECS = (
    ("impressions", "Impressions", "count"),
    ("reach", "Reach", "count"),
    ("reactions", "Reactions", "count"),
    ("comments", "Comments", "count"),
    ("reposts", "Reposts", "count"),
    ("saves", "Saves", "count"),
    ("sends", "Sends", "count"),
    ("profile_views", "Profile views", "count"),
    ("new_followers", "New followers", "count"),
    ("clicks", "Clicks", "count"),
    ("in_network_pct", "In-network impressions (%)", "percentage"),
    ("out_of_network_pct", "Out-of-network impressions (%)", "percentage"),
)


def core_metrics_summary(values):
    """Explain the calculated core metrics for a saved snapshot."""
    core_interactions, core_engagement_rate = calculate_core_metrics(values)
    if core_interactions is None:
        return (
            "Core metrics need reactions, comments, and reposts before they can be calculated."
        )
    if core_engagement_rate is None:
        return (
            f"Core interactions: {core_interactions}; core engagement rate needs "
            "a positive impressions value."
        )
    return (
        f"Core interactions: {core_interactions}; "
        f"core engagement rate: {core_engagement_rate:.2f}%."
    )


def render_snapshot_metrics(existing=None, widget_prefix="snapshot"):
    """Render all manually tracked metrics, leaving unavailable values blank."""
    existing = existing or {}
    columns = st.columns(3)
    metrics = {}
    for index, (key, label, kind) in enumerate(SNAPSHOT_METRIC_SPECS):
        with columns[index % len(columns)]:
            value = existing.get(key)
            widget_key = f"{widget_prefix}_{key}"
            if kind == "count":
                metrics[key] = st.number_input(
                    label,
                    min_value=0,
                    step=1,
                    value=value,
                    key=widget_key,
                )
            elif kind == "percentage":
                metrics[key] = st.number_input(
                    label,
                    min_value=0.0,
                    max_value=100.0,
                    step=0.1,
                    value=value,
                    format="%.1f",
                    key=widget_key,
                    help="Enter the percentage from LinkedIn, not a count of views.",
                )
    return metrics


posts = list_posts()

if page == "Overview":
    st.subheader("Posts")
    management_notice = st.session_state.pop("post_management_notice", None)
    if management_notice:
        st.success(management_notice)

    if not posts:
        st.info("No posts yet. Import your Notion CSV or add your first post.")
    else:
        table_column, controls_column = st.columns([3, 1])
        with table_column:
            st.dataframe(
                [
                    {
                        "Post ID": post["post_id"],
                        "Publication date": post["publication_local_date"],
                        "Topic": post["topic"],
                        "Post URL": post["post_url"],
                        "Snapshots": post["snapshot_count"],
                    }
                    for post in posts
                ],
                use_container_width=True,
                hide_index=True,
            )
        with controls_column:
            st.markdown("#### Manage a post")
            managed_post_id = st.selectbox(
                "Select post",
                [post["post_id"] for post in posts],
                key="managed_post_id",
            )
            edit_column, delete_column = st.columns(2)
            with edit_column:
                if st.button("Edit details", key="edit_selected_post"):
                    st.session_state["editing_post_id"] = managed_post_id
                    st.session_state.pop("deleting_post_id", None)
            with delete_column:
                if st.button("Delete", key="delete_selected_post"):
                    st.session_state["deleting_post_id"] = managed_post_id
                    st.session_state.pop("editing_post_id", None)

        editing_post_id = st.session_state.get("editing_post_id")
        selected_post = next(
            (post for post in posts if post["post_id"] == editing_post_id),
            None,
        )
        if selected_post:
            st.markdown(f"#### Edit {editing_post_id}")
            with st.form(f"edit_post_form_{editing_post_id}"):
                edit_post_id = st.text_input(
                    "Post ID",
                    value=selected_post["post_id"],
                    key=f"edit_post_id_{editing_post_id}",
                    max_chars=100,
                    required=True,
                )
                edit_publication_date = st.date_input(
                    "Publication local date",
                    value=date.fromisoformat(selected_post["publication_local_date"]),
                    key=f"edit_publication_date_{editing_post_id}",
                )
                edit_topic = st.text_input(
                    "Topic",
                    value=selected_post["topic"],
                    key=f"edit_topic_{editing_post_id}",
                )
                edit_post_text = st.text_area(
                    "Post text",
                    value=selected_post["post_text"],
                    key=f"edit_post_text_{editing_post_id}",
                )
                edit_notes = st.text_area(
                    "Learning notes",
                    value=selected_post["notes"],
                    key=f"edit_notes_{editing_post_id}",
                )
                edit_media_path = st.text_input(
                    "Local media path (optional)",
                    value=selected_post["media_path"],
                    key=f"edit_media_path_{editing_post_id}",
                )
                edit_post_url = st.text_input(
                    "LinkedIn post URL (optional)",
                    value=selected_post["post_url"],
                    key=f"edit_post_url_{editing_post_id}",
                )
                save_edits = st.form_submit_button("Save post details")
            if save_edits:
                try:
                    update_post(
                        editing_post_id,
                        edit_publication_date.isoformat(),
                        edit_post_text,
                        edit_topic,
                        edit_notes,
                        edit_media_path,
                        new_post_id=edit_post_id,
                        post_url=edit_post_url,
                    )
                except Exception as exc:
                    st.error(f"Could not update the post: {exc}")
                else:
                    updated_id = edit_post_id.strip()
                    if updated_id != editing_post_id:
                        st.session_state["post_management_notice"] = (
                            f"Changed post ID from {editing_post_id} to {updated_id} "
                            "and preserved its snapshots."
                        )
                        st.session_state.pop("managed_post_id", None)
                    else:
                        st.session_state["post_management_notice"] = (
                            f"Updated {editing_post_id}."
                        )
                    st.session_state.pop("editing_post_id", None)
                    st.rerun()
            if st.button("Cancel editing", key=f"cancel_edit_{editing_post_id}"):
                st.session_state.pop("editing_post_id", None)
                st.rerun()

        deleting_post_id = st.session_state.get("deleting_post_id")
        post_to_delete = next(
            (post for post in posts if post["post_id"] == deleting_post_id),
            None,
        )
        if post_to_delete:
            snapshot_count = post_to_delete["snapshot_count"]
            st.warning(
                f"Deleting {deleting_post_id} permanently removes the post and "
                f"its {snapshot_count} snapshot(s). This cannot be undone."
            )
            confirmed = st.checkbox(
                f"I understand: permanently delete {deleting_post_id}",
                key=f"confirm_delete_{deleting_post_id}",
            )
            if st.button(
                "Confirm permanent deletion",
                key=f"confirm_delete_button_{deleting_post_id}",
                disabled=not confirmed,
            ):
                try:
                    delete_post(deleting_post_id)
                except Exception as exc:
                    st.error(f"Could not delete the post: {exc}")
                else:
                    st.session_state["post_management_notice"] = (
                        f"Deleted {deleting_post_id} and its snapshots."
                    )
                    st.session_state.pop("deleting_post_id", None)
                    st.session_state.pop(
                        f"confirm_delete_{deleting_post_id}",
                        None,
                    )
                    st.rerun()

    st.subheader("Recent snapshots")
    snapshot_notice = st.session_state.pop("snapshot_management_notice", None)
    if snapshot_notice:
        st.success(snapshot_notice)
    snapshots = list_snapshots()
    if snapshots:
        snapshot_by_id = {item["snapshot_id"]: item for item in snapshots}
        st.dataframe(
            [
                {
                    "Snapshot ID": (
                        item["source_snapshot_id"]
                        or snapshot_code(item["post_id"], item["interval"])
                    ),
                    "Post ID": item["post_id"],
                    "Collected": item["collection_date"],
                    "Interval": item["interval"],
                    "Impressions": item["impressions"],
                    "In-network (%)": item["in_network_pct"],
                    "Out-of-network (%)": item["out_of_network_pct"],
                    "Reach": item["reach"],
                    "Reactions": item["reactions"],
                    "Comments": item["comments"],
                    "Reposts": item["reposts"],
                    "Saves": item["saves"],
                    "Sends": item["sends"],
                    "Profile views": item["profile_views"],
                    "New followers": item["new_followers"],
                    "Clicks": item["clicks"],
                    "Core interactions": item["core_interactions"],
                    "Core engagement rate (%)": item["core_engagement_rate"],
                    "Notes": item["notes"],
                }
                for item in snapshots
            ],
            use_container_width=True,
            hide_index=True,
        )

        st.markdown("#### Manage a snapshot")
        def snapshot_option_label(snapshot_id):
            item = snapshot_by_id[snapshot_id]
            code = item["source_snapshot_id"] or snapshot_code(
                item["post_id"], item["interval"]
            )
            return (
                f"{code} — {item['post_id']} — "
                f"{item['collection_date']} ({item['interval']})"
            )

        selected_snapshot_id = st.selectbox(
            "Select snapshot to edit",
            list(snapshot_by_id),
            format_func=snapshot_option_label,
            key="selected_snapshot_to_edit",
        )
        if st.button("Edit snapshot", key="edit_selected_snapshot"):
            st.session_state["editing_snapshot_id"] = selected_snapshot_id

        editing_snapshot_id = st.session_state.get("editing_snapshot_id")
        selected_snapshot = snapshot_by_id.get(editing_snapshot_id)
        if selected_snapshot:
            snapshot_code_label = (
                selected_snapshot["source_snapshot_id"]
                or snapshot_code(
                    selected_snapshot["post_id"],
                    selected_snapshot["interval"],
                )
            )
            st.markdown(f"#### Edit {snapshot_code_label}")
            st.caption(
                f"Post: {selected_snapshot['post_id']} · "
                f"Milestone: {selected_snapshot['interval']}"
            )
            with st.form(f"edit_snapshot_form_{editing_snapshot_id}"):
                st.caption(
                    "Core interactions = reactions + comments + reposts. "
                    "Core engagement rate = core interactions / impressions x 100. "
                    "Both are calculated when you save."
                )
                edit_collection_date = st.date_input(
                    "Actual collection date",
                    value=date.fromisoformat(
                        selected_snapshot["collection_date"]
                    ),
                    key=f"edit_collection_date_{editing_snapshot_id}",
                )
                edit_metrics = render_snapshot_metrics(
                    selected_snapshot,
                    widget_prefix=f"edit_snapshot_{editing_snapshot_id}",
                )
                edit_snapshot_notes = st.text_area(
                    "Snapshot notes",
                    value=selected_snapshot["notes"],
                    key=f"edit_snapshot_notes_{editing_snapshot_id}",
                )
                save_snapshot_edits = st.form_submit_button(
                    "Save snapshot changes"
                )
            if save_snapshot_edits:
                values = {
                    "collection_date": edit_collection_date.isoformat(),
                    **edit_metrics,
                    "notes": edit_snapshot_notes,
                }
                calculated_summary = core_metrics_summary(values)
                try:
                    update_snapshot(editing_snapshot_id, values)
                except Exception as exc:
                    st.error(f"Could not update the snapshot: {exc}")
                else:
                    st.session_state["snapshot_management_notice"] = (
                        f"Updated {snapshot_code_label}. {calculated_summary}"
                    )
                    st.session_state.pop("editing_snapshot_id", None)
                    st.rerun()
            if st.button(
                "Cancel snapshot editing",
                key=f"cancel_snapshot_edit_{editing_snapshot_id}",
            ):
                st.session_state.pop("editing_snapshot_id", None)
                st.rerun()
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
    st.caption(
        "Imported records are stored in the LinkedInAnalyticsPrivate folder "
        "under your Windows user profile."
    )

elif page == "Add a post":
    st.subheader("Add a post")
    with st.form("add_post_form", clear_on_submit=True):
        post_id = st.text_input("Post ID", placeholder="Enter a post ID")
        suggestion = recommended_post_id(posts)
        suggestion_label = (
            "Recommended Post ID based on the last recorded entry"
            if posts
            else "Recommended first Post ID"
        )
        label_column, value_column = st.columns([2, 1])
        with label_column:
            st.info(suggestion_label)
        with value_column:
            st.code(suggestion, language=None)
        publication_date = st.date_input("Publication local date", value=date.today())
        topic = st.text_input("Topic")
        post_text = st.text_area("Post text")
        notes = st.text_area("Learning notes")
        media_path = st.text_input(
            "Local media path (optional)",
            help="Keep media files in your private data folder, outside the GitHub project.",
        )
        post_url = st.text_input("LinkedIn post URL (optional)")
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
                    post_url=post_url,
                )
            except Exception as exc:
                st.error(f"Could not save the post: {exc}")
            else:
                st.success(f"Saved {post_id.strip()}.")

elif page == "Record a snapshot":
    st.subheader("Record a snapshot")
    if not posts:
        st.info("Import a CSV or add a post before recording its first snapshot.")
    else:
        pending = {}
        for post in posts:
            post_date = date.fromisoformat(post["publication_local_date"])
            saved_rows = list_snapshots(post["post_id"])
            for interval, due_date in missing_snapshot_schedule(post_date, saved_rows).items():
                code = snapshot_code(post["post_id"], interval)
                pending[code] = {
                    "post_id": post["post_id"],
                    "interval": interval,
                    "due_date": due_date,
                }

        saved_notice = st.session_state.pop("snapshot_saved_notice", None)
        if saved_notice:
            st.success(saved_notice)

        if not pending:
            st.success("All planned snapshot milestones have metrics recorded.")
        else:
            def option_label(code):
                item = pending[code]
                return (
                    f"{code} — {item['due_date'].isoformat()} "
                    f"({item['interval']})"
                )

            selected_code = st.selectbox(
                "Missing snapshot",
                list(pending),
                format_func=option_label,
            )
            selected = pending[selected_code]
            st.caption(
                f"Post: {selected['post_id']} · "
                f"Planned collection date: {selected['due_date'].isoformat()}"
            )
            with st.form("snapshot_form", clear_on_submit=True):
                st.caption(
                    "Core interactions = reactions + comments + reposts. "
                    "Core engagement rate = core interactions / impressions x 100. "
                    "Both are calculated when you save."
                )
                collection_date = st.date_input(
                    "Actual collection date",
                    value=selected["due_date"],
                    key=f"collection_date_{selected_code}",
                )
                metrics = render_snapshot_metrics(
                    widget_prefix=f"new_snapshot_{selected_code}"
                )
                snapshot_notes = st.text_area(
                    "Snapshot notes",
                    key=f"new_snapshot_notes_{selected_code}",
                )
                submitted = st.form_submit_button("Save snapshot")
            if submitted:
                if not any(value is not None for value in metrics.values()):
                    st.error("Enter at least one metric before saving this snapshot.")
                else:
                    values = {
                        "collection_date": collection_date.isoformat(),
                        "interval": selected["interval"],
                        **metrics,
                        "notes": snapshot_notes,
                    }
                    calculated_summary = core_metrics_summary(values)
                    try:
                        add_snapshot(selected["post_id"], values)
                    except Exception as exc:
                        st.error(f"Could not save the snapshot: {exc}")
                    else:
                        st.session_state["snapshot_saved_notice"] = (
                            f"Saved {selected_code} for {collection_date.isoformat()}. "
                            f"{calculated_summary}"
                        )
                        st.rerun()

elif page == "Collection reminders":
    st.subheader("Collection reminders")
    st.caption(
        "Pending milestones are calculated from each publication local date. "
        "These reminders appear while the local app is open; they are not desktop notifications."
    )
    today = date.today()
    reminders = []
    for post in posts:
        post_date = date.fromisoformat(post["publication_local_date"])
        saved_rows = list_snapshots(post["post_id"])
        for interval, due_date in missing_snapshot_schedule(post_date, saved_rows).items():
            if due_date < today:
                status = f"Overdue by {(today - due_date).days} days"
            elif due_date == today:
                status = "Due today"
            else:
                status = f"Upcoming in {(due_date - today).days} days"
            reminders.append(
                {
                    "Snapshot ID": snapshot_code(post["post_id"], interval),
                    "Post ID": post["post_id"],
                    "Milestone": interval,
                    "Collection date": due_date.isoformat(),
                    "Status": status,
                }
            )
    if reminders:
        st.dataframe(reminders, use_container_width=True, hide_index=True)
    else:
        st.success("No missing collection milestones.")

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
