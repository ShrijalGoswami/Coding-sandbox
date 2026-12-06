"""HTTP API for the notes service.

Routes stay thin: they validate input with the schemas in ``app/schemas.py``,
delegate persistence to ``NoteRepository`` (injected with
``Depends(get_repository)``) and report missing notes by raising
``NoteNotFoundError``, which ``app/errors.py`` renders as the standard error
envelope.
"""

from typing import Annotated

from fastapi import Depends, FastAPI, Response, status

from app.dependencies import get_repository
from app.errors import (
    EndpointNotImplementedError,
    NoteNotFoundError,
    install_error_handlers,
)
from app.repository import NoteRepository
from app.schemas import ErrorResponse, NoteCreate, NoteOut, NoteUpdate

app = FastAPI(
    title="Notes Service",
    version="0.1.0",
    description="Create, read, update and delete short text notes.",
)
install_error_handlers(app)

Repository = Annotated[NoteRepository, Depends(get_repository)]
NOT_FOUND: dict[int | str, dict[str, object]] = {
    404: {"model": ErrorResponse, "description": "Note not found"}
}


@app.get("/notes", response_model=list[NoteOut], summary="List notes")
def list_notes(repo: Repository) -> list[NoteOut]:
    """Return every note, oldest first."""
    return [NoteOut.from_record(record) for record in repo.list_all()]


@app.get(
    "/notes/{note_id}",
    response_model=NoteOut,
    responses=NOT_FOUND,
    summary="Get a note",
)
def get_note(note_id: int, repo: Repository) -> NoteOut:
    """Return one note, or 404 ``note_not_found`` if it does not exist."""
    # TODO: load the note through the repository; raise NoteNotFoundError if it is missing.
    raise EndpointNotImplementedError("GET /notes/{note_id}")


@app.post(
    "/notes",
    response_model=NoteOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a note",
)
def create_note(payload: NoteCreate, repo: Repository) -> NoteOut:
    """Create a note and return it with status 201."""
    # TODO: store the validated note through the repository and return it
    #       (validation rules belong in NoteCreate, app/schemas.py).
    raise EndpointNotImplementedError("POST /notes")


@app.patch(
    "/notes/{note_id}",
    response_model=NoteOut,
    responses=NOT_FOUND,
    summary="Update a note",
)
def update_note(note_id: int, payload: NoteUpdate, repo: Repository) -> NoteOut:
    """Change only the fields present in the request; 404 if the note does not exist."""
    # TODO: apply only the fields the client sent (validated by NoteUpdate);
    #       raise NoteNotFoundError if the note is missing.
    raise EndpointNotImplementedError("PATCH /notes/{note_id}")


@app.delete(
    "/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=NOT_FOUND,
    summary="Delete a note",
)
def delete_note(note_id: int, repo: Repository) -> Response:
    """Delete a note: 204 with an empty body, or 404 if it does not exist."""
    # TODO: delete through the repository and answer 204 with an empty body;
    #       raise NoteNotFoundError if the note does not exist (also on a repeated delete).
    raise EndpointNotImplementedError("DELETE /notes/{note_id}")
