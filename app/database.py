"""SQLite connection and idempotent schema initialization."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def connect(db_path):
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection
    finally:
        connection.close()


def initialize(db_path):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with connect(db_path) as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY CHECK (id IN (1, 2)),
                name TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS issues (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'OPEN'
                    CHECK (status IN ('OPEN', 'IN_PROGRESS', 'CLOSED')),
                priority TEXT NOT NULL DEFAULT 'medium'
                    CHECK (priority IN ('low', 'medium', 'high')),
                assignee_id INTEGER REFERENCES users(id),
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                issue_id INTEGER NOT NULL REFERENCES issues(id),
                author_id INTEGER NOT NULL REFERENCES users(id),
                text TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
        """)
        connection.executemany(
            "INSERT OR IGNORE INTO users (id, name) VALUES (?, ?)",
            [(1, "Agent A"), (2, "Agent B")],
        )


def list_users(db_path):
    with connect(db_path) as connection:
        return [dict(row) for row in connection.execute(
            "SELECT id, name FROM users ORDER BY id"
        )]


def insert_issue(db_path, title, description, priority, created_at):
    with connect(db_path) as connection:
        cursor = connection.execute(
            "INSERT INTO issues (title, description, priority, created_at) VALUES (?, ?, ?, ?)",
            (title, description, priority, created_at),
        )
        row = connection.execute(
            "SELECT * FROM issues WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return dict(row)


def read_issues(db_path):
    with connect(db_path) as connection:
        return [dict(row) for row in connection.execute(
            "SELECT * FROM issues ORDER BY created_at ASC, id ASC"
        )]


def read_issue(db_path, issue_id):
    if issue_id > 2**63 - 1:
        return None
    with connect(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM issues WHERE id = ?", (issue_id,)
        ).fetchone()
        return dict(row) if row is not None else None


def user_exists(connection, user_id):
    return connection.execute(
        "SELECT 1 FROM users WHERE id = ?", (user_id,)
    ).fetchone() is not None


def insert_comment(connection, issue_id, author_id, text, created_at):
    cursor = connection.execute(
        "INSERT INTO comments (issue_id, author_id, text, created_at) VALUES (?, ?, ?, ?)",
        (issue_id, author_id, text, created_at),
    )
    row = connection.execute(
        "SELECT * FROM comments WHERE id = ?", (cursor.lastrowid,)
    ).fetchone()
    return dict(row)


def read_comments(connection, issue_id):
    return [dict(row) for row in connection.execute(
        "SELECT * FROM comments WHERE issue_id = ? ORDER BY created_at ASC, id ASC",
        (issue_id,),
    )]
