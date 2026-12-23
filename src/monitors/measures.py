"""The two regulators' measures of monitor uptime, written once and used everywhere."""

from __future__ import annotations

import math

import pandas as pd

# Ofwat counts an overflow as spilling 100 times a year for the time it is unmonitored.
SPILLS_IF_UNMONITORED = 100
# The Environment Agency scores the share of overflows monitored at least 90% of the year (2026 on).
PASS_MARK = 90.0
AMBER_FROM, GREEN_ABOVE = 95.0, 97.5
DAYS_ALLOWED_OFFLINE = 365 * (100 - PASS_MARK) / 100


def unmonitored_adjustment(uptime_pct: pd.Series) -> float:
    """Ofwat: spills per overflow added because monitors were offline."""
    return SPILLS_IF_UNMONITORED * (1 - uptime_pct.mean() / 100)


def share_passing(sites: pd.DataFrame) -> float:
    """Environment Agency 2026 method: % of overflows with spill data that reach the pass mark."""
    counted = sites[sites["has_spill_data"]]
    return round(100 * float((counted["uptime_pct"] >= PASS_MARK).mean()), 1)


def rating(share: float) -> str:
    if share > GREEN_ABOVE:
        return "Green"
    return "Amber" if share >= AMBER_FROM else "Red"


def rank_repairs(sites: pd.DataFrame, restored_uptime: float) -> pd.DataFrame:
    """Order failing monitors by how much each repair lowers Ofwat's spill figure.

    A repaired monitor also records real spills it used to miss, so those are taken off the gain.
    A site's full-year spills are the ones it recorded, plus the average rate for the time it was
    offline. Stretching its own rate to a full year would be unsafe: a few wet weeks could look like
    hundreds of spills. Overflows that are being closed are left out because they will not be repaired.
    """
    closing = sites["downtime_reason"].fillna("").str.startswith("No longer operational")
    failing = sites[(sites["uptime_pct"] < PASS_MARK) & ~closing].copy()
    average_rate = sites["counted_spills"].sum() / (sites["uptime_pct"].sum() / 100)
    regained = (restored_uptime - failing["uptime_pct"]) / 100
    full_year_spills = failing["counted_spills"].fillna(0) + average_rate * (1 - failing["uptime_pct"] / 100)

    failing["spills_removed"] = regained * SPILLS_IF_UNMONITORED
    failing["spills_revealed"] = regained * full_year_spills
    failing["net_gain"] = (failing["spills_removed"] - failing["spills_revealed"]) / len(sites)
    failing = failing.sort_values(["net_gain", "site_id"], ascending=[False, True]).reset_index(drop=True)
    failing["repair_rank"] = failing.index + 1
    failing["cumulative_gain"] = failing["net_gain"].cumsum()
    # The regulator only counts overflows with spill data, so repairing a silent site adds to both sides.
    failing["adds_to_total"] = (~failing["has_spill_data"]).astype(int)
    return failing


def share_after_repairs(sites: pd.DataFrame, repairs: pd.DataFrame, number: int) -> float:
    """Environment Agency share if the top `number` repairs all reach the pass mark."""
    counted = sites[sites["has_spill_data"]]
    passing = int((counted["uptime_pct"] >= PASS_MARK).sum()) + number
    total = len(counted) + int(repairs["adds_to_total"].head(number).sum())
    return round(100 * passing / total, 1)


def repairs_needed(sites: pd.DataFrame, repairs: pd.DataFrame, colour: str) -> int:
    """Fewest repairs, taken in ranked order, that earn `colour`."""
    order = ["Red", "Amber", "Green"]
    for number in range(len(repairs) + 1):
        if order.index(rating(share_after_repairs(sites, repairs, number))) >= order.index(colour):
            return number
    raise ValueError(f"{colour} cannot be reached")


def days_until_fail(days_offline_this_year: float) -> int:
    """Whole days left before a monitor that stays offline misses the pass mark."""
    return max(0, math.floor(DAYS_ALLOWED_OFFLINE - days_offline_this_year))
