"""SQLite storage for local LinkedIn post and snapshot records."""
from __future__ import annotations

import csv
import io
import math
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator

from scheduling import (
    SNAPSHOT_INTERVAL_DAYS,
    SNAPSHOT_METRIC_FIELDS,
    snapshot_code,
    snapshot_schedule,
)

DEFAULT_DB_PATH = Path.home() / "LinkedInAnalyticsPrivate" / "analytics.db"


def database_path() -> Path:
    configured = os.environ.get("LINKEDIN_ANALYTICS_DB")
    return Path(configured).expanduser() if configured else DEFAULT_DB_PATH


def database_backup_bytes() -> bytes:
    """Create a consistent, portable SQLite backup without changing the live DB."""
    source_path = database_path()
    if not source_path.is_file():
        raise FileNotFoundError(f"No local database found at {source_path}.")

    with tempfile.TemporaryDirectory(prefix="linkedin-analytics-backup-") as temp_dir:
        backup_path = Path(temp_dir) / "analytics.db"
        source = sqlite3.connect(source_path)
        destination = sqlite3.connect(backup_path)
        try:
            source.backup(destination)
        finally:
            destination.close()
            source.close()
        return backup_path.read_bytes()


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def _ensure_column(connection: sqlite3.Connection, table: str, name: str, sql_type: str) -> None:
    existing = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
    if name not in existing:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}")


def initialize_database() -> None:
    with connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS posts (
                post_id TEXT PRIMARY KEY,
                publication_local_date TEXT NOT NULL,
                post_text TEXT NOT NULL DEFAULT '',
                topic TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                media_path TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS snapshots (
                snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id TEXT NOT NULL REFERENCES posts(post_id) ON DELETE CASCADE,
                collection_date TEXT NOT NULL,
                interval TEXT NOT NULL,
                impressions INTEGER,
                reach INTEGER,
                reactions INTEGER,
                comments INTEGER,
                reposts INTEGER,
                saves INTEGER,
                sends INTEGER,
                profile_views INTEGER,
                new_followers INTEGER,
                clicks INTEGER,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_snapshots_post_date
                ON snapshots(post_id, collection_date);
            """
        )
        _ensure_column(connection, "posts", "post_url", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(connection, "snapshots", "in_network_pct", "REAL")
        _ensure_column(connection, "snapshots", "out_of_network_pct", "REAL")
        _ensure_column(connection, "snapshots", "core_interactions", "INTEGER")
        _ensure_column(connection, "snapshots", "core_engagement_rate", "REAL")
        _ensure_column(connection, "snapshots", "source_snapshot_id", "TEXT")
        _ensure_column(
            connection, "snapshots", "collection_status",
            "TEXT NOT NULL DEFAULT 'recorded'"
        )
        connection.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_snapshots_source_id "
            "ON snapshots(source_snapshot_id) WHERE source_snapshot_id IS NOT NULL"
        )
        for post in connection.execute(
            "SELECT post_id, publication_local_date FROM posts"
        ).fetchall():
            _ensure_post_snapshot_schedule(
                connection, post["post_id"], post["publication_local_date"]
            )


def _ensure_post_snapshot_schedule(
    connection: sqlite3.Connection,
    post_id: str,
    publication_local_date: str,
) -> None:
    """Create or refresh empty planned rows for each standard milestone."""
    schedule = snapshot_schedule(date.fromisoformat(publication_local_date))
    metric_columns = ", ".join(SNAPSHOT_METRIC_FIELDS)
    for interval, due_date in schedule.items():
        rows = connection.execute(
            f"""
            SELECT snapshot_id, collection_status, source_snapshot_id,
                   {metric_columns}
            FROM snapshots
            WHERE post_id = ? AND interval = ?
            ORDER BY snapshot_id
            """,
            (post_id, interval),
        ).fetchall()

        if any(
            row["collection_status"] == "pending"
            or any(row[field] is not None for field in SNAPSHOT_METRIC_FIELDS)
            for row in rows
        ):
            continue

        source_id = snapshot_code(post_id, interval)
        if rows:
            # Empty legacy/imported rows are scheduled placeholders. Keep their
            # notes and external IDs, but align the date with the post schedule.
            connection.execute(
                """
                UPDATE snapshots
                SET collection_date = ?,
                    collection_status = 'planned',
                    source_snapshot_id = COALESCE(source_snapshot_id, ?)
                WHERE snapshot_id = ?
                """,
                (due_date.isoformat(), source_id, rows[0]["snapshot_id"]),
            )
        else:
            connection.execute(
                """
                INSERT INTO snapshots
                    (post_id, collection_date, interval, collection_status,
                     source_snapshot_id)
                VALUES (?, ?, ?, 'planned', ?)
                """,
                (post_id, due_date.isoformat(), interval, source_id),
            )


def _parse_date(value: str) -> str:
    value = (value or "").strip()
    if not value:
        raise ValueError("A row is missing its collection date.")
    for fmt in ("%Y-%m-%d", "%B %d, %Y", "%b %d, %Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"Unrecognized date: {value}")


def _number(
    value: str,
    *,
    percent: bool = False,
    maximum: float | None = None,
) -> float | int | None:
    """Parse a CSV metric without silently truncating counts or accepting infinity."""
    value = (value or "").strip().replace(",", "")
    if not value:
        return None
    value = value.removesuffix("%").strip()
    try:
        number = float(value)
    except ValueError as exc:
        raise ValueError(f"Unrecognized numeric value: {value}") from exc
    if not math.isfinite(number):
        raise ValueError(f"Numeric values must be finite: {value}")
    if number < 0:
        raise ValueError(f"Numeric values cannot be negative: {value}")
    if maximum is not None and number > maximum:
        raise ValueError(f"Value must be no greater than {maximum}: {value}")
    if percent:
        return number
    if not number.is_integer():
        raise ValueError(f"Counts must be whole numbers: {value}")
    return int(number)


def import_analytics_csv(file_bytes: bytes) -> dict[str, int]:
    """Import one prepared analytics CSV; repeated imports update matching rows."""
    try:
        text = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Please choose a UTF-8 analytics CSV.") from exc
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("The selected file has no CSV header row.")
    headers = {header.strip() for header in reader.fieldnames if header}
    required = {"snapshot_id", "post_id", "collection_date", "interval"}
    if not required.issubset(headers):
        raise ValueError(
            "This file does not match the prepared analytics format. "
            "Required headers: snapshot_id, post_id, collection_date, and interval."
        )

    raw_metric_fields = (
        "impressions", "reach", "reactions", "comments", "reposts", "saves",
        "sends", "profile_views", "new_followers", "clicks",
        "in_network_pct", "out_of_network_pct",
    )
    rows: list[dict[str, Any]] = []
    post_info: dict[str, dict[str, str]] = {}
    seen_snapshot_ids: set[str] = set()
    seen_milestones: set[tuple[str, str]] = set()

    for raw in reader:
        row = {
            str(key).strip(): (value or "").strip()
            for key, value in raw.items()
            if key
        }
        snapshot_id, post_id = row.get("snapshot_id", ""), row.get("post_id", "")
        if not snapshot_id or not post_id:
            continue
        if snapshot_id in seen_snapshot_ids:
            raise ValueError(f"Snapshot ID {snapshot_id} appears more than once in this CSV.")
        seen_snapshot_ids.add(snapshot_id)

        collection_date = _parse_date(row.get("collection_date", ""))
        interval = row.get("interval", "")
        if interval not in SNAPSHOT_INTERVAL_DAYS:
            allowed = ", ".join(SNAPSHOT_INTERVAL_DAYS)
            raise ValueError(
                f"Snapshot {snapshot_id} has an unknown interval. "
                f"Use one of: {allowed}."
            )
        milestone_key = (post_id, interval)
        if milestone_key in seen_milestones:
            raise ValueError(
                f"Post {post_id} has more than one {interval} row in this CSV."
            )
        seen_milestones.add(milestone_key)

        supplied_publication_date = (
            _parse_date(row["publication_local_date"])
            if row.get("publication_local_date")
            else ""
        )
        post = post_info.setdefault(
            post_id,
            {
                "publication_local_date": "",
                "post_text": "",
                "post_url": "",
            },
        )
        if supplied_publication_date:
            existing_date = post["publication_local_date"]
            if existing_date and existing_date != supplied_publication_date:
                raise ValueError(
                    f"Post {post_id} has conflicting publication_local_date values."
                )
            post["publication_local_date"] = supplied_publication_date

        if interval == "Initial snapshot":
            existing_date = post["publication_local_date"]
            if existing_date and existing_date != collection_date:
                raise ValueError(
                    f"Post {post_id}: the Initial snapshot date must match "
                    "publication_local_date."
                )
            post["publication_local_date"] = collection_date

        status = row.get("collection_status", "").lower() or "recorded"
        if status not in {"planned", "recorded", "pending"}:
            raise ValueError(
                f"Snapshot {snapshot_id} has an invalid collection_status. "
                "Use planned, recorded, or pending."
            )

        metrics = {
            "impressions": _number(row.get("impressions", "")),
            "reach": _number(row.get("reach", "")),
            "reactions": _number(row.get("reactions", "")),
            "comments": _number(row.get("comments", "")),
            "reposts": _number(row.get("reposts", "")),
            "saves": _number(row.get("saves", "")),
            "sends": _number(row.get("sends", "")),
            "profile_views": _number(row.get("prof_views", "")),
            "new_followers": _number(row.get("new_follow", "")),
            "clicks": _number(row.get("clicks", "")),
            "in_network_pct": _number(
                row.get("in_network_pct", ""), percent=True, maximum=100
            ),
            "out_of_network_pct": _number(
                row.get("out_of_network_pct", ""), percent=True, maximum=100
            ),
        }
        supplied_core_interactions = _number(row.get("core_interactions", ""))
        supplied_core_rate = _number(
            row.get("core_engagement_rate", ""), percent=True
        )
        if status in {"planned", "pending"} and (
            any(metrics[field] is not None for field in raw_metric_fields)
            or supplied_core_interactions is not None
            or supplied_core_rate is not None
        ):
            raise ValueError(
                f"Snapshot {snapshot_id} is marked {status} but contains metric values. "
                "Clear the metrics or mark the row recorded."
            )

        content = row.get("Post Content (Text)", "")
        if content and not post["post_text"]:
            post["post_text"] = content
        post["post_url"] = row.get("post_url", "") or post["post_url"]

        rows.append(
            {
                "source_snapshot_id": snapshot_id,
                "post_id": post_id,
                "collection_date": collection_date,
                "interval": interval,
                **metrics,
                "core_interactions": supplied_core_interactions,
                "core_engagement_rate": supplied_core_rate,
                "collection_status": status,
                "notes": row.get("notes", ""),
            }
        )

    if not rows:
        raise ValueError("No snapshot rows with both snapshot_id and post_id were found.")

    for post_id, post in post_info.items():
        if not post["publication_local_date"]:
            raise ValueError(
                f"Post {post_id} has no publication date. Include an Initial snapshot "
                "row or a publication_local_date column."
            )

    # Recalculate derived metrics from raw values so all entry paths use one rule.
    for row in rows:
        if row["collection_status"] in {"planned", "pending"}:
            row["core_interactions"] = None
            row["core_engagement_rate"] = None
        else:
            row["core_interactions"], row["core_engagement_rate"] = (
                calculate_core_metrics(row)
            )

    with connect() as connection:
        for post_id, post in post_info.items():
            connection.execute(
                """
                INSERT INTO posts
                    (post_id, publication_local_date, post_text, post_url)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(post_id) DO UPDATE SET
                    publication_local_date = excluded.publication_local_date,
                    post_text = CASE WHEN excluded.post_text <> ''
                        THEN excluded.post_text ELSE posts.post_text END,
                    post_url = CASE WHEN excluded.post_url <> ''
                        THEN excluded.post_url ELSE posts.post_url END
                """,
                (
                    post_id,
                    post["publication_local_date"],
                    post["post_text"],
                    post["post_url"],
                ),
            )
        for row in rows:
            fields = tuple(row)
            columns = ", ".join(fields)
            placeholders = ", ".join("?" for _ in fields)
            updates = ", ".join(
                f"{field}=excluded.{field}"
                for field in fields
                if field != "source_snapshot_id"
            )
            connection.execute(
                f"""
                INSERT INTO snapshots ({columns}) VALUES ({placeholders})
                ON CONFLICT(source_snapshot_id)
                WHERE source_snapshot_id IS NOT NULL
                DO UPDATE SET {updates}
                """,
                tuple(row[field] for field in fields),
            )
        for post_id, post in post_info.items():
            _ensure_post_snapshot_schedule(
                connection, post_id, post["publication_local_date"]
            )
    return {"posts": len(post_info), "snapshots": len(rows)}


def list_posts() -> list[dict[str, Any]]:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT p.*,
                   (SELECT COUNT(*) FROM snapshots s WHERE s.post_id = p.post_id)
                       AS snapshot_count,
                   (SELECT COUNT(DISTINCT s.interval)
                    FROM snapshots s
                    WHERE s.post_id = p.post_id
                      AND s.interval IN (
                          'Initial snapshot', '24 hours', '72 hours', '7 days', '30 days'
                      )
                      AND s.collection_status = 'recorded'
                      AND (
                          s.impressions IS NOT NULL OR s.reach IS NOT NULL
                          OR s.reactions IS NOT NULL OR s.comments IS NOT NULL
                          OR s.reposts IS NOT NULL OR s.saves IS NOT NULL
                          OR s.sends IS NOT NULL OR s.profile_views IS NOT NULL
                          OR s.new_followers IS NOT NULL OR s.clicks IS NOT NULL
                          OR s.in_network_pct IS NOT NULL
                          OR s.out_of_network_pct IS NOT NULL
                      )) AS recorded_snapshot_count,
                   (SELECT COUNT(DISTINCT s.interval)
                    FROM snapshots s
                    WHERE s.post_id = p.post_id
                      AND s.interval IN (
                          'Initial snapshot', '24 hours', '72 hours', '7 days', '30 days'
                      )) AS scheduled_milestone_count
            FROM posts p
            ORDER BY p.publication_local_date DESC, p.post_id
            """
        ).fetchall()
    return [dict(row) for row in rows]


def add_post(
    post_id: str,
    publication_local_date: str,
    post_text: str = "",
    topic: str = "",
    notes: str = "",
    media_path: str = "",
    post_url: str = "",
) -> None:
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO posts
                (post_id, publication_local_date, post_text, topic, notes, media_path, post_url)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                post_id.strip(),
                publication_local_date,
                post_text,
                topic,
                notes,
                media_path,
                post_url,
            ),
        )
        _ensure_post_snapshot_schedule(
            connection, post_id.strip(), publication_local_date
        )



