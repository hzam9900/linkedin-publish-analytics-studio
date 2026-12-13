"""Local Streamlit interface for LinkedIn post and snapshot records."""
import csv
import io
import math
import re
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from database import (
    add_post,
    add_snapshot,
    calculate_core_metrics,
    database_backup_bytes,
    delete_post,
    import_analytics_csv,
    initialize_database,
    list_posts,
    list_snapshots,
    update_post,
    update_snapshot,
)
from scheduling import missing_snapshot_schedule, snapshot_code, snapshot_schedule

st.set_page_config(page_title="LinkedIn Analytics", page_icon="📊", layout="wide")
initialize_database()

st.title("LinkedIn Performance Analytics")
st.caption("Local app: records are saved in a SQLite database on this computer.")

page = st.session_state.get("app_page", "Overview")


def render_navigation_item(label):
    """Render one persistent sidebar navigation button."""
    selected = page == label
    if st.sidebar.button(
        label,
        key=f"navigation_{label}",
        type="primary" if selected else "secondary",
        use_container_width=True,
    ):
        st.session_state["app_page"] = label
        st.rerun()


with st.sidebar:
    st.markdown("#### Getting started")
    render_navigation_item("Import CSV")

    st.markdown("#### Recording and Managing Data")
    render_navigation_item("Add a post")
    render_navigation_item("Record a snapshot")
    render_navigation_item("Collection reminders")
    render_navigation_item("30-day schedule")

    st.markdown("#### Data Analysis")
    render_navigation_item("Overview")
    render_navigation_item("Performance analysis")

    st.markdown("#### Export and Backup")
    render_navigation_item("Backup & export")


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


def core_metrics_summary(values, collection_status="recorded"):
    """Explain calculated metrics or the explicit not-collected state."""
    if collection_status == "pending":
        return "Marked Not collected yet; no zeros were assumed."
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


def network_split_status(in_network_pct, out_of_network_pct):
    """Describe whether the network distribution is present and plausible."""
    if in_network_pct is None and out_of_network_pct is None:
        return "Missing"
    if in_network_pct is None or out_of_network_pct is None:
        return "Incomplete"
    if not (0 <= in_network_pct <= 100 and 0 <= out_of_network_pct <= 100):
        return "Out of range"
    total = float(in_network_pct) + float(out_of_network_pct)
    if abs(total - 100) <= 1:
        return "OK"
    return f"Check total ({total:.1f}%)"


def core_metrics_status(core_interactions, core_engagement_rate):
    if core_interactions is None:
        return "Needs reactions/comments/reposts"
    if core_engagement_rate is None:
        return "Needs impressions"
    return "OK"


def csv_bytes(records, fieldnames):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output,
        fieldnames=fieldnames,
        extrasaction="ignore",
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(records)
    return output.getvalue().encode("utf-8-sig")


def render_snapshot_metrics(existing=None, widget_prefix="snapshot"):
    """Render nullable metric inputs; blank means unknown, while 0 is explicit."""
    existing = existing or {}
    columns = st.columns(3)
    metrics = {}
    for index, (key, label, kind) in enumerate(SNAPSHOT_METRIC_SPECS):
        with columns[index % len(columns)]:
            value = existing.get(key)
            metrics[key] = st.text_input(
                label,
                value="" if value is None else str(value),
                key=f"{widget_prefix}_{key}",
                help=(
                    "Leave blank if this metric was not available. Enter 0 only "
                    "when LinkedIn reported an actual zero."
                    if kind == "count"
                    else "Enter the percentage from LinkedIn, not a count of views. "
                         "Leave blank if it was not available."
                ),
            )
    return metrics


