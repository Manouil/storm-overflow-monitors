"""The two regulators' measures of monitor uptime, written once and used everywhere."""

from __future__ import annotations

import pandas as pd

# Ofwat counts an overflow as spilling 100 times a year for the time it is unmonitored,
# so each percentage point of uptime is worth one spill per overflow.
SPILLS_IF_UNMONITORED = 100
# Its payments ignore downtime above this uptime (calendar year: threshold).
PAYMENT_THRESHOLD = {2025: 97.0, 2026: 97.25, 2027: 97.5, 2028: 97.75, 2029: 98.0}
TARGET_2025 = 19.92         # Anglian Water's 2025 target, in spills per overflow
MILLION_POUNDS_PER_SPILL = 1.35  # Anglian Water's rate, in 2022-23 prices (CMA final decision, table 6.22)

# The Environment Agency scores the share of overflows monitored at least 90% of the year (2026 on).
PASS_MARK = 90.0
AMBER_FROM, GREEN_ABOVE = 95.0, 97.5


def unmonitored_adjustment(uptime_pct: pd.Series) -> float:
    """Ofwat: spills per overflow added because monitors were offline."""
    return SPILLS_IF_UNMONITORED * (1 - uptime_pct.mean() / 100)


def adjustment_in_payment(average_uptime: float, year: int = 2025) -> float:
    """Ofwat: the part of the adjustment that changes the company's payment."""
    return SPILLS_IF_UNMONITORED * max(0.0, PAYMENT_THRESHOLD[year] - average_uptime) / 100


def payment(recorded_spills: float, average_uptime: float) -> float:
    """Ofwat: 2025 payment in millions of pounds. Positive is a reward."""
    return MILLION_POUNDS_PER_SPILL * (TARGET_2025 - recorded_spills - adjustment_in_payment(average_uptime))


def share_passing(sites: pd.DataFrame) -> float:
    """Environment Agency 2026 method: % of overflows with spill data that reach the pass mark."""
    counted = sites[sites["has_spill_data"]]
    return round(100 * float((counted["uptime_pct"] >= PASS_MARK).mean()), 1)


def status(share: float) -> str:
    if share > GREEN_ABOVE:
        return "Green"
    return "Amber" if share >= AMBER_FROM else "Red"


def rank_repairs(sites: pd.DataFrame, restored_uptime: float) -> pd.DataFrame:
    """Order failing monitors by how much Ofwat's reported figure would fall if each had kept working.

    A working monitor also records spills that were missed. Those are taken off the gain, at the
    average rate for all sites. A site's own rate would be unsafe: a few wet weeks would look like
    hundreds of spills a year. Overflows that are being closed are left out.
    """
    failing = sites[(sites["uptime_pct"] < PASS_MARK) & (sites["status"] != "Closing")].copy()
    average_rate = sites["counted_spills"].sum() / (sites["uptime_pct"].sum() / 100)
    regained = (restored_uptime - failing["uptime_pct"]) / 100

    failing["uptime_gain"] = 100 * regained / len(sites)
    failing["spills_removed"] = regained * SPILLS_IF_UNMONITORED
    failing["spills_revealed"] = regained * average_rate
    failing["net_gain"] = (failing["spills_removed"] - failing["spills_revealed"]) / len(sites)
    failing = failing.sort_values(["net_gain", "site_id"], ascending=[False, True]).reset_index(drop=True)
    failing["repair_rank"] = failing.index + 1
    # The regulator only counts overflows with spill data, so a silent site joins both sides of the share.
    failing["adds_to_total"] = (~failing["has_spill_data"]).astype(int)
    return failing


def repair_plan(sites: pd.DataFrame, repairs: pd.DataFrame) -> pd.DataFrame:
    """What 2025 would have looked like with 0, 1, 2 ... more monitors kept working, in ranked order."""
    counted = sites[sites["has_spill_data"]]
    passing = int((counted["uptime_pct"] >= PASS_MARK).sum())
    plan = pd.DataFrame({"repairs": range(len(repairs) + 1)})

    def running_total(column: str) -> pd.Series:
        return pd.Series([0.0, *repairs[column].cumsum()])

    plan["share_passing"] = (100 * (passing + plan["repairs"]) / (len(counted) + running_total("adds_to_total"))).round(1)
    plan["status"] = plan["share_passing"].map(status)
    plan["average_uptime"] = sites["uptime_pct"].mean() + running_total("uptime_gain")
    plan["recorded_spills"] = (sites["counted_spills"].sum() + running_total("spills_revealed")) / len(sites)
    plan["reported_spills"] = plan["recorded_spills"] + SPILLS_IF_UNMONITORED * (1 - plan["average_uptime"] / 100)
    payments = [payment(recorded, uptime) for recorded, uptime in zip(plan["recorded_spills"], plan["average_uptime"])]
    plan["payment_change"] = pd.Series(payments) - payments[0]
    return plan


def first_to_reach(plan: pd.DataFrame, column: str, target: float | str) -> int:
    """Smallest number of repairs, in ranked order, that reaches `target`."""
    reached = plan[column] == target if isinstance(target, str) else plan[column] >= target
    if not reached.any():
        raise ValueError(f"{column} never reaches {target}")
    return int(plan.loc[reached, "repairs"].iloc[0])
