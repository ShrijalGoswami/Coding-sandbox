"""Persistence-level records returned by the repository."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class NoteRecord:
    """A note as stored in the database.

    Timestamps are timezone-aware UTC datetimes.
    """

    id: int
    title: str
    body: str
    created_at: datetime
    updated_at: datetime
