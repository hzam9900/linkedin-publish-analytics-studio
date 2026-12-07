"""SQLite storage for local LinkedIn post and snapshot records.

The database path can be set with LINKEDIN_ANALYTICS_DB. By default, the
database is created directly under the user's home folder, outside the
repository, so it does not depend on a Documents folder being present.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = Path.home() / "LinkedInAnalyticsPrivate" / "analytics.db"


def database_path() -> Path:
    configured = os.environ.get("LINKEDIN_ANALYTICS_DB")
    return Path(configured).expanduser() if configured else DEFAULT_DB_PATH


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


def list_posts() -> list[dict[str, Any]]:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT p.*,
                   (SELECT COUNT(*) FROM snapshots s WHERE s.post_id = p.post_id)
                       AS snapshot_count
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
) -> None:
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO posts
                (post_id, publication_local_date, post_text, topic, notes, media_path)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (post_id.strip(), publication_local_date, post_text, topic, notes, media_path),
        )


def add_snapshot(post_id: str, values: dict[str, Any]) -> None:
    fields = (
        "collection_date", "interval", "impressions", "reach", "reactions",
        "comments", "reposts", "saves", "sends", "profile_views",
        "new_followers", "clicks", "notes",
    )
    columns = ", ".join(("post_id", *fields))
    placeholders = ", ".join("?" for _ in range(len(fields) + 1))
    parameters = (post_id, *(values.get(field) for field in fields))
    with connect() as connection:
        connection.execute(
            f"INSERT INTO snapshots ({columns}) VALUES ({placeholders})",
            parameters,
        )


def list_snapshots(post_id: str | None = None) -> list[dict[str, Any]]:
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
