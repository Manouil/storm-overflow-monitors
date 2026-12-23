"""The built tables, checked against the published figures and the known faults in the raw files."""

import duckdb
import pytest

from monitors import measures, pipeline

pytestmark = pytest.mark.skipif(
    not (pipeline.RAW / "annual_return_2025.csv").exists(), reason="run python -m monitors.download first"
)

@pytest.fixture(scope="module")
def db():
    with duckdb.connect() as connection:
        pipeline.build(connection)
        yield connection


def value(db, query):
    return db.execute(query).fetchall()[0][0]


def test_headline_figures_match_what_was_published(db):
    checks = db.table("data_check").df().set_index("measure")["matches"]
    assert checks.drop("Monitored spills").all()


def test_known_difference_in_monitored_spills_is_still_there(db):
    # The site file is about 3% below the performance report. If this changes, update docs/data_quality.md.
    row = db.table("data_check").df().set_index("measure").loc["Monitored spills"]
    assert row["ours"] / row["published"] == pytest.approx(0.968, abs=0.002)


def test_missing_uptime_is_never_filled_in(db):
    assert value(db, "SELECT COUNT(*) FROM silver_site_year WHERE reported_uptime IS NULL AND uptime_pct IS NOT NULL") == 0
    assert value(db, "SELECT COUNT(*) FROM silver_site_year WHERE company = 'Anglian Water' AND year = 2023 AND uptime_pct IS NULL") == 131


def test_uptime_is_on_one_scale_for_every_company(db):
    lowest_average = value(db, "SELECT MIN(a) FROM (SELECT AVG(uptime_pct) a FROM silver_site_year GROUP BY company, year)")
    assert lowest_average > 80
    assert value(db, "SELECT MAX(uptime_pct) FROM silver_site_year") == 100


def test_welsh_water_2023_fractions_are_converted(db):
    # 122 rows from one source file were 0-1. Left alone, they pulled the company average down by five points.
    assert value(db, "SELECT ROUND(AVG(uptime_pct), 1) FROM silver_site_year WHERE company LIKE 'Dwr%' AND year = 2023") == 91.3


def test_live_feed_disagrees_with_the_annual_return(db):
    # These monitors showed as offline through late 2025 but were reported at almost 100% uptime.
    # This is why the report never says that a monitor in the live feed has failed.
    query = """SELECT MIN(f.uptime_pct) FROM fact_offline_now o JOIN fact_site_year f USING (site_id)
               WHERE f.year = 2025 AND o.status_start < TIMESTAMP '2025-12-15'"""
    assert value(db, query) > 99


def test_each_site_appears_once_per_year(db):
    assert value(db, "SELECT COUNT(*) - COUNT(DISTINCT (year, site_id)) FROM fact_site_year") == 0


def test_every_fact_has_a_matching_site(db):
    for table in ("fact_site_year", "fact_repair"):
        assert value(db, f"SELECT COUNT(*) FROM {table} f LEFT JOIN dim_site s USING (site_id) WHERE s.site_id IS NULL") == 0


def test_most_2023_sites_link_to_their_new_id(db):
    linked = value(db, "SELECT COUNT(DISTINCT a.site_id) FROM fact_site_year a JOIN fact_site_year b USING (site_id) WHERE a.year = 2023 AND b.year = 2024")
    assert linked >= 1400


def test_company_totals_agree_with_site_rows(db):
    from_sites = value(db, "SELECT SUM(downtime_pct) FROM fact_site_year WHERE year = 2025")
    from_company = value(db, "SELECT SUM(downtime_points) FROM fact_company_year WHERE year = 2025 AND company = 'Anglian Water'")
    assert from_sites == pytest.approx(from_company)


def test_repair_plan_turns_amber_at_46_and_green_at_83(db):
    plan = db.table("fact_repair_plan").df().set_index("repairs")["share_passing"].mul(100).round(1)
    assert [measures.rating(plan[n]) for n in (45, 46, 82, 83)] == ["Red", "Amber", "Amber", "Green"]


def test_most_urgent_offline_monitor_comes_first(db):
    offline = db.execute("SELECT * FROM fact_offline_now ORDER BY priority").df()
    under = offline[offline["state"] == "Under 36.5 days"]
    assert offline["state"].iloc[: len(under)].eq("Under 36.5 days").all()
    assert under["days_left"].is_monotonic_increasing
