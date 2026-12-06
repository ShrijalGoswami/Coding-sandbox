"""Request and response schemas for the notes API."""

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.models import NoteRecord

TITLE_MAX_LENGTH = 200
BODY_MAX_LENGTH = 10_000


def _clean_title(value: str) -> str:
    title = value.strip()
    if not title:
        raise ValueError("title must not be blank")
    if len(title) > TITLE_MAX_LENGTH:
        raise ValueError(f"title must be at most {TITLE_MAX_LENGTH} characters")
    return title


#: A trimmed, non-blank title of at most 200 characters.
Title = Annotated[str, AfterValidator(_clean_title)]
#: A body of at most 10 000 characters, stored as given.
Body = Annotated[str, Field(max_length=BODY_MAX_LENGTH)]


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

    title: Title
    body: Body = ""


class NoteUpdate(BaseModel):
    """Request body for ``PATCH /notes/{note_id}``.

    Every field is optional and only the fields present in the request are
    changed. Any field that *is* supplied follows the same rules as in
    :class:`NoteCreate`.
    """

    title: Title | None = None
    body: Body | None = None

    @model_validator(mode="after")
    def _reject_explicit_nulls(self) -> "NoteUpdate":
        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(
                    f"{name} cannot be null; omit the field to leave it unchanged"
                )
        return self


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
