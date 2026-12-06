"""Public tests for the notes API.

Each test gets its own temporary SQLite database: the ``get_repository``
dependency is overridden to build a ``NoteRepository`` on ``tmp_path``.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_repository
from app.main import app
from app.repository import NoteRepository


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "notes.db"


@pytest.fixture
def client(db_path: Path) -> Iterator[TestClient]:
    app.dependency_overrides[get_repository] = lambda: NoteRepository(db_path)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def create_note(
    client: TestClient, title: str = "Groceries", body: str = "Milk, eggs"
) -> dict[str, Any]:
    response = client.post("/notes", json={"title": title, "body": body})
    assert response.status_code == 201, (
        f"POST /notes should return 201, got {response.status_code}: {response.text}"
    )
    return response.json()


def test_list_notes_starts_empty(client: TestClient) -> None:
    response = client.get("/notes")

    assert response.status_code == 200
    assert response.json() == []


def test_list_notes_returns_stored_notes(client: TestClient, db_path: Path) -> None:
    NoteRepository(db_path).create(title="From the repository", body="Seeded directly")

    response = client.get("/notes")

    assert response.status_code == 200
    assert [note["title"] for note in response.json()] == ["From the repository"]


def test_create_note_returns_201_and_the_new_note(client: TestClient) -> None:
    note = create_note(client, "Groceries", "Milk, eggs")

    assert isinstance(note["id"], int)
    assert note["title"] == "Groceries"
    assert note["body"] == "Milk, eggs"
    assert {"created_at", "updated_at"} <= note.keys()


def test_create_note_rejects_a_blank_title(client: TestClient) -> None:
    response = client.post("/notes", json={"title": "   ", "body": "No title"})

    assert response.status_code == 422, (
        f"blank titles must be rejected, got {response.status_code}: {response.text}"
    )


def test_create_note_rejects_a_title_longer_than_200_characters(
    client: TestClient,
) -> None:
    response = client.post("/notes", json={"title": "x" * 201})

    assert response.status_code == 422, (
        f"201-character titles must be rejected, got {response.status_code}: {response.text}"
    )


def test_get_note_by_id(client: TestClient) -> None:
    created = create_note(client)

    response = client.get(f"/notes/{created['id']}")

    assert response.status_code == 200, (
        f"expected 200, got {response.status_code}: {response.text}"
    )
    assert response.json() == created


def test_get_missing_note_returns_404_error_envelope(client: TestClient) -> None:
    response = client.get("/notes/999")

    assert response.status_code == 404, (
        f"expected 404, got {response.status_code}: {response.text}"
    )
    error = response.json()["error"]
    assert error["code"] == "note_not_found"
    assert isinstance(error["message"], str) and error["message"]


def test_patch_updates_only_the_supplied_fields(client: TestClient) -> None:
    created = create_note(client, "Groceries", "Milk, eggs")

    response = client.patch(
        f"/notes/{created['id']}", json={"title": "Weekly groceries"}
    )

    assert response.status_code == 200, (
        f"expected 200, got {response.status_code}: {response.text}"
    )
    updated = response.json()
    assert updated["title"] == "Weekly groceries"
    assert updated["body"] == "Milk, eggs", (
        "fields missing from the PATCH body must not change"
    )


def test_delete_note_returns_204_and_removes_it(client: TestClient) -> None:
    created = create_note(client)

    response = client.delete(f"/notes/{created['id']}")

    assert response.status_code == 204, (
        f"expected 204, got {response.status_code}: {response.text}"
    )
    assert response.content == b""
    assert client.get(f"/notes/{created['id']}").status_code == 404
