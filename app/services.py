"""Business operations for Mini HelpDesk."""

from datetime import UTC, datetime

from app.database import insert_issue, read_issue, read_issues
from app.schemas import IssueCreate


def utc_now():
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def create_issue(db_path, data: IssueCreate):
    return insert_issue(db_path, data.title, data.description, data.priority, utc_now())


def list_issues(db_path):
    return read_issues(db_path)


def get_issue(db_path, issue_id):
    return read_issue(db_path, issue_id)
