"""The cleaning steps, checked on the raw files. Skipped where the raw files have not been downloaded."""

import duckdb
import pandas as pd
import pytest

from monitors import drivers, pipeline

pytestmark = pytest.mark.skipif(not (pipeline.RAW / "annual_return_2025.csv").exists(), reason="run python -m monitors.download first")


@pytest.fixture(scope="module")
def db():
    with duckdb.connect() as connection:
        pipeline.build(connection)
        yield connection


def value(db, query):
    return db.execute(query).fetchall()[0][0]


def test_every_figure_is_close_enough_to_the_published_one(db):
    assert db.table("data_check").df()["passes"].all()


def test_every_anglian_2025_row_uses_the_revised_return(db):
    assert db.execute("SELECT COUNT(*), COUNT(*) FILTER (WHERE is_revised) FROM silver_site_year WHERE year = 2025 AND company = 'Anglian Water'").fetchall() == [(1442, 1442)]
    assert value(db, "SELECT COUNT(*) FROM silver_site_year WHERE is_revised AND company <> 'Anglian Water'") == 0


def test_missing_uptime_is_never_filled_in(db):
    assert value(db, "SELECT COUNT(*) FROM silver_site_year WHERE reported_uptime IS NULL AND uptime_pct IS NOT NULL") == 0
    assert value(db, "SELECT COUNT(*) FROM silver_site_year WHERE company = 'Anglian Water' AND year = 2023 AND uptime_pct IS NULL") == 131


def test_uptime_is_on_one_scale_for_every_company(db):
    assert value(db, "SELECT MIN(a) FROM (SELECT AVG(uptime_pct) a FROM silver_site_year GROUP BY company, year)") > 80
    assert value(db, "SELECT MAX(uptime_pct) FROM silver_site_year") == 100


def test_welsh_water_2023_fractions_are_converted(db):
    # 127 rows from one source file were 0-1. Left alone, they pulled the company average down by five points.
    assert value(db, "SELECT ROUND(AVG(uptime_pct), 1) FROM silver_site_year WHERE company LIKE 'Dwr%' AND year = 2023") == 91.3


def test_company_table_only_counts_sites_with_an_uptime(db):
    counted = value(db, "SELECT SUM(sites) FROM fact_company_year")
    assert counted == value(db, "SELECT COUNT(*) FROM silver_site_year WHERE year >= 2024 AND uptime_pct IS NOT NULL")


def test_each_site_appears_once_per_year(db):
    assert value(db, "SELECT COUNT(*) - COUNT(DISTINCT (year, site_id)) FROM fact_site_year") == 0


def test_most_2023_sites_link_to_their_new_id(db):
    linked = value(db, "SELECT COUNT(DISTINCT a.site_id) FROM fact_site_year a JOIN fact_site_year b USING (site_id) WHERE a.year = 2023 AND b.year = 2024")
    assert linked >= 1400


def test_committed_tables_are_what_the_code_builds(db, tmp_path, monkeypatch):
    committed = pipeline.GOLD
    monkeypatch.setattr(pipeline, "GOLD", tmp_path)
    pipeline.export(db)
    changed = [name for name in pipeline.EXPORTS if (tmp_path / f"{name}.csv").read_text() != (committed / f"{name}.csv").read_text()]
    assert changed == []


def test_committed_failure_analysis_is_what_the_code_builds(db):
    for name, table in drivers.results(db).items():
        committed = pd.read_csv(pipeline.GOLD / f"{name}.csv")
        pd.testing.assert_frame_equal(table.reset_index(drop=True), committed, check_dtype=False, rtol=1e-6)


@pytest.mark.parametrize("step", [pipeline, drivers])
def test_nothing_is_exported_when_a_figure_is_wrong(step, tmp_path, monkeypatch):
    monkeypatch.setattr(step, "GOLD", tmp_path)
    monkeypatch.setattr(pipeline.measures, "unmonitored_adjustment", lambda uptime: 100 - uptime.median())
    with pytest.raises(SystemExit):
        step.main()
    assert list(tmp_path.iterdir()) == []
