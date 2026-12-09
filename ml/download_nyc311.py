"""Download NYC 311 service requests from NYC Open Data (Socrata API) to a gzip CSV.

Standard library only. Default slice: Brooklyn, year 2025, agencies DOT (streets),
DSNY (sanitation) and DEP (water and sewer), the civic-infrastructure complaints
closest to a ward grievance system.

Usage:
    python -m ml.download_nyc311
    python -m ml.download_nyc311 --borough QUEENS --start 2025-01-01 --end 2025-12-31
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://data.cityofnewyork.us/resource/erm2-nwe9.csv"
FIELDS = [
    "unique_key", "created_date", "closed_date", "agency", "complaint_type", "descriptor",
    "location_type", "incident_zip", "incident_address", "community_board", "borough",
    "latitude", "longitude", "status", "resolution_description",
]
PAGE = 50_000


def build_query(borough: str, start: str, end: str, agencies: list[str], offset: int) -> str:
    agency_list = ",".join(f"'{a}'" for a in agencies)
    where = (
        f"borough='{borough}' AND agency in({agency_list}) AND "
        f"created_date between '{start}T00:00:00' and '{end}T23:59:59'"
    )
    params = {
        "$select": ",".join(FIELDS),
        "$where": where,
        "$order": "unique_key",
        "$limit": str(PAGE),
        "$offset": str(offset),
    }
    return API + "?" + urllib.parse.urlencode(params)


def fetch(url: str, tries: int = 5) -> str:
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as resp:
                return resp.read().decode("utf-8")
        except Exception as exc:  # network hiccup: back off and retry
            wait = 5 * (attempt + 1)
            print(f"  request failed ({exc}); retrying in {wait}s", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"Could not download {url}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--borough", default="BROOKLYN")
    ap.add_argument("--start", default="2025-01-01")
    ap.add_argument("--end", default="2025-12-31")
    ap.add_argument("--agencies", default="DOT,DSNY,DEP")
    ap.add_argument("--out", default="data/nyc311.csv.gz")
    args = ap.parse_args(argv)

    agencies = [a.strip().upper() for a in args.agencies.split(",") if a.strip()]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    total, offset = 0, 0
    with gzip.open(out, "wt", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(FIELDS)
        while True:
            text = fetch(build_query(args.borough.upper(), args.start, args.end, agencies, offset))
            rows = list(csv.reader(io.StringIO(text)))
            body = rows[1:] if rows else []
            if not body:
                break
            writer.writerows(body)
            total += len(body)
            offset += PAGE
            print(f"  downloaded {total:,} rows")
            if len(body) < PAGE:
                break
    print(f"Saved {total:,} rows to {out}")


if __name__ == "__main__":
    main()
