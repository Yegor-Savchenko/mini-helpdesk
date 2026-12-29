from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def _issue(client):
    response = client.post("/issues", json={"title": "Comment test issue"})
    assert response.status_code == 201
    return response.json()


def test_t11_comment_creation_and_order(client):
    issue = _issue(client)
    other = _issue(client)
    url = f"/issues/{issue['id']}/comments"
    assert client.get(url).status_code == 200
    assert client.get(url).json() == []
    comments = []
    for author, text in [(1, "  Перевірено  "), (2, "Готово")]:
        response = client.post(url, json={"author_id": author, "text": text})
        assert response.status_code == 201
        comment = response.json()
        assert comment["id"] > 0
        assert comment["issue_id"] == issue["id"]
        assert comment["author_id"] == author
        assert comment["text"] == text.strip()
        assert datetime.fromisoformat(comment["created_at"]).utcoffset() == timedelta(0)
        comments.append(comment)
    assert comments[0]["id"] != comments[1]["id"]
    assert client.get(url).json() == comments
    assert client.get(f"/issues/{other['id']}/comments").json() == []
    assert client.get(f"/issues/{issue['id']}").json() == issue


@pytest.mark.parametrize("length, expected", [(0, 422), (1, 201), (1000, 201), (1001, 422)])
def test_t11_comment_text_boundaries(client, length, expected):
    url = f"/issues/{_issue(client)['id']}/comments"
    response = client.post(url, json={"author_id": 1, "text": "  " + "x" * length + "  "})
    assert response.status_code == expected
    if expected == 201:
        assert response.json()["text"] == "x" * length
    else:
        assert isinstance(response.json()["detail"], list)
        assert client.get(url).json() == []


@pytest.mark.parametrize("body", [
    {}, {"author_id": 1}, {"text": "OK"},
    {"author_id": 3, "text": "OK"}, {"author_id": "1", "text": "OK"},
    {"author_id": True, "text": "OK"}, {"author_id": None, "text": "OK"},
    {"author_id": 1, "text": None}, {"author_id": 1, "text": 1},
    {"author_id": 1, "text": "OK", "id": 5},
    {"author_id": 1, "text": "OK", "issue_id": 5},
    {"author_id": 1, "text": "OK", "created_at": "now"},
])
def test_t11_invalid_comment(client, body):
    url = f"/issues/{_issue(client)['id']}/comments"
    response = client.post(url, json=body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert client.get(url).json() == []


def test_t12_missing_issue_and_validation_precedence(client):
    url = "/issues/999/comments"
    assert client.get(url).status_code == 404
    assert client.post(url, json={"author_id": 1, "text": "OK"}).status_code == 404
    assert client.post(url, json={"author_id": 3, "text": "OK"}).status_code == 422
    for invalid_id in ("0", "abc"):
        url = f"/issues/{invalid_id}/comments"
        assert client.get(url).status_code == 422
        assert client.post(url, json={"author_id": 1, "text": "OK"}).status_code == 422


def test_t12_comment_on_closed_issue(client):
    issue = _issue(client)
    url = f"/issues/{issue['id']}"
    response = client.patch(url + "/status", json={"status": "CLOSED"})
    assert response.status_code == 200
    closed = response.json()
    response = client.post(url + "/comments", json={"author_id": 2, "text": "Done"})
    assert response.status_code == 201
    assert client.get(url + "/comments").json() == [response.json()]
    assert client.get(url).json() == closed


def test_t13_comment_persistence(tmp_path):
    db_path = tmp_path / "comments.db"
    with TestClient(create_app(db_path)) as client:
        issue = _issue(client)
        url = f"/issues/{issue['id']}/comments"
        response = client.post(url, json={"author_id": 1, "text": "Persistent"})
        assert response.status_code == 201
        comment = response.json()
    with TestClient(create_app(db_path)) as client:
        assert client.get(url).json() == [comment]
        assert client.get(f"/issues/{issue['id']}").json() == issue