def update_post(
    post_id: str,
    publication_local_date: str,
    post_text: str = "",
    topic: str = "",
    notes: str = "",
    media_path: str = "",
    new_post_id: str | None = None,
    post_url: str = "",
) -> None:
    """Update a post, optionally changing its ID while preserving snapshots."""
    old_id = post_id.strip()
    target_id = (new_post_id if new_post_id is not None else post_id).strip()
    if not target_id:
        raise ValueError("A post ID is required.")

    with connect() as connection:
        if target_id != old_id:
            duplicate = connection.execute(
                "SELECT 1 FROM posts WHERE post_id = ?",
                (target_id,),
            ).fetchone()
            if duplicate:
                raise ValueError(f"A post with ID {target_id} already exists.")
            # Defer FK checks until both the parent ID and snapshot references
            # have been changed within this transaction.
            connection.execute("PRAGMA defer_foreign_keys = ON")

        result = connection.execute(
            """
            UPDATE posts
            SET post_id = ?, publication_local_date = ?, post_text = ?,
                topic = ?, notes = ?, media_path = ?, post_url = ?
            WHERE post_id = ?
            """,
            (
                target_id,
                publication_local_date,
                post_text,
                topic,
                notes,
                media_path,
                post_url,
                old_id,
            ),
        )
        if result.rowcount == 0:
            raise ValueError(f"No post found with ID {old_id}.")

        if target_id != old_id:
            snapshots = connection.execute(
                """
                SELECT snapshot_id, source_snapshot_id
                FROM snapshots
                WHERE post_id = ?
                """,
                (old_id,),
            ).fetchall()
            connection.execute(
                "UPDATE snapshots SET post_id = ? WHERE post_id = ?",
                (target_id, old_id),
            )
            for snapshot in snapshots:
                source_id = snapshot["source_snapshot_id"]
                if source_id and source_id.startswith(f"{old_id}-S"):
                    connection.execute(
                        "UPDATE snapshots SET source_snapshot_id = ? "
                        "WHERE snapshot_id = ?",
                        (
                            f"{target_id}{source_id[len(old_id):]}",
                            snapshot["snapshot_id"],
                        ),
                    )
        _ensure_post_snapshot_schedule(
            connection, target_id, publication_local_date
        )


