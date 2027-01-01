"""
Ward model (smart ward governance).

A ward is the smallest administrative unit of an Indian urban local body.
Each complaint is mapped to a ward from its GPS location so that SLA
performance, escalations and complaint load can be reported ward by ward.

For simplicity each ward is stored as a centroid plus an approximate radius;
complaints are assigned to the nearest ward centroid. A polygon boundary
(GeoJSON) can be stored in `boundary_geojson` for future point-in-polygon use.
"""
from datetime import datetime
from sqlalchemy import String, Integer, Float, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow
from app.core.database import Base


class Ward(Base):
    __tablename__ = "wards"

    id: Mapped[int] = mapped_column(primary_key=True)
    ward_number: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone: Mapped[str | None] = mapped_column(String(120), nullable=True)
    center_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    center_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    radius_meters: Mapped[float] = mapped_column(Float, default=2000)
    boundary_geojson: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
