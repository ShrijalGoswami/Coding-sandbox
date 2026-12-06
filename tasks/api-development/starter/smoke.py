"""Exercise the notes API end to end and print every request and response.

The sandbox cannot open network ports, so instead of starting a server this
script drives the app in-process with FastAPI's ``TestClient`` against a
throwaway SQLite database. Run it with ``python smoke.py``.

Steps that fail (for example with ``NotImplementedError``) are reported and the
script carries on with the next step.
"""

import json
import tempfile
import warnings
from http import HTTPStatus
from pathlib import Path
from typing import Any

# FastAPI's TestClient prefers httpx2; this sandbox ships httpx, which works fine.
warnings.filterwarnings(
    "ignore", message="Using `httpx` with `starlette.testclient` is deprecated"
)

from fastapi.testclient import TestClient  # noqa: E402

from app.dependencies import get_repository  # noqa: E402
from app.main import app  # noqa: E402
from app.repository import NoteRepository  # noqa: E402


def show_step(
    client: TestClient,
    number: int,
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    expected: int | None = None,
) -> Any:
    """Send one request, print it, and return the decoded JSON body (or None)."""
    print(f"[{number}] {method} {url}")
    if payload is not None:
        print(f"    request:  {json.dumps(payload)}")
    try:
        response = client.request(method, url, json=payload)
    except Exception as exc:  # e.g. NotImplementedError raised by an unfinished route
        print(f"    !! the app raised {type(exc).__name__}: {exc}")
        print()
        return None

    phrase = HTTPStatus(response.status_code).phrase
    verdict = ""
    if expected is not None:
        verdict = (
            "  (as expected)"
            if response.status_code == expected
            else f"  (expected {expected})"
        )
    print(f"    response: {response.status_code} {phrase}{verdict}")

    body: Any = None
    if response.content:
        try:
            body = response.json()
        except ValueError:
            print(f"    {response.text}")
        else:
            for text_line in json.dumps(body, indent=2).splitlines():
                print(f"    {text_line}")
    print()
    return body


def note_id(body: Any, fallback: int) -> int:
    """Return ``body["id"]`` if the response contained a note, else ``fallback``."""
    if isinstance(body, dict) and isinstance(body.get("id"), int):
        return body["id"]
    return fallback


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db_path = Path(tmp) / "smoke.db"
        app.dependency_overrides[get_repository] = lambda: NoteRepository(db_path)
        try:
            with TestClient(app) as client:
                show_step(client, 1, "GET", "/notes", expected=200)
                groceries = note_id(
                    show_step(
                        client,
                        2,
                        "POST",
                        "/notes",
                        {"title": "Groceries", "body": "Milk, eggs"},
                        201,
                    ),
                    1,
                )
                retro = note_id(
                    show_step(
                        client, 3, "POST", "/notes", {"title": "  Sprint retro  "}, 201
                    ),
                    2,
                )
                show_step(client, 4, "GET", f"/notes/{groceries}", expected=200)
                show_step(
                    client,
                    5,
                    "PATCH",
                    f"/notes/{groceries}",
                    {"body": "Milk, eggs, bread"},
                    200,
                )
                show_step(client, 6, "POST", "/notes", {"title": "   "}, 422)
                show_step(client, 7, "GET", "/notes/999", expected=404)
                show_step(client, 8, "DELETE", f"/notes/{retro}", expected=204)
                show_step(client, 9, "DELETE", f"/notes/{retro}", expected=404)
                show_step(client, 10, "GET", "/notes", expected=200)
        finally:
            app.dependency_overrides.clear()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
