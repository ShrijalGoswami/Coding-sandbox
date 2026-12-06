"""Workspace path and size validation. Every path from the browser goes through here."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from ..config import Settings
from ..errors import ApiError

SEGMENT_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
RESERVED_TOP_LEVEL = {".tmp", "hidden_tests"}
MAX_DEPTH = 10


def validate_path(path: str, *, kind: str = "file") -> str:
    if not path or len(path) > 200 or "\\" in path or "\x00" in path or path.startswith("/"):
        raise ApiError(422, "invalid_path", f"Invalid {kind} path: {path!r}")
    parts = path.split("/")
    if len(parts) > MAX_DEPTH or any(p in {"", ".", ".."} or not SEGMENT_RE.match(p) for p in parts):
        raise ApiError(422, "invalid_path", f"Invalid {kind} path: {path!r}")
    if parts[0] in RESERVED_TOP_LEVEL:
        raise ApiError(422, "reserved_path", f"'{parts[0]}' is reserved by the sandbox")
    return str(PurePosixPath(path))


def validate_workspace(files: dict[str, str], folders: list[str], settings: Settings) -> list[str]:
    if len(files) > settings.max_files:
        raise ApiError(413, "workspace_too_large", f"A workspace can hold at most {settings.max_files} files.")
    if len(folders) > settings.max_folders:
        raise ApiError(413, "workspace_too_large", f"A workspace can hold at most {settings.max_folders} folders.")
    total = 0
    for path, content in files.items():
        validate_path(path)
        size = len(content.encode("utf-8"))
        if size > settings.max_file_bytes:
            raise ApiError(413, "file_too_large", f"{path} exceeds {settings.max_file_bytes // 1024} KB.")
        total += size
    if total > settings.max_workspace_bytes:
        raise ApiError(413, "workspace_too_large", f"Workspace exceeds {settings.max_workspace_bytes // 1024} KB.")
    clean_folders = sorted({validate_path(f, kind="folder") for f in folders})
    for path in files:
        for parent in PurePosixPath(path).parents:
            if str(parent) in files:
                raise ApiError(422, "invalid_path", f"{path} conflicts with file {parent}")
    for folder in clean_folders:
        if folder in files:
            raise ApiError(422, "invalid_path", f"{folder} is both a file and a folder")
    return clean_folders
