"""LR3 AI test proposal: additional contract and boundary checks."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def _create(client, title="Original title"):
    response = client.post("/issues", json={"title": title, "description": "Keep me"})
    assert response.status_code == 201
    return response.json()


@pytest.mark.parametrize("title", ["Save button", "O'Brien"])
def test_lr3_title_roundtrip(client, title):
    """FR-01, AC-01-03; FR-02, AC-02-03; LR3 M3."""
    issue = _create(client, title)
    assert issue["title"] == title
    response = client.get(f"/issues/{issue['id']}")
    assert response.status_code == 200
    assert response.json()["title"] == title


def test_lr3_rejected_priority_and_assignee(client):
    """FR-05/FR-07, AC-05-02 and AC-07-02; LR3 M2."""
    issue = _create(client)
    url = f"/issues/{issue['id']}"
    assert client.patch(url, json={"assignee_id": 1}).status_code == 200
    before = client.get(url).json()
    assert (before["priority"], before["assignee_id"]) == ("medium", 1)
    rejected = client.patch(url, json={"priority": "high", "assignee_id": 999})
    assert rejected.status_code == 422
    assert any(e["loc"] == ["body", "assignee_id"] for e in rejected.json()["detail"])
    after = client.get(url)
    assert after.status_code == 200
    assert after.json() == before


def test_lr3_atomicity_after_restart(tmp_path):
    """FR-07, AC-07-02: persist neither change of rejected PATCH."""
    db_path = tmp_path / "atomic.db"
    with TestClient(create_app(db_path)) as client:
        issue = _create(client)
        url = f"/issues/{issue['id']}"
        assert client.patch(url, json={"assignee_id": 2}).status_code == 200
        before = client.get(url).json()
        assert client.patch(url, json={"priority": "high", "assignee_id": 999}).status_code == 422
    with TestClient(create_app(db_path)) as client:
        after = client.get(url)
        assert after.status_code == 200
        assert after.json() == before


def test_lr3_priority_only(client):
    """FR-03, AC-03-01: priority changes and every other field is preserved."""
    before = _create(client, "Помилка входу")
    url = f"/issues/{before['id']}"
    response = client.patch(url, json={"priority": "high"})
    expected = {**before, "priority": "high"}
    assert response.status_code == 200
    assert response.json() == expected
    assert client.get(url).json() == expected


def test_lr3_large_issue_id(client):
    """FR-02, AC-02-02: nonexistent positive ID beyond SQLite signed int64."""
    response = client.get(f"/issues/{2**63}")
    assert response.status_code == 404
    assert "detail" in response.json()
    assert "Traceback" not in response.text


def test_lr3_closed_comment_author_one(client):
    """FR-06, AC-06-01: a known author may comment on a closed issue."""
    issue = _create(client)
    url = f"/issues/{issue['id']}"
    closed = client.patch(url + "/status", json={"status": "CLOSED"})
    assert closed.status_code == 200
    comment = client.post(url + "/comments", json={"author_id": 1, "text": "Verified"})
    assert comment.status_code == 201
    assert comment.json()["author_id"] == 1
    result = client.get(url + "/comments")
    assert result.status_code == 200
    assert result.json() == [comment.json()]
    assert client.get(url).json() == closed.json()
