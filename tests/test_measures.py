"""The regulators' rules, checked on small examples worked out by hand."""

import pandas as pd
import pytest

from monitors import measures


def make_sites(uptimes, spills=None, status=None):
    count = len(uptimes)
    spills = spills if spills is not None else [0.0] * count
    return pd.DataFrame({
        "site_id": [f"S{i}" for i in range(count)],
        "uptime_pct": [float(u) for u in uptimes],
        "counted_spills": spills,
        "has_spill_data": [not pd.isna(s) for s in spills],
        "status": status or ["Passed" if u >= 90 else "Still open" for u in uptimes],
    })


def test_adjustment_adds_100_spills_for_a_fully_unmonitored_year():
    # The mean uptime is 80, so 20 spills are added. (The median would give none.)
    assert measures.unmonitored_adjustment(pd.Series([100.0, 100.0, 40.0])) == pytest.approx(20)


@pytest.mark.parametrize("uptime, year, counted", [(96.3, 2025, 0.7), (97.0, 2025, 0), (99.0, 2025, 0), (97.0, 2029, 1.0)])
def test_payment_only_counts_downtime_below_the_threshold(uptime, year, counted):
    assert measures.adjustment_in_payment(uptime, year) == pytest.approx(counted)


def test_payment_follows_ofwats_formula():
    # 19.92 target - 10 recorded - 1 for being one point under 97% = 8.92 spills, at 1.35 million pounds each.
    assert measures.payment(recorded_spills=10, average_uptime=96) == pytest.approx(8.92 * 1.35)


def test_exactly_90_percent_passes():
    assert measures.share_passing(make_sites([90.0, 89.99])) == 50.0


def test_sites_without_spill_data_are_not_counted_in_the_share():
    assert measures.share_passing(make_sites([95, 0], spills=[3, float("nan")])) == 100.0


@pytest.mark.parametrize("share, colour", [(94.9, "Red"), (95.0, "Amber"), (97.5, "Amber"), (97.6, "Green")])
def test_status_limits(share, colour):
    assert measures.status(share) == colour


def test_longest_offline_is_ranked_first_and_passing_monitors_are_left_out():
    ranked = measures.rank_repairs(make_sites([99, 80, 20]), restored_uptime=100)
    assert ranked["site_id"].tolist() == ["S2", "S1"]
    assert ranked["net_gain"].iloc[0] == pytest.approx(80 / 3)


def test_gain_is_reduced_by_the_spills_a_working_monitor_would_have_recorded():
    # Average rate: 15 spills in 1.5 monitored years = 10 a year. Half a year regained removes 50 and reveals 5.
    ranked = measures.rank_repairs(make_sites([50, 100], spills=[15, 0]), restored_uptime=100)
    assert ranked["net_gain"].iloc[0] == pytest.approx((50 - 5) / 2)


def test_a_silent_monitor_is_ranked_but_a_closing_overflow_is_not():
    sites = make_sites([0, 0, 100], spills=[float("nan"), float("nan"), 5], status=["Still open", "Closing", "Passed"])
    ranked = measures.rank_repairs(sites, restored_uptime=100)
    assert ranked["site_id"].tolist() == ["S0"]
    assert ranked["adds_to_total"].tolist() == [1]


def test_plan_finds_the_smallest_number_that_works():
    # 90 of 100 pass. Five more give 95.0%, which is amber.
    sites = make_sites([99] * 90 + [50] * 10)
    plan = measures.repair_plan(sites, measures.rank_repairs(sites, restored_uptime=100))
    needed = measures.first_to_reach(plan, "status", "Amber")
    assert needed == 5
    assert plan["status"].iloc[needed - 1] == "Red"


def test_plan_payment_stops_rising_once_uptime_reaches_the_threshold():
    # Average uptime is 95%. One repair reaches 97.5%. The second only reveals more spills.
    sites = make_sites([100] * 18 + [50, 50], spills=[10.0] * 20)
    plan = measures.repair_plan(sites, measures.rank_repairs(sites, restored_uptime=100))
    assert plan["payment_change"].iloc[1] > 0
    assert plan["payment_change"].iloc[2] < plan["payment_change"].iloc[1]
    assert plan["reported_spills"].is_monotonic_decreasing
