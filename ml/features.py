"""Creation-time features for 311 complaints.

Every feature uses only information available at the moment the complaint is
created (no look-ahead): earlier complaints, and closures that happened before it.
The frame must be sorted by ``created_date``.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

EARTH_R = 6_371_000.0
# about 500 m cells at New York's latitude
CELL_LAT = 0.0045
CELL_LON = 0.0059


def _ts(s: pd.Series) -> np.ndarray:
    """Datetimes as float hours since epoch (NaT -> NaN)."""
    # Fix the unit first: pandas 3 may store microseconds, pandas 2 nanoseconds
    out = s.astype("datetime64[ns]").astype("int64").to_numpy().astype(float) / 3.6e12
    out[s.isna().to_numpy()] = np.nan
    return out


def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi, dl = p2 - p1, np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * EARTH_R * np.arcsin(np.sqrt(a))


def add_time_features(df: pd.DataFrame) -> pd.DataFrame:
    t = df.created_date
    df["hour"] = t.dt.hour
    df["dow"] = t.dt.dayofweek
    df["month"] = t.dt.month
    df["is_weekend"] = (df.dow >= 5).astype(int)
    df["is_night"] = ((df.hour < 7) | (df.hour >= 20)).astype(int)
    return df


def add_backlog(df: pd.DataFrame, by: list[str], name: str) -> pd.DataFrame:
    """Number of complaints in the same group still open at creation time."""
    created, closed = _ts(df.created_date), _ts(df.closed_date)
    out = np.zeros(len(df))
    for _, idx in df.groupby(by, sort=False).indices.items():
        c = np.sort(created[idx])
        cl = closed[idx]
        cl = np.sort(cl[~np.isnan(cl)])
        t = created[idx]
        out[idx] = np.searchsorted(c, t, "left") - np.searchsorted(cl, t, "left")
    df[name] = out
    return df


def add_recent_count(df: pd.DataFrame, by: list[str], days: float, name: str) -> pd.DataFrame:
    """Complaints in the same group created in the previous ``days`` days."""
    created = _ts(df.created_date)
    out = np.zeros(len(df))
    for _, idx in df.groupby(by, sort=False).indices.items():
        t = created[idx]  # already sorted, since df is
        out[idx] = np.arange(len(t)) - np.searchsorted(t, t - 24 * days, "left")
    df[name] = out
    return df


def add_neighbour_features(df: pd.DataFrame, window_days: float = 30.0, radius_m: float = 500.0) -> pd.DataFrame:
    """Features about earlier complaints of the same type nearby that are still open.

    nn_dist_m        distance to the nearest earlier, still-open, same-type complaint (radius_m if none)
    nn_hours         hours since that complaint was created (window if none)
    nn_same_desc     1 if it has the same descriptor
    nn_same_addr     1 if it has the same street address
    open_100/250/500 number of such open complaints within 100 / 250 / 500 m
    """
    n = len(df)
    lat, lon = df.latitude.to_numpy(), df.longitude.to_numpy()
    created, closed = _ts(df.created_date), _ts(df.closed_date)
    ctype = df.complaint_type.to_numpy()
    desc = df.descriptor.to_numpy()
    addr = df.incident_address.to_numpy()
    cy = np.floor(lat / CELL_LAT).astype(int)
    cx = np.floor(lon / CELL_LON).astype(int)

    cells: dict = defaultdict(list)
    for i in range(n):
        cells[(ctype[i], cy[i], cx[i])].append(i)
    cells = {k: np.asarray(v) for k, v in cells.items()}
    cell_times = {k: created[v] for k, v in cells.items()}

    win = 24.0 * window_days
    nn_dist = np.full(n, radius_m)
    nn_hours = np.full(n, win)
    same_desc = np.zeros(n, dtype=int)
    same_addr = np.zeros(n, dtype=int)
    o100 = np.zeros(n, dtype=int); o250 = np.zeros(n, dtype=int); o500 = np.zeros(n, dtype=int)

    for i in range(n):
        t = created[i]
        cand = []
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                key = (ctype[i], cy[i] + dy, cx[i] + dx)
                if key not in cells:
                    continue
                times = cell_times[key]
                lo = int(np.searchsorted(times, t - win, "left"))
                hi = int(np.searchsorted(times, t, "left"))  # strictly earlier complaints only
                if hi > lo:
                    cand.append(cells[key][lo:hi])
        if not cand:
            continue
        j = np.concatenate(cand)
        cj = closed[j]
        j = j[np.isnan(cj) | (cj > t)]  # still open at time t
        if len(j) == 0:
            continue
        d = haversine_m(lat[i], lon[i], lat[j], lon[j])
        o100[i] = int((d <= 100).sum()); o250[i] = int((d <= 250).sum()); o500[i] = int((d <= radius_m).sum())
        k = int(np.argmin(d))
        if d[k] <= radius_m:
            nn_dist[i] = d[k]
            nn_hours[i] = t - created[j[k]]
            same_desc[i] = int(desc[j[k]] == desc[i])
            same_addr[i] = int(addr[j[k]] == addr[i] and addr[i] != "UNKNOWN")
    df["nn_dist_m"] = nn_dist
    df["nn_hours"] = nn_hours
    df["nn_same_desc"] = same_desc
    df["nn_same_addr"] = same_addr
    df["open_100"], df["open_250"], df["open_500"] = o100, o250, o500
    return df


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """All creation-time features used by both experiments."""
    df = df.copy()
    df["cell"] = (np.floor(df.latitude / CELL_LAT).astype(int).astype(str) + "_" +
                  np.floor(df.longitude / CELL_LON).astype(int).astype(str))
    add_time_features(df)
    add_backlog(df, ["agency"], "backlog_agency")
    add_backlog(df, ["complaint_type"], "backlog_type")
    add_backlog(df, ["agency", "community_board"], "backlog_agency_board")
    add_recent_count(df, ["complaint_type", "cell"], 7, "recent_type_cell_7d")
    add_recent_count(df, ["community_board"], 1, "recent_board_24h")
    add_neighbour_features(df)
    return df
