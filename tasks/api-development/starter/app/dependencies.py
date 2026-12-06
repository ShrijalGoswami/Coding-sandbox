"""FastAPI dependencies."""

import os

from app.repository import NoteRepository

#: Database file used when ``NOTES_DB_PATH`` is not set.
DEFAULT_DB_PATH = "notes.db"


def get_db_path() -> str:
    """Return the SQLite file path from ``NOTES_DB_PATH`` (default ``notes.db``)."""
    return os.environ.get("NOTES_DB_PATH", DEFAULT_DB_PATH)


def get_repository() -> NoteRepository:
    """Provide the note repository for one request.

    Route handlers receive it with ``Depends(get_repository)``. Tests and
    ``smoke.py`` replace it through ``app.dependency_overrides[get_repository]``
    so that they can use a temporary database.
    """
    return NoteRepository(get_db_path())
