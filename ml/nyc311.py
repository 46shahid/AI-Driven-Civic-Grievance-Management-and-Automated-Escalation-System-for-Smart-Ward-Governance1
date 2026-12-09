"""Load and clean NYC 311 service requests.

Accepts both the API export (field names such as ``created_date``) and the website
export (display names such as ``Created Date``).
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

DUPLICATE_RE = re.compile(r"\bduplicate\b", re.IGNORECASE)
NYC_LAT = (40.45, 40.95)
NYC_LON = (-74.30, -73.65)


def normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [re.sub(r"[^a-z0-9]+", "_", c.strip().lower()).strip("_") for c in df.columns]
    return df


def load(path: str, nrows: int | None = None) -> pd.DataFrame:
    """Read a 311 CSV (plain or .gz) and return a clean, time-sorted frame.

    Added columns: ``is_duplicate`` (agency closed it as a duplicate),
    ``resolution_hours`` (closed - created, NaN if open or invalid).
    """
    df = normalise_columns(pd.read_csv(path, nrows=nrows, low_memory=False, dtype=str))
    need = {"created_date", "closed_date", "agency", "complaint_type", "latitude", "longitude"}
    missing = need - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns {sorted(missing)}; found {sorted(df.columns)}")

    for col in ("created_date", "closed_date"):
        df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed")
    for col in ("latitude", "longitude"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in ("descriptor", "location_type", "incident_zip", "incident_address",
                "community_board", "borough", "status", "resolution_description"):
        if col not in df.columns:
            df[col] = np.nan

    n0 = len(df)
    df = df.dropna(subset=["created_date", "latitude", "longitude"])
    df = df[df.latitude.between(*NYC_LAT) & df.longitude.between(*NYC_LON)]

    hours = (df.closed_date - df.created_date).dt.total_seconds() / 3600.0
    df["resolution_hours"] = hours.where(hours >= 0)
    df.loc[df.resolution_hours.isna(), "closed_date"] = pd.NaT  # drop impossible closures
    df["is_duplicate"] = df.resolution_description.fillna("").str.contains(DUPLICATE_RE).astype(int)

    for col in ("complaint_type", "descriptor", "agency", "location_type", "community_board", "incident_address"):
        df[col] = df[col].fillna("Unknown").str.strip().str.upper()
    df = df.sort_values("created_date", kind="mergesort").reset_index(drop=True)
    df.attrs["rows_read"] = n0
    df.attrs["rows_kept"] = len(df)
    return df
