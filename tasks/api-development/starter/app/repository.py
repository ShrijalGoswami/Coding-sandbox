"""SQLite persistence for notes.

``NoteRepository`` is the only code that talks to the database. Every method
opens a short-lived connection, so instances are cheap to create and many
instances can safely point at the same database file.

The repository stores whatever it is given. Validating titles and bodies is
the API layer's job (see ``app/schemas.py``).
"""

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app.models import NoteRecord

_SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    body        TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
)
"""

_COLUMNS = "id, title, body, created_at, updated_at"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class NoteRepository:
    """CRUD access to the ``notes`` table of one SQLite database file."""

    def __init__(
        self, db_path: str | Path, *, clock: Callable[[], datetime] = _utc_now
    ) -> None:
        """Open (and if needed create) the database at ``db_path``.

        Args:
            db_path: Path of the SQLite file. It is created on first use.
            clock: Returns the current time; injectable for tests.
        """
        self._db_path = str(db_path)
        self._clock = clock
        with self._connect() as conn:
            conn.execute(_SCHEMA)

    def list_all(self) -> list[NoteRecord]:
        """Return every note, oldest first (ascending id)."""
        with self._connect() as conn:
            rows = conn.execute(f"SELECT {_COLUMNS} FROM notes ORDER BY id").fetchall()
        return [_to_record(row) for row in rows]

    def get(self, note_id: int) -> NoteRecord | None:
        """Return the note with ``note_id``, or ``None`` if it does not exist."""
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT {_COLUMNS} FROM notes WHERE id = ?", (note_id,)
            ).fetchone()
        return _to_record(row) if row is not None else None

    def create(self, *, title: str, body: str = "") -> NoteRecord:
        """Insert a new note and return it, including its generated id."""
        now = self._clock().isoformat()
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO notes (title, body, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (title, body, now, now),
            )
            row = conn.execute(
                f"SELECT {_COLUMNS} FROM notes WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _to_record(row)

    def update(
        self, note_id: int, *, title: str | None = None, body: str | None = None
    ) -> NoteRecord | None:
        """Change the supplied fields of a note.

        Arguments left as ``None`` keep their current value. If nothing is
        supplied, the note is returned unchanged. ``updated_at`` is refreshed
        whenever at least one field is supplied.

        Returns:
            The updated note, or ``None`` if ``note_id`` does not exist.
        """
        changes = {
            name: value
            for name, value in (("title", title), ("body", body))
            if value is not None
        }
        with self._connect() as conn:
            if changes:
                changes["updated_at"] = self._clock().isoformat()
                assignments = ", ".join(f"{column} = ?" for column in changes)
                conn.execute(
                    f"UPDATE notes SET {assignments} WHERE id = ?",
                    (*changes.values(), note_id),
                )
            row = conn.execute(
                f"SELECT {_COLUMNS} FROM notes WHERE id = ?", (note_id,)
            ).fetchone()
        return _to_record(row) if row is not None else None

    def delete(self, note_id: int) -> bool:
        """Delete a note. Returns ``True`` if it existed, ``False`` otherwise."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        return cursor.rowcount > 0

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Yield a connection that commits on success, rolls back on error and always closes."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()


def _to_record(row: sqlite3.Row) -> NoteRecord:
    return NoteRecord(
        id=row["id"],
        title=row["title"],
        body=row["body"],
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )
