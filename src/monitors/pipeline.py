"""Build the silver and gold layers, check them against published figures, export for Power BI.

    python -m monitors.pipeline
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from monitors import measures

DATA, SQL = Path(__file__).resolve().parents[2] / "data", Path(__file__).resolve().parents[2] / "sql"
RAW, GOLD, REFERENCE = DATA / "raw", DATA / "gold", DATA / "reference"
EXPORTS = [
    "dim_year", "dim_site_type", "dim_company", "dim_site", "dim_scenario",
    "fact_site_year", "fact_company_year", "fact_published_uptime", "fact_reason", "fact_turnover", "fact_map",
    "fact_spill_figure", "fact_repair", "fact_repair_plan", "data_check",
]


def build(db: duckdb.DuckDBPyConnection) -> None:
    db.execute("SET VARIABLE raw = ?", [RAW.as_posix()])
    db.execute("SET VARIABLE reference = ?", [REFERENCE.as_posix()])
    for script in sorted(SQL.glob("*.sql")):
        db.execute(script.read_text(encoding="utf-8"))

    sites = sites_in(db, 2025)
    typical = sites.loc[sites["uptime_pct"] >= measures.PASS_MARK, "uptime_pct"].median()
    repairs = measures.rank_repairs(sites, restored_uptime=typical)
    plan = measures.repair_plan(sites, repairs)
    columns = ["site_id", "repair_rank", "uptime_pct", "downtime_reason", "status", "net_gain"]
    tables = {
        "fact_repair": repairs[columns],
        "fact_repair_plan": plan,
        "dim_scenario": scenarios(plan),
        "fact_spill_figure": spill_figure(sites),
        "data_check": run_checks(db, sites),
    }
    for name, frame in tables.items():
        db.register("frame", frame)
        db.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM frame")
        db.unregister("frame")


def sites_in(db: duckdb.DuckDBPyConnection, year: int) -> pd.DataFrame:
    return db.execute("SELECT * FROM fact_site_year WHERE year = ? ORDER BY site_id", [year]).df()


def scenarios(plan: pd.DataFrame) -> pd.DataFrame:
    """The numbers worth comparing in the report, worked out from the plan."""
    first = lambda column, target: measures.first_to_reach(plan, column, target)
    rows = [
        (0, "0: as it was"),
        (first("average_uptime", measures.PAYMENT_THRESHOLD[2025]), "97% average uptime (Ofwat, 2025-26)"),
        (first("average_uptime", measures.PAYMENT_THRESHOLD[2029]), "98% average uptime (Ofwat, 2029-30)"),
        (first("status", "Amber"), "amber (Environment Agency)"),
        (first("status", "Green"), "green (Environment Agency)"),
    ]
    return pd.DataFrame([(n, label if n == 0 else f"{n}: {label}") for n, label in rows], columns=["repairs", "scenario"])


def spill_figure(sites: pd.DataFrame) -> pd.DataFrame:
    """The reported figure in three parts: recorded, and added for downtime with and without an effect on payment."""
    average = sites["uptime_pct"].mean()
    added, paid = measures.unmonitored_adjustment(sites["uptime_pct"]), measures.adjustment_in_payment(average)
    return pd.DataFrame([
        ("Recorded by monitors", 1, sites["counted_spills"].sum() / len(sites)),
        ("Added for downtime, no effect on payment", 2, added - paid),
        ("Added for downtime, lowers payment", 3, paid),
    ], columns=["component", "sort_order", "spills_per_overflow"])


def run_checks(db: duckdb.DuckDBPyConnection, sites: pd.DataFrame) -> pd.DataFrame:
    """Compare our numbers with the ones Anglian Water and the Environment Agency published."""
    def published(line: str, attribute: str = "Performance level%") -> float:
        return db.execute("SELECT value FROM silver_performance_report WHERE line = ? AND attribute LIKE ?", [line, attribute]).fetchall()[0][0]

    uptime, spills = sites["uptime_pct"], sites["counted_spills"]
    report, agency = "Anglian report, line ", "Environment Agency report, 2025"
    rows = [  # measure, ours, published, largest difference allowed, decimals shown, source
        ("Storm overflows", len(sites), published("3E.10"), 0, 0, report + "3E.10"),
        ("Average uptime (%)", uptime.mean(), 100 * published("3E.11"), 0.05, 1, report + "3E.11"),
        ("Spills added for downtime, per overflow", measures.unmonitored_adjustment(uptime), published("3E.13"), 0.005, 2, report + "3E.13"),
        ("Spills recorded by monitors", spills.sum(), published("3E.9"), 5, 0, report + "3E.9"),
        ("Overflows at 90% uptime or more (%)", 100 * (uptime >= measures.PASS_MARK).mean(), 91.7, 0.05, 1, agency),
        ("Recorded spills per overflow with data", spills.mean(), 12.0, 0.05, 1, agency),
        ("Ofwat payment (million pounds)", measures.payment(spills.sum() / len(sites), uptime.mean()), published("3A.23", "Outperformance%"), 0.05, 2, report + "3A.23"),
    ]
    checks = pd.DataFrame(rows, columns=["measure", "ours", "published", "allowed", "decimals", "source"])
    checks["passes"] = (checks["ours"] - checks["published"]).abs() <= checks["allowed"] + 1e-9
    for column in ("ours", "published"):
        checks[f"{column}_shown"] = [f"{value:,.{places}f}" for value, places in zip(checks[column], checks["decimals"])]
    gap = (checks["ours"] - checks["published"]).abs()
    checks["result"] = ["Matches" if a == b else f"Differs by {g:,.{places}f}" for a, b, g, places in zip(checks["ours_shown"], checks["published_shown"], gap, checks["decimals"])]
    return checks


def stop_if_wrong(db: duckdb.DuckDBPyConnection) -> None:
    if not db.table("data_check").df()["passes"].all():
        raise SystemExit("Stopped: a figure is too far from the published one. Nothing was exported.")


def export(db: duckdb.DuckDBPyConnection) -> None:
    GOLD.mkdir(parents=True, exist_ok=True)
    for table in EXPORTS:
        frame = db.table(table).df()
        flags = frame.select_dtypes("bool").columns  # Power BI reads 1/0 more reliably than True/False
        frame.astype({flag: int for flag in flags}).to_csv(GOLD / f"{table}.csv", index=False)


def main() -> None:
    with duckdb.connect() as db:
        build(db)
        print(db.table("data_check").df()[["measure", "ours_shown", "published_shown", "result"]].to_string(index=False))
        stop_if_wrong(db)
        export(db)


if __name__ == "__main__":
    main()