def delete_post(post_id: str) -> None:
    """Delete a post and its snapshots using the configured foreign-key cascade."""
    with connect() as connection:
        result = connection.execute(
            "DELETE FROM posts WHERE post_id = ?",
            (post_id.strip(),),
        )
        if result.rowcount == 0:
            raise ValueError(f"No post found with ID {post_id.strip()}.")


def calculate_core_metrics(
    values: dict[str, Any],
) -> tuple[int | None, float | None]:
    """Calculate core interactions and their rate from a snapshot's raw metrics.

    Core interactions are reactions + comments + reposts. The rate is those
    interactions divided by impressions, expressed as a percentage.
    """
    interaction_fields = ("reactions", "comments", "reposts")
    if any(values.get(field) is None for field in interaction_fields):
        return None, None

    core_interactions = sum(int(values[field]) for field in interaction_fields)
    impressions = values.get("impressions")
    if impressions is None or float(impressions) <= 0:
        return core_interactions, None

    core_engagement_rate = core_interactions / float(impressions) * 100
    return core_interactions, core_engagement_rate


def add_snapshot(post_id: str, values: dict[str, Any]) -> None:
    from scheduling import snapshot_code

    collection_status = values.get("collection_status", "recorded")
    if collection_status not in {"recorded", "pending"}:
        raise ValueError("Collection status must be recorded or pending.")
    values = {**values, "collection_status": collection_status}
    if collection_status == "pending":
        for field in (
            "impressions", "reach", "reactions", "comments", "reposts", "saves",
            "sends", "profile_views", "new_followers", "clicks",
            "in_network_pct", "out_of_network_pct",
        ):
            values[field] = None
    core_interactions, core_engagement_rate = calculate_core_metrics(values)
    values["core_interactions"] = core_interactions
    values["core_engagement_rate"] = core_engagement_rate

    fields = (
        "collection_date", "interval", "impressions", "reach", "reactions",
        "comments", "reposts", "saves", "sends", "profile_views",
        "new_followers", "clicks", "in_network_pct", "out_of_network_pct",
        "core_interactions", "core_engagement_rate", "collection_status", "notes",
    )
    metric_fields = (
        "impressions", "reach", "reactions", "comments", "reposts", "saves",
        "sends", "profile_views", "new_followers", "clicks",
        "in_network_pct", "out_of_network_pct", "core_interactions",
        "core_engagement_rate",
    )
    source_id = snapshot_code(post_id, values["interval"])
    with connect() as connection:
        existing = connection.execute(
            """
            SELECT snapshot_id, impressions, reach, reactions, comments, reposts,
                   saves, sends, profile_views, new_followers, clicks,
                   in_network_pct, out_of_network_pct, core_interactions,
                   core_engagement_rate
            FROM snapshots
            WHERE post_id = ? AND interval = ?
            ORDER BY snapshot_id
            """,
            (post_id, values["interval"]),
        ).fetchall()
        pending = next(
            (
                row for row in existing
                if all(row[field] is None for field in metric_fields)
            ),
            None,
        )
        if pending is None and existing:
            raise ValueError(
                "This snapshot interval already has metrics. Choose a missing milestone."
            )

        if pending is not None:
            assignments = ", ".join(f"{field} = ?" for field in fields)
            parameters = tuple(values.get(field) for field in fields)
            connection.execute(
                f"""
                UPDATE snapshots
                SET {assignments},
                    source_snapshot_id = COALESCE(source_snapshot_id, ?)
                WHERE snapshot_id = ?
                """,
                (*parameters, source_id, pending["snapshot_id"]),
            )
        else:
            insert_fields = ("post_id", *fields, "source_snapshot_id")
            columns = ", ".join(insert_fields)
            placeholders = ", ".join("?" for _ in insert_fields)
            parameters = (post_id, *(values.get(field) for field in fields), source_id)
            connection.execute(
                f"INSERT INTO snapshots ({columns}) VALUES ({placeholders})",
                parameters,
            )


