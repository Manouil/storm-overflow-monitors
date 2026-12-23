"""The figures quoted in the README and memo, recalculated from the tables in data/gold. Runs on GitHub too."""

import re

import pandas as pd
import pytest

from monitors import measures, pipeline


def gold(name):
    return pd.read_csv(pipeline.GOLD / f"{name}.csv")


@pytest.fixture(scope="module")
def sites():
    frame = gold("fact_site_year")
    return frame.assign(has_spill_data=frame["has_spill_data"].astype(bool))


@pytest.fixture(scope="module")
def plan():
    return gold("fact_repair_plan").set_index("repairs")


@pytest.fixture(scope="module")
def failing(sites):
    now = sites[(sites["year"] == 2025) & (sites["uptime_pct"] < measures.PASS_MARK)]
    return now.assign(days_offline=365 * now["downtime_pct"] / 100)


def downtime(year, site_type, anglian):
    rows = gold("fact_company_year").query("year == @year and site_type == @site_type and sites > 0")
    rows = rows[(rows["company"] == "Anglian Water") == anglian]
    return round(rows["downtime_points"].sum() / rows["sites"].sum(), 1)


def test_the_reported_figure_and_its_parts():
    assert gold("fact_spill_figure")["spills_per_overflow"].round(2).tolist() == [12.01, 3.00, 0.70]
    assert gold("fact_spill_figure")["spills_per_overflow"].sum() == pytest.approx(15.71, abs=0.005)


def test_what_downtime_cost(sites):
    now = sites[sites["year"] == 2025]
    cost = measures.MILLION_POUNDS_PER_SPILL * measures.adjustment_in_payment(now["uptime_pct"].mean())
    assert cost == pytest.approx(0.94, abs=0.005)


def test_sewer_network_downtime():
    assert [downtime(2024, "Sewer network", True), downtime(2025, "Sewer network", True)] == [4.5, 7.7]
    assert [downtime(2024, "Sewer network", False), downtime(2025, "Sewer network", False)] == [5.5, 3.6]
    ours = gold("fact_company_year").query("year == 2025 and company == 'Anglian Water'").set_index("site_type")[["sites", "downtime_points"]]
    assert (100 * ours.loc["Sewer network"] / ours.sum()).round().tolist() == [32, 68]


def test_plan_agrees_with_the_site_records(sites, plan):
    now = sites[sites["year"] == 2025].reset_index(drop=True)
    typical = now.loc[now["uptime_pct"] >= measures.PASS_MARK, "uptime_pct"].median()
    rebuilt = measures.repair_plan(now, measures.rank_repairs(now, typical)).set_index("repairs")
    pd.testing.assert_frame_equal(rebuilt, plan, check_dtype=False)


def test_the_table_in_the_memo(plan):
    rows = plan.loc[[0, 12, 46, 83]]
    assert rows["share_passing"].tolist() == [92.0, 92.6, 95.0, 97.6]
    assert rows["status"].tolist() == ["Red", "Red", "Amber", "Green"]
    assert rows["reported_spills"].round(2).tolist() == [15.71, 15.07, 13.97, 13.36]
    assert rows["payment_change"].round(1).tolist() == [0.0, 0.8, 0.6, 0.5]


def test_the_numbers_of_monitors_that_matter(plan):
    assert gold("dim_scenario")["repairs"].tolist() == [0, 12, 37, 46, 83]
    assert plan["payment_change"].idxmax() == 12
    assert [plan["status"][n] for n in (45, 82)] == ["Red", "Amber"]


def test_43_would_do_if_only_monitors_with_spill_data_were_chosen(sites):
    now = sites[(sites["year"] == 2025) & sites["has_spill_data"]]
    passing = (now["uptime_pct"] >= measures.PASS_MARK).sum()
    assert [measures.status(round(100 * (passing + n) / len(now), 1)) for n in (42, 43)] == ["Red", "Amber"]


def test_12_is_the_best_case_and_28_is_typical(sites):
    now = sites[sites["year"] == 2025]
    gains = (now["uptime_pct"].max() - gold("fact_repair")["uptime_pct"]) / len(now)
    short = measures.PAYMENT_THRESHOLD[2025] - now["uptime_pct"].mean()
    needed = [int((gains.sample(frac=1, random_state=seed).cumsum() < short).sum()) + 1 for seed in range(500)]
    assert pd.Series(needed).median() == pytest.approx(28, abs=1)
    assert min(needed) >= 12


def test_how_long_failing_monitors_were_offline(failing):
    assert round(failing["days_offline"].median()) == 113
    assert failing["days_offline"].between(36.5, 60).sum() == 26


