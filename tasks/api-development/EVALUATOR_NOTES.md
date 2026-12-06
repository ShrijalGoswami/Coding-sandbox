# Evaluator notes: api-development

Reviewer-only. Do not share with candidates.

## Missing pieces in the starter

| # | Missing piece | Location | Reference fix (`solution/`) | Caught by |
|---|---|---|---|---|
| 1 | `GET /notes/{note_id}` returns 501 | `app/main.py` `get_note` | `repo.get()`, then `NoteNotFoundError` if `None` | Public `test_get_note_by_id`, `test_get_missing_note_returns_404_error_envelope`; hidden lifecycle, `test_hidden_missing_note_returns_404_envelope[GET]` |
| 2 | `POST /notes` returns 501 | `app/main.py` `create_note` | `repo.create(title=..., body=...)`, `201` | Public `test_create_note_*`; hidden lifecycle, `test_hidden_create_defaults_body_and_trims_title` |
| 3 | `PATCH /notes/{note_id}` returns 501 | `app/main.py` `update_note` | `payload.model_dump(exclude_unset=True)` → `repo.update(note_id, **changes)`; `None` → 404 | Public `test_patch_updates_only_the_supplied_fields`; hidden `test_hidden_partial_update_keeps_other_fields`, `[PATCH]` 404 case |
| 4 | `DELETE /notes/{note_id}` returns 501 | `app/main.py` `delete_note` | `if not repo.delete(id): raise NoteNotFoundError`; `Response(status_code=204)` | Public `test_delete_note_returns_204_and_removes_it`; hidden `test_hidden_second_delete_returns_404`, `[DELETE]` 404 case |
| 5 | No title validation (blank, whitespace-only, > 200 chars, trimming) | `app/schemas.py` `NoteCreate` / `NoteUpdate` | `Annotated[str, AfterValidator(_clean_title)]` (strip, non-empty, ≤ 200) | Public `test_create_note_rejects_a_blank_title`, `..._longer_than_200_characters`; hidden `test_hidden_blank_titles_are_rejected_on_create_and_patch`, `test_hidden_title_and_body_length_limits`, trimming cases |
| 6 | No body length limit | `app/schemas.py` | `Annotated[str, Field(max_length=10_000)]` | Hidden `test_hidden_title_and_body_length_limits` |
| 7 | PATCH must validate supplied fields with the same rules | `app/schemas.py` `NoteUpdate` | Same `Title`/`Body` types, both optional; the reference also rejects explicit `null` (not tested) | Hidden blank-title PATCH, length-limit PATCH and `patch-int-title` cases |

Already provided and correct: `NoteRepository` (SQLite, short-lived
connections), `get_repository` dependency, `ApiError`/`NoteNotFoundError` and
the envelope handler, `NoteOut.from_record`, `GET /notes`.

## Documented policies (in README_TASK.md)

- Titles are trimmed before validation and storage.
- Validation failures use FastAPI's default 422 body.
- A repeated DELETE returns `404 note_not_found` (not status-idempotent).

## Hidden test themes

`hidden_tests/test_hidden_notes_api.py` has 10 functions and 21 cases:

- Valid CRUD lifecycle, including list order and that GET after PATCH matches the PATCH response.
- Empty or whitespace title on both POST and PATCH; a rejected write must not be stored or change data.
- Length boundaries: 200 OK, 201 rejected, padded 200 OK; body 10 000 OK, 10 001 rejected.
- Missing note id on GET, PATCH and DELETE returns the exact envelope `{"error": {"code", "message"}}`.
- Partial update: body only, title only (trimmed), and `created_at` and `id` preserved.
- Persistence across repository instances: API write, then direct `NoteRepository(db_path)` read; direct write, then API read; a new `TestClient`.
- Malformed payloads: invalid JSON, JSON array, missing title, int title, int body, null title, PATCH int title, PATCH invalid JSON → 422 with no side effects.
- Delete policy: second delete returns 404.
- Uses the repository abstraction: the `get_repository` override with an in-memory `FakeNoteRepository` must handle POST/GET/PATCH/DELETE. This fails if routes open SQLite directly or cache a repository at import time.

## Test counts

- Public: 9 tests in `tests/test_notes_api.py`. 7 fail on the starter (`GET /notes` tests pass).
- Hidden: 21 cases, all failing on the starter.

## What good looks like

- Thin routes, with validation in Pydantic models rather than `if` checks in handlers.
- `exclude_unset=True` (or `model_fields_set`) for PATCH, so omitted fields are left untouched.
- Uses `NoteNotFoundError`, so the envelope is consistent.
- Returns `Response(status_code=204)` or `None` with no body for DELETE.
- Bonus: rejects `{"title": null}` on PATCH, adds a `Location` header on 201,
  or notes the race between `get` and `delete` (not required).

## Red flags

- Opens `sqlite3` in the routes or adds SQL to `main.py`.
- Returns `200` with `{"detail": "not found"}` or a different error shape for missing notes.
- PATCH writes `None` or `""` to fields the client did not send.
- Strips the title for validation but stores the unstripped value.
- Swallows all exceptions and returns 500 or 400 for everything.
