"""
Ward assignment service.

Maps a complaint's GPS coordinates to the nearest ward centroid
(haversine distance). Returns None when no wards are configured, so the
rest of the pipeline keeps working on a fresh installation.
"""
from __future__ import annotations

import math
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.ward import Ward

EARTH_RADIUS_M = 6_371_000


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def find_ward(db: Session, latitude: float, longitude: float) -> Optional[Ward]:
    """Nearest ward by centroid distance, or None if no wards exist."""
    wards = db.query(Ward).all()
    if not wards:
        return None
    return min(wards, key=lambda w: haversine_m(latitude, longitude, w.center_latitude, w.center_longitude))


def ward_summary(db: Session) -> list[dict]:
    """Complaint load per ward: total, open, resolved and escalated counts."""
    from app.models.complaint import Complaint, ComplaintStatus

    open_states = [
        ComplaintStatus.SUBMITTED, ComplaintStatus.AI_ANALYZED, ComplaintStatus.ASSIGNED,
        ComplaintStatus.ACKNOWLEDGED, ComplaintStatus.IN_PROGRESS, ComplaintStatus.ESCALATED,
    ]
    rows = []
    for ward in db.query(Ward).order_by(Ward.ward_number).all():
        base = db.query(func.count(Complaint.id)).filter(Complaint.ward_id == ward.id)
        rows.append({
            "wardId": ward.id,
            "wardNumber": ward.ward_number,
            "name": ward.name,
            "zone": ward.zone,
            "total": base.scalar() or 0,
            "open": base.filter(Complaint.status.in_(open_states)).scalar() or 0,
            "resolved": db.query(func.count(Complaint.id)).filter(
                Complaint.ward_id == ward.id,
                Complaint.status.in_([ComplaintStatus.RESOLVED, ComplaintStatus.CLOSED]),
            ).scalar() or 0,
            "escalated": db.query(func.count(Complaint.id)).filter(
                Complaint.ward_id == ward.id, Complaint.status == ComplaintStatus.ESCALATED
            ).scalar() or 0,
        })
    return rows