def parse_snapshot_metrics(raw_metrics):
    """Convert nullable text inputs to database numbers without coercing blanks to 0."""
    parsed = {}
    errors = []
    for key, label, kind in SNAPSHOT_METRIC_SPECS:
        raw = str(raw_metrics.get(key, "") or "").strip().replace(",", "")
        if not raw:
            parsed[key] = None
            continue
        if kind == "percentage":
            raw = raw.removesuffix("%").strip()
        try:
            number = float(raw) if kind == "percentage" else int(raw)
        except ValueError:
            errors.append(f"{label} must be a number.")
            continue
        if not math.isfinite(number):
            errors.append(f"{label} must be a finite number.")
        elif number < 0:
            errors.append(f"{label} cannot be negative.")
        elif kind == "percentage" and number > 100:
            errors.append(f"{label} must be between 0 and 100.")
        else:
            parsed[key] = number
    if errors:
        raise ValueError(" ".join(errors))
    for key, _, kind in SNAPSHOT_METRIC_SPECS:
        if key not in parsed:
            parsed[key] = None
    return parsed


def snapshot_is_pending(item):
    return item.get("collection_status", "recorded") == "pending"


def snapshot_has_metrics(item):
    return any(item.get(key) is not None for key, _, _ in SNAPSHOT_METRIC_SPECS)


def snapshot_is_planned(item):
    return (
        item.get("collection_status", "recorded") == "planned"
        and not snapshot_has_metrics(item)
    )


def snapshot_is_upcoming(item, today=None):
    """An empty milestone is upcoming through its planned collection date."""
    if snapshot_is_pending(item) or snapshot_has_metrics(item):
        return False
    publication_date = date.fromisoformat(item["publication_local_date"])
    due_date = snapshot_schedule(publication_date).get(item["interval"])
    return due_date is not None and due_date >= (today or date.today())


def snapshot_collection_label(item):
    if snapshot_is_pending(item):
        return "Not collected yet"
    if snapshot_is_upcoming(item):
        return "Upcoming"
    if snapshot_is_planned(item):
        return "Awaiting collection"
    return "Recorded"


def snapshot_check_label(item, recorded_label):
    if snapshot_is_pending(item):
        return "Not collected yet"
    if snapshot_is_upcoming(item):
        return "Upcoming"
    if snapshot_is_planned(item):
        return "Awaiting collection"
    return recorded_label


posts = list_posts()
posts_by_id = {post["post_id"]: post for post in posts}

