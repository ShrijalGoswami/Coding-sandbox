"""Request and response schemas for the notes API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import NoteRecord

TITLE_MAX_LENGTH = 200
BODY_MAX_LENGTH = 10_000


class NoteCreate(BaseModel):
    """Request body for ``POST /notes``.

    Rules:

    * ``title`` is required. Leading and trailing whitespace is trimmed, and
      the trimmed title must be 1-200 characters long. A blank or
      whitespace-only title is invalid.
    * ``body`` is optional (default ``""``), stored as given, and at most
      10 000 characters long.

    Invalid payloads must be rejected with HTTP 422.
    """

    title: str
    body: str = ""
    # TODO: enforce the rules above.


class NoteUpdate(BaseModel):
    """Request body for ``PATCH /notes/{note_id}``.

    Every field is optional and only the fields present in the request are
    changed. Any field that *is* supplied follows the same rules as in
    :class:`NoteCreate`.
    """

    title: str | None = None
    body: str | None = None
    # TODO: validate supplied fields with the same rules as NoteCreate.


class NoteOut(BaseModel):
    """Response body for a single note."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    body: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_record(cls, record: NoteRecord) -> "NoteOut":
        return cls.model_validate(record)


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    """The error envelope produced by ``app/errors.py`` (used for API docs)."""

    error: ErrorDetail
