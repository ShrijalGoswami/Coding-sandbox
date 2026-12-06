"""Application errors and the JSON error envelope.

Errors raised on purpose by the API are rendered as::

    {"error": {"code": "<machine_readable_code>", "message": "<human readable text>"}}

with the HTTP status of the exception class. Request validation failures are
left to FastAPI and keep its default ``422`` response (``{"detail": [...]}``).
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class ApiError(Exception):
    """Base class for errors that map to a specific HTTP response."""

    status_code: int = 400
    code: str = "bad_request"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NoteNotFoundError(ApiError):
    """The requested note does not exist (HTTP 404, code ``note_not_found``)."""

    status_code = 404
    code = "note_not_found"

    def __init__(self, note_id: int) -> None:
        super().__init__(f"Note {note_id} was not found.")
        self.note_id = note_id


class EndpointNotImplementedError(ApiError):
    """Placeholder for routes that are declared but not built yet (HTTP 501)."""

    status_code = 501
    code = "not_implemented"

    def __init__(self, endpoint: str) -> None:
        super().__init__(f"{endpoint} is not implemented yet.")


def error_body(code: str, message: str) -> dict[str, dict[str, str]]:
    """Build the standard error envelope."""
    return {"error": {"code": code, "message": message}}


async def handle_api_error(request: Request, exc: Exception) -> JSONResponse:
    """Render any :class:`ApiError` with the standard envelope."""
    if not isinstance(exc, ApiError):  # pragma: no cover - only registered for ApiError
        raise exc
    return JSONResponse(
        status_code=exc.status_code, content=error_body(exc.code, exc.message)
    )


def install_error_handlers(app: FastAPI) -> None:
    """Register the envelope renderer on ``app``."""
    app.add_exception_handler(ApiError, handle_api_error)
