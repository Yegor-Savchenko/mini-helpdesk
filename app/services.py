"""Business operations for Mini HelpDesk."""

from datetime import UTC, datetime

from app.database import (
    connect,
    insert_comment,
    insert_issue,
    read_comments,
    read_issue,
    read_issues,
    user_exists,
)
from app.schemas import CommentCreate, IssueCreate, IssuePatch, StatusPatch


def utc_now():
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def create_issue(db_path, data: IssueCreate):
    return insert_issue(db_path, data.title, data.description, data.priority, utc_now())


def list_issues(db_path, status=None, priority=None):
    return [
        issue for issue in read_issues(db_path)
        if matches_status(issue, status) and matches_priority(issue, priority)
    ]


def get_issue(db_path, issue_id):
    return read_issue(db_path, issue_id)


class IssueNotFound(Exception):
    pass


class IssueConflict(Exception):
    pass


class UnknownAssignee(Exception):
    pass


ALLOWED_TRANSITIONS = {
    "OPEN": {"OPEN", "IN_PROGRESS", "CLOSED"},
    "IN_PROGRESS": {"IN_PROGRESS", "CLOSED"},
    "CLOSED": {"CLOSED"},
}


def _require_issue(connection, issue_id):
    if issue_id > 2**63 - 1:
        raise IssueNotFound("Заявку не знайдено")
    row = connection.execute(
        "SELECT * FROM issues WHERE id = ?", (issue_id,)
    ).fetchone()
    if row is None:
        raise IssueNotFound("Заявку не знайдено")
    return dict(row)


def patch_issue(db_path, issue_id, data: IssuePatch):
    changes = data.model_dump(exclude_unset=True)
    with connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        assignee = changes.get("assignee_id")
        if assignee is not None and connection.execute(
            "SELECT 1 FROM users WHERE id = ?", (assignee,)
        ).fetchone() is None:
            raise UnknownAssignee("Невідомий виконавець")
        issue = _require_issue(connection, issue_id)
        if issue["status"] == "CLOSED":
            raise IssueConflict("Закриту заявку не можна редагувати")
        issue.update(changes)
        connection.execute(
            "UPDATE issues SET title = ?, description = ?, priority = ?, "
            "assignee_id = ? WHERE id = ?",
            (issue["title"], issue["description"], issue["priority"],
             issue["assignee_id"], issue_id),
        )
        return _require_issue(connection, issue_id)


def patch_status(db_path, issue_id, data: StatusPatch):
    with connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        issue = _require_issue(connection, issue_id)
        current = issue["status"]
        if data.status not in ALLOWED_TRANSITIONS[current]:
            raise IssueConflict(f"Перехід {current} → {data.status} заборонено")
        if current != data.status:
            connection.execute(
                "UPDATE issues SET status = ? WHERE id = ?", (data.status, issue_id)
            )
        return _require_issue(connection, issue_id)


class UnknownAuthor(Exception):
    pass


def create_comment(db_path, issue_id, data: CommentCreate):
    with connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        if not user_exists(connection, data.author_id):
            raise UnknownAuthor("Невідомий автор")
        _require_issue(connection, issue_id)
        return insert_comment(
            connection, issue_id, data.author_id, data.text, utc_now()
        )


def list_comments(db_path, issue_id):
    with connect(db_path) as connection:
        _require_issue(connection, issue_id)
        return read_comments(connection, issue_id)


def matches_status(issue, value):
    return value is None or issue["status"] == value


def matches_priority(issue, value):
    return value is None or issue["priority"] == value
