"""Evaluator-only tests for the api-development task. Never shipped to candidates."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_repository
from app.main import app
from app.models import NoteRecord
from app.repository import NoteRepository


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "hidden-notes.db"


@pytest.fixture
def client(db_path: Path) -> Iterator[TestClient]:
    app.dependency_overrides[get_repository] = lambda: NoteRepository(db_path)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def create(
    client: TestClient, title: str = "Groceries", body: str = "Milk, eggs"
) -> dict[str, Any]:
    response = client.post("/notes", json={"title": title, "body": body})
    assert response.status_code == 201, response.text
    return response.json()


def assert_not_found(response: Any) -> None:
    assert response.status_code == 404, response.text
    payload = response.json()
    assert set(payload) == {"error"}
    assert payload["error"]["code"] == "note_not_found"
    assert (
        isinstance(payload["error"]["message"], str)
        and payload["error"]["message"].strip()
    )


# --- Valid CRUD lifecycle ----------------------------------------------------


def test_hidden_full_crud_lifecycle(client: TestClient) -> None:
    first = create(client, "First", "one")
    second = create(client, "Second", "")
    assert first["id"] != second["id"]

    listed = client.get("/notes").json()
    assert [note["id"] for note in listed] == [first["id"], second["id"]]

    fetched = client.get(f"/notes/{second['id']}")
    assert fetched.status_code == 200
    assert fetched.json() == second

    patched = client.patch(
        f"/notes/{first['id']}", json={"title": "First (edited)", "body": "uno"}
    )
    assert patched.status_code == 200
    assert patched.json()["title"] == "First (edited)"
    assert patched.json()["body"] == "uno"
    assert client.get(f"/notes/{first['id']}").json() == patched.json()

    assert client.delete(f"/notes/{first['id']}").status_code == 204
    assert [note["id"] for note in client.get("/notes").json()] == [second["id"]]


def test_hidden_create_defaults_body_and_trims_title(client: TestClient) -> None:
    response = client.post("/notes", json={"title": "  Padded title  "})

    assert response.status_code == 201, response.text
    assert response.json()["title"] == "Padded title"
    assert response.json()["body"] == ""


# --- Empty / whitespace title and length limits ------------------------------


@pytest.mark.parametrize("title", ["", "   ", "\t\n "])
def test_hidden_blank_titles_are_rejected_on_create_and_patch(
    client: TestClient, title: str
) -> None:
    assert client.post("/notes", json={"title": title, "body": "x"}).status_code == 422
    assert client.get("/notes").json() == [], "a rejected note must not be stored"

    note = create(client, "Keep me", "body")
    assert (
        client.patch(f"/notes/{note['id']}", json={"title": title}).status_code == 422
    )
    assert client.get(f"/notes/{note['id']}").json()["title"] == "Keep me"


def test_hidden_title_and_body_length_limits(client: TestClient) -> None:
    assert client.post("/notes", json={"title": "t" * 200}).status_code == 201
    assert (
        client.post("/notes", json={"title": "  " + "t" * 200 + "  "}).status_code
        == 201
    )
    assert client.post("/notes", json={"title": "t" * 201}).status_code == 422
    assert (
        client.post("/notes", json={"title": "ok", "body": "b" * 10_000}).status_code
        == 201
    )
    assert (
        client.post("/notes", json={"title": "ok", "body": "b" * 10_001}).status_code
        == 422
    )

    note = create(client)
    assert (
        client.patch(f"/notes/{note['id']}", json={"title": "t" * 201}).status_code
        == 422
    )
    assert (
        client.patch(f"/notes/{note['id']}", json={"body": "b" * 10_001}).status_code
        == 422
    )
    assert client.get(f"/notes/{note['id']}").json() == note


# --- Missing note id ----------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "kwargs"),
    [("GET", {}), ("PATCH", {"json": {"title": "New"}}), ("DELETE", {})],
)
def test_hidden_missing_note_returns_404_envelope(
    client: TestClient, method: str, kwargs: dict[str, Any]
) -> None:
    create(client)  # the table is not empty, but id 4242 does not exist

    assert_not_found(client.request(method, "/notes/4242", **kwargs))


# --- Partial update -----------------------------------------------------------


def test_hidden_partial_update_keeps_other_fields(client: TestClient) -> None:
    note = create(client, "Groceries", "Milk, eggs")

    body_only = client.patch(f"/notes/{note['id']}", json={"body": "Milk, eggs, bread"})
    assert body_only.status_code == 200
    assert body_only.json()["title"] == "Groceries"
    assert body_only.json()["body"] == "Milk, eggs, bread"

    title_only = client.patch(
        f"/notes/{note['id']}", json={"title": "  Weekly groceries "}
    )
    assert title_only.status_code == 200
    assert title_only.json()["title"] == "Weekly groceries"
    assert title_only.json()["body"] == "Milk, eggs, bread"

    final = client.get(f"/notes/{note['id']}").json()
    assert final["id"] == note["id"]
    assert final["created_at"] == note["created_at"]
    assert final == title_only.json()


# --- Persistence across repository instances ---------------------------------


def test_hidden_data_persists_across_repository_instances(
    client: TestClient, db_path: Path
) -> None:
    note = create(client, "Persisted", "on disk")

    stored = NoteRepository(db_path).get(note["id"])
    assert stored is not None
    assert (stored.title, stored.body) == ("Persisted", "on disk")

    seeded = NoteRepository(db_path).create(title="Seeded", body="directly")
    response = client.get(f"/notes/{seeded.id}")
    assert response.status_code == 200
    assert response.json()["title"] == "Seeded"

    app.dependency_overrides[get_repository] = lambda: NoteRepository(db_path)
    with TestClient(app) as fresh_client:
        assert [n["title"] for n in fresh_client.get("/notes").json()] == [
            "Persisted",
            "Seeded",
        ]


# --- Malformed payloads ---------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "kwargs"),
    [
        (
            "POST",
            {"content": b"{not json", "headers": {"Content-Type": "application/json"}},
        ),
        ("POST", {"json": ["title", "body"]}),
        ("POST", {"json": {"body": "no title"}}),
        ("POST", {"json": {"title": 123}}),
        ("POST", {"json": {"title": "ok", "body": 5}}),
        ("POST", {"json": {"title": None}}),
        ("PATCH", {"json": {"title": 123}}),
        (
            "PATCH",
            {"content": b"{not json", "headers": {"Content-Type": "application/json"}},
        ),
    ],
    ids=[
        "post-invalid-json",
        "post-array",
        "post-missing-title",
        "post-int-title",
        "post-int-body",
        "post-null-title",
        "patch-int-title",
        "patch-invalid-json",
    ],
)
def test_hidden_malformed_payloads_return_422(
    client: TestClient, method: str, kwargs: dict[str, Any]
) -> None:
    note = create(client, "Untouched", "body")
    url = "/notes" if method == "POST" else f"/notes/{note['id']}"

    response = client.request(method, url, **kwargs)

    assert response.status_code == 422, (
        f"{method} {url} -> {response.status_code}: {response.text}"
    )
    assert client.get("/notes").json() == [note], (
        "a malformed request must not change stored data"
    )


# --- Delete policy ----------------------------------------------------------------


def test_hidden_second_delete_returns_404(client: TestClient) -> None:
    note = create(client)

    first = client.delete(f"/notes/{note['id']}")
    assert first.status_code == 204
    assert first.content == b""

    assert_not_found(client.delete(f"/notes/{note['id']}"))


# --- Endpoints go through the repository abstraction --------------------------------


class FakeNoteRepository:
    """In-memory stand-in with the same public interface as NoteRepository."""

    def __init__(self) -> None:
        self.notes: dict[int, NoteRecord] = {}
        self._next_id = 100

    def list_all(self) -> list[NoteRecord]:
        return [self.notes[key] for key in sorted(self.notes)]

    def get(self, note_id: int) -> NoteRecord | None:
        return self.notes.get(note_id)

    def create(self, *, title: str, body: str = "") -> NoteRecord:
        now = datetime(2024, 1, 1, tzinfo=timezone.utc)
        record = NoteRecord(
            id=self._next_id, title=title, body=body, created_at=now, updated_at=now
        )
        self.notes[record.id] = record
        self._next_id += 1
        return record

    def update(
        self, note_id: int, *, title: str | None = None, body: str | None = None
    ) -> NoteRecord | None:
        record = self.notes.get(note_id)
        if record is None:
            return None
        changes = {k: v for k, v in (("title", title), ("body", body)) if v is not None}
        record = replace(record, **changes)
        self.notes[note_id] = record
        return record

    def delete(self, note_id: int) -> bool:
        return self.notes.pop(note_id, None) is not None


def test_hidden_endpoints_use_the_injected_repository() -> None:
    fake = FakeNoteRepository()
    app.dependency_overrides[get_repository] = lambda: fake
    try:
        with TestClient(app) as client:
            created = client.post("/notes", json={"title": "Via fake", "body": "b"})
            assert created.status_code == 201, created.text
            assert created.json()["id"] == 100
            assert fake.notes[100].title == "Via fake"

            assert client.get("/notes/100").json()["title"] == "Via fake"
            assert (
                client.patch("/notes/100", json={"body": "changed"}).status_code == 200
            )
            assert fake.notes[100].body == "changed"
            assert client.delete("/notes/100").status_code == 204
            assert fake.notes == {}
            assert_not_found(client.get("/notes/100"))
    finally:
        app.dependency_overrides.clear()
