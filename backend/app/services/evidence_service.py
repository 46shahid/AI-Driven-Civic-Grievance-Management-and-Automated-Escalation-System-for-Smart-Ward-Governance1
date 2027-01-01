"""Resolution evidence integrity check.

Compares a perceptual hash (dHash) of the officer's photo with the citizen's photo and with earlier
evidence. It catches a re-used photo. It does NOT judge whether the repair was done: that needs a
before/after model and labelled data this project does not have (see EXPERIMENTAL_DESIGN.md).
"""
from __future__ import annotations

import io

from sqlalchemy.orm import Session

from app.models.complaint_image import ComplaintImage
from app.models.resolution import Resolution
from app.services.ai_service import load_image_bytes

MAX_DISTANCE = 4  # of 64 bits


def dhash(image_url: str | None) -> str | None:
    """64-bit difference hash as hex, or None when the image cannot be read."""
    loaded = load_image_bytes(image_url)
    if not loaded:
        return None
    try:
        from PIL import Image, ImageOps
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(loaded[0]))).convert("L").resize((9, 8))
        px = list(img.tobytes())
    except Exception:
        return None
    bits = [px[r * 9 + c] > px[r * 9 + c + 1] for r in range(8) for c in range(8)]
    return f"{sum(b << i for i, b in enumerate(bits)):016x}"


def close_to(a: str | None, b: str | None) -> bool:
    return bool(a and b) and bin(int(a, 16) ^ int(b, 16)).count("1") <= MAX_DISTANCE


def check_evidence(db: Session, complaint_id: int, evidence_url: str | None) -> tuple[str, str | None]:
    """(result, hash). Results: no_evidence, unreadable, same_as_report, reused_evidence, no_reuse_found."""
    if not evidence_url:
        return "no_evidence", None
    h = dhash(evidence_url)
    if h is None:
        return "unreadable", None
    reports = db.query(ComplaintImage.storage_url).filter(ComplaintImage.complaint_id == complaint_id).all()
    if any(close_to(h, dhash(r.storage_url)) for r in reports):
        return "same_as_report", h
    earlier = db.query(Resolution.evidence_hash).filter(Resolution.complaint_id != complaint_id, Resolution.evidence_hash.isnot(None)).all()
    return ("reused_evidence" if any(close_to(h, r.evidence_hash) for r in earlier) else "no_reuse_found"), h
