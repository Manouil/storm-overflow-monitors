"""Download the public source data and save it unchanged (the bronze layer).

Every source is a public ArcGIS feature service, so one paging function covers
all of them. Files are saved as CSV with the source column names untouched.

Run from the project folder:
    python -m monitors.download            # everything
    python -m monitors.download --live     # only a snapshot of the live feed
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"

RIVERS_TRUST = "https://services3.arcgis.com/Bb8lfThdhugyc4G3/ArcGIS/rest/services"
ANGLIAN_LIVE = "https://services3.arcgis.com/VCOY1atHWVcDlvlJ/arcgis/rest/services"
ANGLIAN_STREAM = "https://services-eu1.arcgis.com/XxS6FebPX29TRGDJ/arcgis/rest/services"

ANNUAL_RETURNS = {
    2022: f"{RIVERS_TRUST}/Event_Duration_Monitoring_Storm_Overflows_2022_England_and_Wales",
    2023: f"{RIVERS_TRUST}/edm_2023_tidy_final",
    2024: f"{RIVERS_TRUST}/Storm_Overflow_EDM_Annual_Returns_2024",
    2025: f"{RIVERS_TRUST}/Event_Duration_Monitoring_Storm_Overflows_2025",
}
LIVE_FEED = f"{ANGLIAN_LIVE}/stream_service_outfall_locations_view"
PERFORMANCE_REPORT = f"{ANGLIAN_STREAM}/14_07_2026_1808"
# Section 3 of the report holds the performance commitments; the rest is finance and assets.
PERFORMANCE_REPORT_ROWS = "RAG_4_reference LIKE '3%'"


def fetch_layer(service: str, where: str = "1=1", session: requests.Session | None = None) -> pd.DataFrame:
    """Return every row of layer 0 that matches `where`, following the paging."""
    http = session or requests.Session()
    url = f"{service}/FeatureServer/0"

    layer = http.get(url, params={"f": "json"}, timeout=60).json()
    if "error" in layer:
        raise RuntimeError(f"{service}: {layer['error']}")
    page_size = layer["maxRecordCount"]
    id_field = next(f["name"] for f in layer["fields"] if f["type"] == "esriFieldTypeOID")

    rows: list[dict] = []
    while True:
        reply = http.get(
            f"{url}/query",
            params={
                "where": where,
                "outFields": "*",
                "returnGeometry": "false",
                "orderByFields": id_field,
                "resultOffset": len(rows),
                "resultRecordCount": page_size,
                "f": "json",
            },
            timeout=120,
        ).json()
        if "error" in reply:
            raise RuntimeError(f"{service}: {reply['error']}")
        page = [feature["attributes"] for feature in reply["features"]]
        rows.extend(page)
        if not page or not reply.get("exceededTransferLimit"):
            return pd.DataFrame(rows)


def save(frame: pd.DataFrame, name: str) -> Path:
    if frame.empty:
        raise RuntimeError(f"{name}: the source returned no rows")
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / name
    frame.to_csv(path, index=False)
    print(f"{path.name}: {len(frame):,} rows")
    return path


def download_live() -> Path:
    """Save one timestamped snapshot of the live feed."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    return save(fetch_layer(LIVE_FEED), f"live_{stamp}.csv")


def download_all() -> None:
    sources = {f"annual_return_{year}.csv": url for year, url in ANNUAL_RETURNS.items()}
    sources["performance_report_2025_26.csv"] = PERFORMANCE_REPORT
    filters = {"performance_report_2025_26.csv": PERFORMANCE_REPORT_ROWS}
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(lambda n=name, u=url: save(fetch_layer(u, filters.get(n, "1=1")), n)) for name, url in sources.items()]
        jobs.append(pool.submit(download_live))
        for job in jobs:
            job.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="only snapshot the live feed")
    if parser.parse_args().live:
        download_live()
    else:
        download_all()