def update_snapshot(snapshot_id: int, values: dict[str, Any]) -> None:
    """Update editable metrics and notes for one saved snapshot."""
    collection_status = values.get("collection_status", "recorded")
    if collection_status not in {"recorded", "pending"}:
        raise ValueError("Collection status must be recorded or pending.")
    values = {**values, "collection_status": collection_status}
    if collection_status == "pending":
        for field in (
            "impressions", "reach", "reactions", "comments", "reposts", "saves",
            "sends", "profile_views", "new_followers", "clicks",
            "in_network_pct", "out_of_network_pct",
        ):
            values[field] = None
    core_interactions, core_engagement_rate = calculate_core_metrics(values)
    values["core_interactions"] = core_interactions
    values["core_engagement_rate"] = core_engagement_rate
    fields = (
        "collection_date", "impressions", "reach", "reactions", "comments",
        "reposts", "saves", "sends", "profile_views", "new_followers", "clicks",
        "in_network_pct", "out_of_network_pct", "core_interactions",
        "core_engagement_rate", "collection_status", "notes",
    )
    assignments = ", ".join(f"{field} = ?" for field in fields)
    parameters = tuple(values.get(field) for field in fields)

    with connect() as connection:
        result = connection.execute(
            f"UPDATE snapshots SET {assignments} WHERE snapshot_id = ?",
            (*parameters, snapshot_id),
        )
        if result.rowcount == 0:
            raise ValueError(f"No snapshot found with database ID {snapshot_id}.")


def list_snapshots(post_id: str | None = None):
    query = """
        SELECT s.*, p.publication_local_date
        FROM snapshots s
        JOIN posts p ON p.post_id = s.post_id
    """
    parameters: tuple[Any, ...] = ()
    if post_id:
        query += " WHERE s.post_id = ?"
        parameters = (post_id,)
    query += " ORDER BY s.collection_date DESC, s.snapshot_id DESC"
    with connect() as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [dict(row) for row in rows]
