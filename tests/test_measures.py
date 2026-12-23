"""The regulators' rules, checked on small examples worked out by hand."""

import pandas as pd
import pytest

from monitors import measures


def make_sites(uptimes, spills=None, reasons=None):
    count = len(uptimes)
    spills = spills if spills is not None else [0.0] * count
    return pd.DataFrame({
        "site_id": [f"S{i}" for i in range(count)],
        "uptime_pct": [float(u) for u in uptimes],
        "counted_spills": spills,
        "has_spill_data": [s is not None and not pd.isna(s) for s in spills],
        "downtime_reason": reasons or [None] * count,
    })


def test_adjustment_adds_100_spills_for_a_fully_unmonitored_year():
    assert measures.unmonitored_adjustment(pd.Series([100.0, 0.0])) == pytest.approx(50)
    assert measures.unmonitored_adjustment(pd.Series([100.0, 100.0])) == 0


def test_exactly_90_percent_passes():
    assert measures.share_passing(make_sites([90.0, 89.99])) == 50.0


def test_sites_without_spill_data_are_not_counted_in_the_share():
    assert measures.share_passing(make_sites([95, 0], spills=[3, float("nan")])) == 100.0


@pytest.mark.parametrize("share, colour", [(94.9, "Red"), (95.0, "Amber"), (97.5, "Amber"), (97.6, "Green")])
def test_rating_limits(share, colour):
    assert measures.rating(share) == colour


def test_worst_monitor_is_ranked_first_and_passing_ones_are_left_out():
    ranked = measures.rank_repairs(make_sites([99, 80, 20]), restored_uptime=100)
    assert ranked["site_id"].tolist() == ["S2", "S1"]
    assert ranked["net_gain"].iloc[0] == pytest.approx(80 / 3)


def test_gain_is_reduced_by_real_spills_the_monitor_would_now_record():
    # Average rate: 15 spills in 1.5 monitored years = 10 a year.
    # Full year for S0: 15 recorded + 10 x half a year = 20. Half a year regained reveals 10.
    ranked = measures.rank_repairs(make_sites([50, 100], spills=[15, 0]), restored_uptime=100)
    assert ranked["spills_removed"].iloc[0] == pytest.approx(50)
    assert ranked["spills_revealed"].iloc[0] == pytest.approx(10)


def test_a_few_wet_weeks_do_not_push_a_mostly_offline_monitor_down_the_list():
    # S0 worked for 7% of the year and caught 11 spills. It must still rank above a monitor at 60%.
    sites = make_sites([7, 60] + [100] * 50, spills=[11, 2] + [10] * 50)
    assert measures.rank_repairs(sites, restored_uptime=100)["site_id"].tolist() == ["S0", "S1"]


def test_monitor_offline_all_year_is_ranked_but_a_closing_overflow_is_not():
    sites = make_sites([0, 0, 100], spills=[float("nan"), float("nan"), 5],
                       reasons=["Sensor failure / issue", "No longer operational as an overflow - permit revoked", None])
    ranked = measures.rank_repairs(sites, restored_uptime=100)
    assert ranked["site_id"].tolist() == ["S0"]
    assert ranked["adds_to_total"].tolist() == [1]


def test_repairs_needed_is_the_smallest_number_that_works():
    sites = make_sites([99] * 90 + [50] * 10)
    ranked = measures.rank_repairs(sites, restored_uptime=100)
    needed = measures.repairs_needed(sites, ranked, "Amber")
    assert needed == 5
    assert measures.rating(measures.share_after_repairs(sites, ranked, needed - 1)) == "Red"


@pytest.mark.parametrize("used, left", [(0, 36), (36.4, 0), (300, 0)])
def test_days_until_fail(used, left):
    assert measures.days_until_fail(used) == left
