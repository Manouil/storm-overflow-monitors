"""Build the silver and gold layers, check them against published figures, export for Power BI.

    python -m monitors.pipeline
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd

from monitors import measures

ROOT = Path(__file__).resolve().parents[2]
RAW, GOLD, SQL = ROOT / "data" / "raw", ROOT / "data" / "gold", ROOT / "sql"
EXPORTS = [
    "dim_year", "dim_site_type", "dim_company", "dim_site",
    "fact_site_year", "fact_company_year", "fact_reason", "fact_offline_now", "fact_map",
    "fact_spill_figure", "fact_repair", "fact_repair_plan", "data_check",
]


def latest_live_file() -> tuple[Path, datetime]:
    newest = max(RAW.glob("live_*.csv"))
    return newest, datetime.strptime(newest.stem, "live_%Y%m%dT%H%MZ")


def build(db: duckdb.DuckDBPyConnection) -> None:
    live, taken = latest_live_file()
    db.execute("SET VARIABLE raw = ?", [RAW.as_posix()])
    db.execute("SET VARIABLE live_file = ?", [live.as_posix()])
    db.execute("SET VARIABLE live_time = ?", [taken.isoformat()])
    for script in sorted(SQL.glob("*.sql")):
        db.execute(script.read_text(encoding="utf-8"))

    sites = sites_in(db, 2025)
    typical = sites.loc[sites["uptime_pct"] >= measures.PASS_MARK, "uptime_pct"].median()
    repairs = measures.rank_repairs(sites, restored_uptime=typical)
    columns = ["site_id", "repair_rank", "uptime_pct", "spills_removed", "spills_revealed", "net_gain", "cumulative_gain", "adds_to_total"]
    db.register("repairs", repairs[columns])
    db.execute("CREATE OR REPLACE TABLE fact_repair AS SELECT * FROM repairs")
    db.register("plan", repair_plan(sites, repairs))
    db.execute("CREATE OR REPLACE TABLE fact_repair_plan AS SELECT * FROM plan")
    db.register("checks", run_checks(db, sites))
    db.execute("CREATE OR REPLACE TABLE data_check AS SELECT * FROM checks")


def sites_in(db: duckdb.DuckDBPyConnection, year: int) -> pd.DataFrame:
    return db.execute("SELECT * FROM fact_site_year WHERE year = ? ORDER BY site_id", [year]).df()


def repair_plan(sites: pd.DataFrame, repairs: pd.DataFrame) -> pd.DataFrame:
    """What every possible number of repairs would achieve, from none to all."""
    return pd.DataFrame({
        "repairs": range(len(repairs) + 1),
        "share_passing": [measures.share_after_repairs(sites, repairs, n) / 100 for n in range(len(repairs) + 1)],
        "amber_from": measures.AMBER_FROM / 100,
        "green_above": measures.GREEN_ABOVE / 100,
    })


def run_checks(db: duckdb.DuckDBPyConnection, sites: pd.DataFrame) -> pd.DataFrame:
    """Compare our numbers with the ones Anglian Water and the regulator published."""
    def published(line: str) -> float:
        return db.execute(
            "SELECT value FROM silver_performance_report WHERE line = ? AND attribute LIKE 'Performance level%'", [line]
        ).fetchall()[0][0]

    rows = [
        ("Storm overflows", len(sites), published("3E.10"), 0, "Anglian report, line 3E.10"),
        ("Average uptime (%)", round(sites["uptime_pct"].mean(), 1), 100 * published("3E.11"), 0.05, "Anglian report, line 3E.11"),
        ("Downtime adjustment (spills per overflow)", round(measures.unmonitored_adjustment(sites["uptime_pct"]), 2), published("3E.13"), 0.005, "Anglian report, line 3E.13"),
        ("Overflows at 90% uptime or more (%)", round(100 * float((sites["uptime_pct"] >= 90).mean()), 1), 91.7, 0.05, "Environment Agency report"),
        ("Monitored spills", int(sites["counted_spills"].sum()), published("3E.9"), 0, "Anglian report, line 3E.9"),
    ]
    checks = pd.DataFrame(rows, columns=["measure", "ours", "published", "tolerance", "source"])
    decimals = [0, 1, 2, 1, 0]
    for column in ("ours", "published"):
        checks[f"{column}_shown"] = [f"{value:,.{places}f}" for value, places in zip(checks[column], decimals)]
    checks["matches"] = (checks["ours"] - checks["published"]).abs() <= checks["tolerance"] + 1e-9
    return checks


def export(db: duckdb.DuckDBPyConnection) -> None:
    GOLD.mkdir(parents=True, exist_ok=True)
    for table in EXPORTS:
        frame = db.table(table).df()
        flags = frame.select_dtypes("bool").columns  # Power BI reads 1/0 more reliably than True/False
        frame.astype({flag: int for flag in flags}).to_csv(GOLD / f"{table}.csv", index=False)


def main() -> None:
    with duckdb.connect() as db:
        build(db)
        export(db)
        print(db.table("data_check").df().to_string(index=False))


if __name__ == "__main__":
    main()