if page == "Overview":
    st.subheader("Posts")
    management_notice = st.session_state.pop("post_management_notice", None)
    if management_notice:
        st.success(management_notice)

    if not posts:
        st.info(
            "No posts yet. Choose **Add a post** to start fresh, or **Import CSV** "
            "to bring in existing records."
        )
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
                        "Metrics captured": (
                            f"{post['recorded_snapshot_count']} / "
                            f"{post['scheduled_milestone_count']}"
                        ),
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
                f"its {snapshot_count} snapshot row(s), including scheduled "
                "placeholders. This cannot be undone."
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
                    "Collection status": snapshot_collection_label(item),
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
                    "Core metrics check": snapshot_check_label(
                        item,
                        core_metrics_status(
                            item["core_interactions"], item["core_engagement_rate"]
                        ),
                    ),
                    "Notes": item["notes"],
                    "Network split check": snapshot_check_label(
                        item,
                        network_split_status(
                            item["in_network_pct"], item["out_of_network_pct"]
                        ),
                    ),
                }
                for item in snapshots
            ],
            use_container_width=True,
            hide_index=True,
        )

        quality_issues = [
            item for item in snapshots
            if not snapshot_is_pending(item)
            and not snapshot_is_planned(item)
            and not snapshot_is_upcoming(item)
            and (
                network_split_status(
                    item["in_network_pct"], item["out_of_network_pct"]
                ) != "OK"
                or core_metrics_status(
                    item["core_interactions"], item["core_engagement_rate"]
                ) != "OK"
            )
        ]
        pending_snapshots = [item for item in snapshots if snapshot_is_pending(item)]
        upcoming_snapshots = [item for item in snapshots if snapshot_is_upcoming(item)]
        awaiting_snapshots = [
            item for item in snapshots
            if snapshot_is_planned(item) and not snapshot_is_upcoming(item)
        ]
        if pending_snapshots:
            st.info(
                "Scheduled posts may go live while you’re offline, so a snapshot "
                "can be missed. Add the analytics later if they become available."
            )
        if upcoming_snapshots:
            st.info(
                f"{len(upcoming_snapshots)} scheduled snapshot(s) are Upcoming "
                "or due today; data checks begin after the planned collection date."
            )
        if awaiting_snapshots:
            st.info(
                f"{len(awaiting_snapshots)} planned snapshot(s) are awaiting "
                "collection. Enter the analytics when available, or mark the "
                "milestone Not collected yet if it was missed."
            )
        if quality_issues:
            st.warning(
                f"{len(quality_issues)} snapshot(s) need a data-quality review. "
                "Missing values are left blank, not treated as zero."
            )
            with st.expander("Review flagged snapshots"):
                st.dataframe(
                    [
                        {
                            "Snapshot ID": item["source_snapshot_id"]
                            or snapshot_code(item["post_id"], item["interval"]),
                            "Post ID": item["post_id"],
                            "Interval": item["interval"],
                            "Network split": network_split_status(
                                item["in_network_pct"], item["out_of_network_pct"]
                            ),
                            "Core metrics": core_metrics_status(
                                item["core_interactions"],
                                item["core_engagement_rate"],
                            ),
                        }
                        for item in quality_issues
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
        elif not pending_snapshots and not upcoming_snapshots:
            st.caption(
                "Data checks passed: network percentages are complete and total "
                "approximately 100%; core metrics are calculated."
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
            edit_status = st.radio(
                "Collection status",
                ["recorded", "pending"],
                index=1 if snapshot_is_pending(selected_snapshot) else 0,
                format_func=lambda value: (
                    "Recorded" if value == "recorded" else "Not collected yet"
                ),
                horizontal=True,
                key=f"edit_collection_status_{editing_snapshot_id}",
                help=(
                    "Choose Not collected yet when you could not check or LinkedIn "
                    "had not made the analytics available."
                ),
            )
            if edit_status == "pending":
                st.info(
                    "Saving this status clears metric values, records them as unknown "
                    "(not zero), and excludes the snapshot from data-quality warnings."
                )
            with st.form(f"edit_snapshot_form_{editing_snapshot_id}"):
                st.caption(
                    "Core interactions = reactions + comments + reposts. "
                    "Core engagement rate = core interactions / impressions x 100. "
                    "Both are calculated when you save a Recorded snapshot."
                )
                edit_collection_date = st.date_input(
                    "Actual collection date",
                    value=date.fromisoformat(
                        selected_snapshot["collection_date"]
                    ),
                    key=f"edit_collection_date_{editing_snapshot_id}",
                )
                if edit_status == "recorded":
                    edit_raw_metrics = render_snapshot_metrics(
                        selected_snapshot,
                        widget_prefix=f"edit_snapshot_{editing_snapshot_id}",
                    )
                else:
                    edit_raw_metrics = {key: "" for key, _, _ in SNAPSHOT_METRIC_SPECS}
                edit_snapshot_notes = st.text_area(
                    "Snapshot notes",
                    value=selected_snapshot["notes"],
                    key=f"edit_snapshot_notes_{editing_snapshot_id}",
                )
                save_snapshot_edits = st.form_submit_button(
                    "Save snapshot changes"
                )
            if save_snapshot_edits:
                try:
                    edit_metrics = (
                        parse_snapshot_metrics(edit_raw_metrics)
                        if edit_status == "recorded"
                        else {key: None for key, _, _ in SNAPSHOT_METRIC_SPECS}
                    )
                    if edit_status == "recorded" and not any(
                        value is not None for value in edit_metrics.values()
                    ):
                        raise ValueError(
                            "Enter at least one metric or mark this snapshot "
                            "Not collected yet."
                        )
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    values = {
                        "collection_date": edit_collection_date.isoformat(),
                        **edit_metrics,
                        "collection_status": edit_status,
                        "notes": edit_snapshot_notes,
                    }
                    calculated_summary = core_metrics_summary(values, edit_status)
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
    st.subheader("Import your analytics CSV")
    st.write(
        "Choose one prepared CSV containing post and snapshot rows in the format "
        "described in the CSV import guide. The import runs locally and saves "
        "records to your private SQLite database."
    )
    st.info(
        "Select one prepared CSV. If you exported data from another app, first "
        "reshape it to the headers in the CSV import guide; unrelated alternate "
        "export files are not supported."
    )
    uploaded = st.file_uploader(
        "Choose the LinkedIn analytics CSV",
        type=["csv"],
        help="The CSV is processed by this app on your computer; it is not sent to GitHub.",
    )
    if uploaded is not None:
        st.caption(f"Selected: {uploaded.name} ({uploaded.size:,} bytes)")
        st.warning(
            "Rows with matching snapshot IDs are updated; other local records are "
            "kept. Missing standard milestones are created automatically."
        )
        if st.button("Import CSV into this computer", type="primary"):
            try:
                result = import_analytics_csv(uploaded.getvalue())
            except (ValueError, UnicodeDecodeError) as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Import failed. No partial import was saved. Details: {exc}")
            else:
                st.success(
                    f"Processed {result['posts']} post record(s) and "
                    f"{result['snapshots']} CSV snapshot row(s). Missing standard "
                    "milestones were scheduled automatically."
                )
    st.caption(
        "Imported records are saved in the local SQLite database outside the project folder."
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
            st.success(
                "All planned milestones have a recorded or explicitly "
                "Not collected yet capture."
            )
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
            collection_status = st.radio(
                "Collection status",
                ["recorded", "pending"],
                format_func=lambda value: (
                    "Recorded" if value == "recorded" else "Not collected yet"
                ),
                horizontal=True,
                key=f"new_collection_status_{selected_code}",
                help=(
                    "Use Not collected yet if you are unavailable or LinkedIn has "
                    "not made the analytics available."
                ),
            )
            if collection_status == "pending":
                st.info(
                    "This saves the milestone without metric values. It will not "
                    "be treated as zero or flagged, and you can edit it later."
                )
            with st.form("snapshot_form", clear_on_submit=True):
                st.caption(
                    "Core interactions = reactions + comments + reposts. "
                    "Core engagement rate = core interactions / impressions x 100. "
                    "Both are calculated when you save a Recorded snapshot."
                )
                collection_date = st.date_input(
                    "Actual collection date",
                    value=selected["due_date"],
                    key=f"collection_date_{selected_code}",
                )
                if collection_status == "recorded":
                    raw_metrics = render_snapshot_metrics(
                        widget_prefix=f"new_snapshot_{selected_code}"
                    )
                else:
                    raw_metrics = {key: "" for key, _, _ in SNAPSHOT_METRIC_SPECS}
                snapshot_notes = st.text_area(
                    "Snapshot notes",
                    key=f"new_snapshot_notes_{selected_code}",
                )
                submitted = st.form_submit_button("Save snapshot")
            if submitted:
                try:
                    metrics = (
                        parse_snapshot_metrics(raw_metrics)
                        if collection_status == "recorded"
                        else {key: None for key, _, _ in SNAPSHOT_METRIC_SPECS}
                    )
                    if collection_status == "recorded" and not any(
                        value is not None for value in metrics.values()
                    ):
                        raise ValueError(
                            "Enter at least one metric or mark this snapshot "
                            "Not collected yet."
                        )
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    values = {
                        "collection_date": collection_date.isoformat(),
                        "interval": selected["interval"],
                        **metrics,
                        "collection_status": collection_status,
                        "notes": snapshot_notes,
                    }
                    calculated_summary = core_metrics_summary(
                        values, collection_status
                    )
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

elif page == "Performance analysis":
    st.subheader("Compare post performance")
    analysis_snapshots = list_snapshots()
    posts_by_id = {post["post_id"]: post for post in posts}
    if not analysis_snapshots:
        st.info("Record or import snapshots before comparing performance.")
    else:
        milestone_order = {
            "Initial snapshot": 0,
            "24 hours": 1,
            "72 hours": 2,
            "7 days": 3,
            "30 days": 4,
        }
        available_intervals = sorted(
            {item["interval"] for item in analysis_snapshots},
            key=lambda value: milestone_order.get(value, 99),
        )
        metric_labels = {
            "Impressions": "impressions",
            "Reach": "reach",
            "Reactions": "reactions",
            "Comments": "comments",
            "Reposts": "reposts",
            "Saves": "saves",
            "Sends": "sends",
            "Profile views": "profile_views",
            "New followers": "new_followers",
            "Clicks": "clicks",
            "In-network impressions (%)": "in_network_pct",
            "Out-of-network impressions (%)": "out_of_network_pct",
            "Core interactions": "core_interactions",
            "Core engagement rate (%)": "core_engagement_rate",
        }
        publication_dates = [
            date.fromisoformat(post["publication_local_date"])
            for post in posts
            if post["post_id"] in {item["post_id"] for item in analysis_snapshots}
        ]
        topics = sorted(
            {
                post["topic"].strip() or "Uncategorized"
                for post in posts
                if post["post_id"] in {item["post_id"] for item in analysis_snapshots}
            }
        )
        post_ids = sorted(
            {item["post_id"] for item in analysis_snapshots}
        )

        interval_column, metric_column = st.columns(2)
        selected_interval = interval_column.selectbox(
            "Compare at the same snapshot milestone",
            available_intervals,
        )
        selected_metric_label = metric_column.selectbox(
            "Metric to compare",
            list(metric_labels),
            index=list(metric_labels).index("Core engagement rate (%)"),
        )

        topic_column, post_column = st.columns(2)
        selected_topics = topic_column.multiselect(
            "Topics",
            topics,
            default=topics,
            help="Leave all topics selected to compare every topic.",
        )
        selected_post_ids = post_column.multiselect(
            "Posts",
            post_ids,
            default=post_ids,
        )

        start_column, end_column = st.columns(2)
        min_publication_date = min(publication_dates)
        max_publication_date = max(publication_dates)
        start_date = start_column.date_input(
            "Publication date from",
            value=min_publication_date,
            min_value=min_publication_date,
            max_value=max_publication_date,
        )
        end_date = end_column.date_input(
            "Publication date through",
            value=max_publication_date,
            min_value=min_publication_date,
            max_value=max_publication_date,
        )

        if start_date > end_date:
            st.error("The start date must be on or before the end date.")
        else:
            metric_key = metric_labels[selected_metric_label]
            chart_rows = []
            for item in analysis_snapshots:
                post = posts_by_id.get(item["post_id"])
                if post is None:
                    continue
                publication_date = date.fromisoformat(
                    post["publication_local_date"]
                )
                topic = post["topic"].strip() or "Uncategorized"
                value = item.get(metric_key)
                if (
                    item["interval"] == selected_interval
                    and start_date <= publication_date <= end_date
                    and topic in selected_topics
                    and item["post_id"] in selected_post_ids
                    and value is not None
                ):
                    chart_rows.append(
                        {
                            "Post ID": item["post_id"],
                            "Topic": topic,
                            "Publication date": publication_date.isoformat(),
                            "Metric value": value,
                            "Collected": item["collection_date"],
                        }
                    )

            if not chart_rows:
                st.info(
                    "No recorded values match these filters. Missing metrics "
                    "are excluded rather than plotted as zero."
                )
            else:
                chart_data = pd.DataFrame(chart_rows).sort_values(
                    "Metric value",
                    ascending=False,
                )
                count_column, median_column, highest_column = st.columns(3)
                count_column.metric("Posts compared", chart_data["Post ID"].nunique())
                median_column.metric(
                    "Median",
                    f"{chart_data['Metric value'].median():,.2f}",
                )
                highest_column.metric(
                    "Highest",
                    f"{chart_data['Metric value'].max():,.2f}",
                )
                st.bar_chart(
                    chart_data.set_index("Post ID")["Metric value"]
                )
                st.dataframe(
                    chart_data,
                    use_container_width=True,
                    hide_index=True,
                )
                st.caption(
                    f"Showing {selected_metric_label.lower()} for "
                    f"{selected_interval.lower()}. The date filter uses each "
                    "post's publication date."
                )

elif page == "Backup & export":
    st.subheader("Back up and export your local records")
    st.warning(
        "These files contain private post text, performance metrics, notes, URLs, "
        "and local media paths. Keep them private and do not upload them to the "
        "public GitHub repository."
    )

    post_export_fields = (
        "post_id",
        "publication_local_date",
        "topic",
        "post_text",
        "notes",
        "media_path",
        "post_url",
        "created_at",
    )
    post_export_rows = [
        {field: post.get(field, "") for field in post_export_fields}
        for post in posts
    ]

    snapshot_export_fields = (
        "snapshot_id",
        "post_id",
        "publication_local_date",
        "collection_date",
        "interval",
        "collection_status",
        "post_url",
        "impressions",
        "in_network_pct",
        "out_of_network_pct",
        "reach",
        "reactions",
        "comments",
        "reposts",
        "saves",
        "sends",
        "prof_views",
        "new_follow",
        "clicks",
        "core_interactions",
        "core_engagement_rate",
        "notes",
        "Post Content (Text)",
    )
    snapshot_export_rows = []
    for item in list_snapshots():
        post = posts_by_id.get(item["post_id"], {})
        snapshot_export_rows.append(
            {
                "snapshot_id": (
                    item["source_snapshot_id"]
                    or snapshot_code(item["post_id"], item["interval"])
                ),
                "post_id": item["post_id"],
                "publication_local_date": post.get("publication_local_date", ""),
                "collection_date": item["collection_date"],
                "interval": item["interval"],
                "collection_status": item.get("collection_status", "recorded"),
                "post_url": post.get("post_url", ""),
                "impressions": item["impressions"],
                "in_network_pct": item["in_network_pct"],
                "out_of_network_pct": item["out_of_network_pct"],
                "reach": item["reach"],
                "reactions": item["reactions"],
                "comments": item["comments"],
                "reposts": item["reposts"],
                "saves": item["saves"],
                "sends": item["sends"],
                "prof_views": item["profile_views"],
                "new_follow": item["new_followers"],
                "clicks": item["clicks"],
                "core_interactions": item["core_interactions"],
                "core_engagement_rate": item["core_engagement_rate"],
                "notes": item["notes"],
                "Post Content (Text)": (
                    post.get("post_text", "")
                    if item["interval"].lower().startswith("initial")
                    else ""
                ),
            }
        )

    sqlite_backup = database_backup_bytes()
    sqlite_column, csv_column = st.columns(2)
    with sqlite_column:
        st.download_button(
            "Download complete SQLite backup",
            data=sqlite_backup,
            file_name=f"LinkedInAnalyticsBackup_{date.today().isoformat()}.db",
            mime="application/vnd.sqlite3",
            help="A full copy of the local database; use this to restore all records.",
        )
    with csv_column:
        st.download_button(
            "Download snapshot CSV",
            data=csv_bytes(snapshot_export_rows, snapshot_export_fields),
            file_name=f"LinkedInAnalyticsSnapshots_{date.today().isoformat()}.csv",
            mime="text/csv",
        )
        st.download_button(
            "Download posts CSV",
            data=csv_bytes(post_export_rows, post_export_fields),
            file_name=f"LinkedInAnalyticsPosts_{date.today().isoformat()}.csv",
            mime="text/csv",
        )

    st.caption(
        "For a complete restore, stop the app and replace its local analytics.db "
        "with the downloaded SQLite backup. The two CSVs are convenient for review "
        "or spreadsheet analysis."
    )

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
