"""SYNTHETIC 311-style data for testing the pipeline only. Never report results from it.

Built-in structure: slower complaint types, higher agency backlog and night-time
creation raise resolution time; repeat reports near an open complaint are often
closed as duplicates.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TYPES = {  # type: (agency, median hours, descriptors)
    "STREET CONDITION": ("DOT", 60, ["POTHOLE", "CAVE-IN", "FAILED STREET REPAIR"]),
    "STREET LIGHT CONDITION": ("DOT", 90, ["STREET LIGHT OUT", "LAMPPOST DAMAGED"]),
    "MISSED COLLECTION": ("DSNY", 30, ["TRASH", "RECYCLING"]),
    "DIRTY CONDITION": ("DSNY", 45, ["TRASH", "LITTER"]),
    "SEWER": ("DEP", 20, ["CATCH BASIN CLOGGED", "SEWER BACKUP"]),
    "WATER SYSTEM": ("DEP", 12, ["LEAK", "HYDRANT RUNNING"]),
}


def make(n: int = 6000, seed: int = 0, start: str = "2025-01-01", days: int = 365) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    types = list(TYPES)
    t0 = pd.Timestamp(start)
    created = t0 + pd.to_timedelta(np.sort(rng.uniform(0, days * 24, n)), unit="h")
    rows = []
    open_until = []  # (lat, lon, type, closed_time) of recent complaints
    for i in range(n):
        ty = types[rng.integers(len(types))]
        agency, med, descs = TYPES[ty]
        if open_until and rng.random() < 0.15:  # repeat report near an earlier complaint
            lat0, lon0, ty0, _ = open_until[rng.integers(max(0, len(open_until) - 200), len(open_until))]
            ty = ty0; agency, med, descs = TYPES[ty]
            lat, lon = lat0 + rng.normal(0, 0.0003), lon0 + rng.normal(0, 0.0003)
            dup = rng.random() < 0.7
        else:
            lat, lon = 40.65 + rng.normal(0, 0.03), -73.95 + rng.normal(0, 0.03)
            dup = rng.random() < 0.02
        hour = created[i].hour
        backlog = sum(1 for r in rows[-300:] if r["agency"] == agency) / 50
        hours = med * np.exp(rng.normal(0, 0.8)) * (1.6 if hour < 7 or hour >= 20 else 1.0) * (1 + 0.3 * backlog)
        if dup:
            hours = rng.uniform(0.1, 3)
        closed = created[i] + pd.Timedelta(hours=hours)
        if closed > t0 + pd.Timedelta(days=days) and rng.random() < 0.8:
            closed = pd.NaT
        rows.append({
            "unique_key": str(100000 + i), "created_date": created[i].isoformat(),
            "closed_date": "" if pd.isna(closed) else closed.isoformat(),
            "agency": agency, "complaint_type": ty, "descriptor": descs[rng.integers(len(descs))],
            "location_type": "STREET", "incident_zip": "11201",
            "incident_address": f"{rng.integers(1, 400)} TEST STREET",
            "community_board": f"{rng.integers(1, 9):02d} BROOKLYN", "borough": "BROOKLYN",
            "latitude": lat, "longitude": lon, "status": "Closed" if not pd.isna(closed) else "Open",
            "resolution_description": "This complaint is a duplicate of a previous service request." if dup else "The issue was addressed.",
        })
        open_until.append((lat, lon, ty, closed))
    return pd.DataFrame(rows)
