# Complete the Notes REST API

## Context

The Notes Service is a small FastAPI application that stores short text notes
in SQLite. Persistence is already finished: `NoteRepository`
(`app/repository.py`) supports list, get, create, update and delete. Only
`GET /notes` is wired up. The other routes are declared in `app/main.py` but
currently answer `501 Not Implemented`, and the request schemas in
`app/schemas.py` do not validate anything yet.

## Your task

Complete the missing API behaviour: implement the endpoints, add input
validation and use consistent error handling. All persistence must go through
the repository abstraction.

## Requirements

### Endpoints

| Method and path | Success | Errors |
|---|---|---|
| `GET /notes` | `200`, list of notes, oldest first (already implemented) | |
| `GET /notes/{note_id}` | `200`, the note | `404` if it does not exist |
| `POST /notes` | `201`, the created note | `422` for an invalid payload |
| `PATCH /notes/{note_id}` | `200`, the updated note | `404` if it does not exist, `422` for an invalid payload |
| `DELETE /notes/{note_id}` | `204` with an **empty body** | `404` if it does not exist |

A note is always returned in the `NoteOut` shape:
`{"id", "title", "body", "created_at", "updated_at"}`.

### Validation (`app/schemas.py`)

- `title` is required on create. Leading and trailing whitespace is
  **trimmed** before it is validated and stored. The trimmed title must be
  **1–200 characters**, so an empty or whitespace-only title is invalid.
- `body` is optional on create (default `""`), stored exactly as sent, and at
  most **10 000 characters** long.
- `PATCH` is a **partial update**: only the fields present in the request body
  change, and the others keep their values. Any field that is supplied follows
  the same rules as on create.
- Malformed requests (invalid JSON, wrong types, missing `title`) get `422`.
  FastAPI's default validation response body (`{"detail": [...]}`) is fine.

### Error handling (`app/errors.py`)

- A missing note must produce `404` with this envelope:

  ```json
  {"error": {"code": "note_not_found", "message": "Note 42 was not found."}}
  ```

  Raise `NoteNotFoundError(note_id)`. It is already rendered in this format.
- **Delete policy:** `DELETE` is *not* status-idempotent. The first delete
  returns `204`, and deleting the same id again returns `404 note_not_found`.

### Architecture

- Keep routes thin. Use the injected repository
  (`repo: Repository`, i.e. `Depends(get_repository)`). Do not open SQLite
  connections or write SQL in the routes.
- Tests replace `get_repository` through `app.dependency_overrides` to use a
  temporary database, so do not cache a repository or database path at import
  time.

## Files

| Path | What it does |
|---|---|
| `app/main.py` | FastAPI app and routes: **implement the TODOs** |
| `app/schemas.py` | Pydantic request/response models: **add validation** |
| `app/errors.py` | `ApiError`, `NoteNotFoundError` and the JSON error envelope |
| `app/repository.py` | `NoteRepository`, SQLite persistence (complete) |
| `app/dependencies.py` | `get_repository()` dependency |
| `app/models.py` | `NoteRecord` dataclass returned by the repository |
| `smoke.py` | Drives the API in-process and prints every request and response |
| `tests/test_notes_api.py` | Public tests (read-only) |

## How to run

The sandbox cannot open network ports, so there is no server to start.

- **Run** executes `python smoke.py`. It calls each endpoint through
  FastAPI's `TestClient` against a temporary SQLite file and prints the
  request, the status (with the expected status next to it) and the JSON response.
- **Test** executes `python -m pytest` on the public tests in `tests/`.
- In a terminal: `python smoke.py` and `python -m pytest`.

`tests/` and `pytest.ini` are read-only.

## Acceptance criteria

- All endpoints behave as described above, with the documented status codes.
- Invalid payloads receive `422`. Missing notes receive `404` with the error
  envelope.
- Database access goes through `NoteRepository`.
- All public tests pass. Your submission is also checked against additional
  evaluator tests that are not shown here.
