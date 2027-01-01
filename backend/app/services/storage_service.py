"""
Configurable object storage abstraction (Requirement #34).

STORAGE_PROVIDER=local   -> saves to LOCAL_UPLOAD_DIR, serves via /uploads static mount.
STORAGE_PROVIDER=supabase -> uploads to a Supabase Storage bucket via REST API.

If Supabase credentials are missing while STORAGE_PROVIDER=supabase, the
service automatically falls back to local storage instead of crashing.
"""
from __future__ import annotations

import logging
import re
import uuid
from pathlib import Path

import httpx

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger("civicai.storage")

ALLOWED_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
MAX_FILE_SIZE_BYTES = 8 * 1024 * 1024  # 8 MB


class UnsupportedFileError(Exception):
    pass


def uploads_path() -> Path:
    """LOCAL_UPLOAD_DIR; a relative path is taken from the backend folder."""
    return (Path(__file__).resolve().parents[2] / settings.LOCAL_UPLOAD_DIR).resolve()


def _local_dir() -> Path:
    base = uploads_path()
    base.mkdir(parents=True, exist_ok=True)
    return base


def validate_file(mime_type: str, size_bytes: int) -> None:
    if mime_type not in ALLOWED_MIME_TYPES:
        raise UnsupportedFileError(f"Unsupported file type: {mime_type}. Allowed: JPG, JPEG, PNG, WEBP.")
    if size_bytes > MAX_FILE_SIZE_BYTES:
        raise UnsupportedFileError("File too large. Maximum size is 8 MB.")


def sniff_image(content: bytes) -> tuple[str, str] | None:
    """(mime, extension) from the file signature, or None when it is not a supported image."""
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", ".jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp", ".webp"
    return None


def save_file(content: bytes, original_filename: str, mime_type: str) -> str:
    """Saves the file and returns a public/relative URL."""
    validate_file(mime_type, len(content))
    kind = sniff_image(content)
    if kind is None:
        raise UnsupportedFileError("The file is not a valid JPG, PNG or WEBP image.")
    mime_type, ext = kind
    unique_name = f"{uuid.uuid4().hex}{ext}"

    if settings.STORAGE_PROVIDER == "supabase" and settings.SUPABASE_URL and settings.SUPABASE_SERVICE_KEY:
        try:
            url = (
                f"{settings.SUPABASE_URL}/storage/v1/object/{settings.SUPABASE_BUCKET}/{unique_name}"
            )
            headers = {
                "Authorization": f"Bearer {settings.SUPABASE_SERVICE_KEY}",
                "Content-Type": mime_type,
            }
            with httpx.Client(timeout=15) as client:
                resp = client.post(url, headers=headers, content=content)
                resp.raise_for_status()
            return f"{settings.SUPABASE_URL}/storage/v1/object/public/{settings.SUPABASE_BUCKET}/{unique_name}"
        except Exception:
            pass  # fall through to local storage

    dest = _local_dir() / unique_name
    with open(dest, "wb") as f:
        f.write(content)
    return f"/uploads/{unique_name}"


def delete_file(url: str | None) -> None:
    """Remove a file this service stored. Any other URL is ignored."""
    name = (url or "").rsplit("/", 1)[-1]
    if not re.fullmatch(r"[0-9a-f]{32}\.(jpg|png|webp)", name):
        return
    if url == f"/uploads/{name}":
        (uploads_path() / name).unlink(missing_ok=True)
    elif settings.SUPABASE_URL and url == f"{settings.SUPABASE_URL}/storage/v1/object/public/{settings.SUPABASE_BUCKET}/{name}":
        try:
            httpx.delete(f"{settings.SUPABASE_URL}/storage/v1/object/{settings.SUPABASE_BUCKET}/{name}",
                         headers={"Authorization": f"Bearer {settings.SUPABASE_SERVICE_KEY}"}, timeout=15).raise_for_status()
        except httpx.HTTPError:
            logger.warning("Could not delete stored file %s", name)