def test_amber_allows_72_failures(sites):
    counted = int(sites[sites["year"] == 2025]["has_spill_data"].sum())
    assert [measures.status(round(100 * (counted - n) / counted, 1)) for n in (72, 73)] == ["Amber", "Red"]


def test_worst_monitors_of_one_year_fail_again_the_next(sites):
    uptime = sites.pivot(index="site_id", columns="year", values="uptime_pct")
    for before, now, again in ((2023, 2024, 11), (2024, 2025, 26)):
        pairs = uptime.dropna(subset=[before, now])
        assert (pairs.loc[pairs[before].nsmallest(50).index, now] < measures.PASS_MARK).sum() == again


def test_three_monitors_with_the_same_fault(sites):
    names = gold("dim_site").set_index("site_id")["site_name"]
    same = gold("fact_repair").query("uptime_pct > 6.6 and uptime_pct < 6.7")
    assert same["downtime_reason"].tolist() == ["Data transfer or storage"] * 3
    assert names[same["site_id"]].str.contains("OUNDLE|East Road").all()


def test_most_failures_are_new():
    turnover = gold("fact_turnover").query("year == 2025").set_index("status_before")["failed"]
    assert (turnover["Passed"], turnover.sum()) == (82, 119)


def test_fixing_every_2024_failure_would_still_have_left_2025_red(sites):
    before = sites[sites["year"] == 2024].set_index("site_id")["uptime_pct"]
    now = sites[sites["year"] == 2025].set_index("site_id")
    fixed = before.reindex(now.index) < measures.PASS_MARK
    counted = now["has_spill_data"] | fixed
    share = round(100 * ((now["uptime_pct"] >= measures.PASS_MARK) | fixed)[counted].mean(), 1)
    assert (share, measures.status(share)) == (94.4, "Red")


def test_open_and_resolved_faults():
    repairs = gold("fact_repair")
    assert (len(repairs), (repairs["status"] == "Still open").sum()) == (117, 27)
    assert (repairs["status"] == "Resolved in the year").sum() == 86
    still_open = repairs[repairs["status"] == "Still open"].merge(gold("dim_site"), on="site_id")
    assert (still_open["site_type"] == "Sewer network").sum() == 17
    still_open = repairs[repairs["status"] == "Still open"]["downtime_reason"].value_counts()
    assert (still_open["Data transfer or storage"], still_open["Power"]) == (11, 5)


def test_resolved_faults_that_failed_again():
    rows = gold("fact_turnover").query("status_before == 'Resolved in the year'").set_index("year")
    assert rows[["sites", "failed"]].values.tolist() == [[45, 3], [30, 16]]


def test_power_is_the_most_common_reason():
    reasons = gold("fact_reason")
    ours = reasons[reasons["company"] == "Anglian Water"].set_index("downtime_reason")["sites_below_90"]
    others = reasons[reasons["company"] != "Anglian Water"].groupby("downtime_reason")["sites_below_90"].sum()
    assert ours.idxmax() == "Power"
    assert [round(100 * group["Power"] / group.sum()) for group in (ours, others)] == [35, 3]


def test_anglian_is_7th_for_published_uptime():
    assert gold("fact_published_uptime").set_index("company").loc["Anglian Water"].tolist() == [96.3, 7]


def test_simple_rule_does_as_well_as_the_models():
    found = gold("fact_prediction").query("sites_checked == 50").set_index("method")["failures_found"]
    assert found.to_dict() == {"Last year's worst first": 26, "Random forest": 25, "Logistic regression": 23, "Picking at random": 4.1}


def test_odds_of_failing_again():
    odds = gold("fact_driver").query("factor == 'Failed the year before'").set_index("year")["odds_ratio"].round(1)
    assert odds.tolist() == [2.7, 8.2]


def test_every_table_the_report_reads_is_exported():
    model = (pipeline.DATA.parent / "powerbi").rglob("*.tmdl")
    needed = {name for path in model for name in re.findall(r'LoadCsv\("(\w+)\.csv"\)', path.read_text(encoding="utf-8"))}
    assert needed == {*pipeline.EXPORTS, "fact_driver", "fact_prediction"}
    assert all(len(gold(name)) > 0 for name in needed)


def test_sites_are_described_by_their_latest_return():
    assert (gold("dim_site")["last_return_year"] == 2025).sum() == len(gold("fact_map")) == 1442
    assert set(gold("fact_repair")["site_id"]) <= set(gold("dim_site")["site_id"])


def test_2023_is_not_compared_with_later_years():
    # That year's uptime was counted from installation. See docs/data_quality.md.
    assert gold("fact_company_year")["year"].unique().tolist() == [2024, 2025]
