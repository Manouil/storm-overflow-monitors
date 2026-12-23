"""Download the public source data and save it unchanged (the bronze layer).

    python -m monitors.download
"""

from __future__ import annotations

import hashlib
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pandas as pd
import requests

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"

RIVERS_TRUST = "https://services3.arcgis.com/Bb8lfThdhugyc4G3/ArcGIS/rest/services"
ANGLIAN_STREAM = "https://services-eu1.arcgis.com/XxS6FebPX29TRGDJ/arcgis/rest/services"
ENVIRONMENT_AGENCY = "https://environment.data.gov.uk/api/file/download"

# file name -> (ArcGIS feature service, filter)
LAYERS = {
    "annual_return_2023.csv": (f"{RIVERS_TRUST}/edm_2023_tidy_final", "1=1"),
    "annual_return_2024.csv": (f"{RIVERS_TRUST}/Storm_Overflow_EDM_Annual_Returns_2024", "1=1"),
    "annual_return_2025.csv": (f"{RIVERS_TRUST}/Event_Duration_Monitoring_Storm_Overflows_2025", "1=1"),
    # Section 3 of the report holds the performance commitments. The rest is finance and assets.
    "performance_report_2025_26.csv": (f"{ANGLIAN_STREAM}/14_07_2026_1808", "RAG_4_reference LIKE '3%'"),
}
# Anglian Water resubmitted its 2025 return and the Environment Agency reissued the file in August 2026.
# The Rivers Trust copy above still holds the first version, so Anglian's 2025 figures come from here.
REVISED = "annual_return_2025_anglian_revised.csv"
REVISED_ZIP = {"fileDataSetId": "c55e170e-3c75-49a5-8026-a961ff94c8e0", "fileName": "EDM_2025_Storm_Overflow_Annual_Return.zip"}
REVISED_COLUMNS = {
    "Unique ID": "UID",
    "Counted spills": "countedSpills",
    "EDM Operation - % of reporting period": "edmOperationPercent",
    "EDM Operation - Reporting %": "edmOperationReason",
    "EDM Operation - Action taken": "edmOperationAction",
}


def fetch_layer(service: str, where: str = "1=1") -> pd.DataFrame:
    """Return every row of layer 0 that matches `where`, following the paging."""
    http, url = requests.Session(), f"{service}/FeatureServer/0"

    def ask(address: str, **params) -> dict:
        reply = http.get(address, params={"f": "json", **params}, timeout=120).json()
        if "error" in reply:
            raise RuntimeError(f"{service}: {reply['error']}")
        return reply

    layer = ask(url)
    id_field = next(f["name"] for f in layer["fields"] if f["type"] == "esriFieldTypeOID")
    expected = ask(f"{url}/query", where=where, returnCountOnly="true")["count"]
    rows: list[dict] = []
    while len(rows) < expected:
        page = ask(f"{url}/query", where=where, outFields="*", returnGeometry="false", orderByFields=id_field,
                   resultOffset=len(rows), resultRecordCount=layer["maxRecordCount"])["features"]
        if not page:
            raise RuntimeError(f"{service}: got {len(rows)} of {expected} rows")
        rows += [feature["attributes"] for feature in page]
    return pd.DataFrame(rows)


def fetch_revised_return() -> pd.DataFrame:
    """Anglian Water's sheet from the Environment Agency's current 2025 file."""
    reply = requests.get(ENVIRONMENT_AGENCY, params=REVISED_ZIP, timeout=300)
    reply.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(reply.content)) as archive:
        workbook = next(name for name in archive.namelist() if "all water and sewerage companies" in name)
        sheet = pd.read_excel(io.BytesIO(archive.read(workbook)), sheet_name="Anglian Water", header=None)
    return tidy_revised_return(sheet)


def tidy_revised_return(sheet: pd.DataFrame) -> pd.DataFrame:
    """Find the header row, then keep the five columns that can change between versions."""
    top = next(i for i in range(len(sheet)) if sheet.iloc[i, 0] == "Unique ID")
    headers = [" ".join(str(header).split()) for header in sheet.iloc[top]]
    positions = {name: next(i for i, header in enumerate(headers) if header.startswith(start)) for start, name in REVISED_COLUMNS.items()}
    table = sheet.iloc[top + 1:, list(positions.values())].set_axis(list(positions), axis=1)
    return table[table["UID"].notna()]


def save(name: str, frame: pd.DataFrame) -> dict:
    """Write to a temporary name first, so a failed download never leaves half a file."""
    if frame.empty:
        raise RuntimeError(f"{name}: the source returned no rows")
    part = RAW / f"{name}.part"
    frame.to_csv(part, index=False)
    part.replace(RAW / name)
    print(f"{name}: {len(frame):,} rows")
    return {"file": name, "rows": len(frame), "downloaded": date.today().isoformat(), "sha256": hashlib.sha256((RAW / name).read_bytes()).hexdigest()}


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {name: pool.submit(fetch_layer, *source) for name, source in LAYERS.items()}
        jobs[REVISED] = pool.submit(fetch_revised_return)
        frames = {name: job.result() for name, job in jobs.items()}  # nothing is saved unless everything arrives
    pd.DataFrame([save(name, frame) for name, frame in frames.items()]).to_csv(RAW / "manifest.csv", index=False)


if __name__ == "__main__":
    main()
