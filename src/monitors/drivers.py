"""Why do monitors fail, and can next year's failures be predicted?

    python -m monitors.drivers

Writes two small tables for the report. Results are associations, not proof of cause.
"""

from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from monitors.pipeline import GOLD, build, stop_if_wrong

FEATURES = ["downtime_before", "failed_before", "sewer_network", "pumping_station", "recording_from_2023", "recording_by_2019", "spills_before"]


def consecutive_years(db: duckdb.DuckDBPyConnection, year: int) -> pd.DataFrame:
    """Each site's state in `year`, next to what was known about it the year before."""
    pairs = db.execute(
        """
        SELECT now.site_id, now.uptime_pct < 90 AS failed, now.downtime_pct,
               before.downtime_pct AS downtime_before, before.uptime_pct < 90 AS failed_before,
               COALESCE(before.counted_spills, 0) AS spills_before,
               s.site_type, s.first_data_year
        FROM fact_site_year now
        JOIN fact_site_year before ON before.site_id = now.site_id AND before.year = now.year - 1
        JOIN dim_site s ON s.site_id = now.site_id
        WHERE now.year = ? ORDER BY now.site_id
        """,
        [year],
    ).df()
    pairs["sewer_network"] = pairs["site_type"] == "Sewer network"
    pairs["pumping_station"] = pairs["site_type"] == "Pumping station"
    pairs["recording_from_2023"] = pairs["first_data_year"] >= 2023
    pairs["recording_by_2019"] = pairs["first_data_year"] <= 2019
    flags = ["failed", "failed_before", "sewer_network", "pumping_station", "recording_from_2023", "recording_by_2019"]
    return pairs.astype({flag: int for flag in flags})


def odds_of_failing(pairs: pd.DataFrame) -> pd.DataFrame:
    """Logistic regression: each factor's effect on the odds of failing, holding the others fixed."""
    names = {
        "sewer_network": "On the sewer network (vs treatment works and other)",
        "pumping_station": "At a pumping station (vs treatment works and other)",
        "failed_before": "Failed the year before",
        "recording_from_2023": "First data in 2023 or later (vs 2020-22)",
        "recording_by_2019": "First data by 2019 (vs 2020-22)",
    }
    fit = smf.logit("failed ~ " + " + ".join(names), data=pairs).fit(disp=False)
    interval = np.exp(fit.conf_int())
    table = pd.DataFrame({"odds_ratio": np.exp(fit.params), "low": interval[0], "high": interval[1], "p_value": fit.pvalues})
    return table.loc[list(names)].rename(index=names).rename_axis("factor").reset_index()


def compare_predictions(train: pd.DataFrame, test: pd.DataFrame, picks: tuple[int, ...] = (50, 100)) -> pd.DataFrame:
    """Learn from one pair of years and test on the next, which the models never saw."""
    models = {
        "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
        "Random forest": RandomForestClassifier(400, min_samples_leaf=10, random_state=0),
    }
    scores = {"Last year's worst first": test["downtime_before"].to_numpy()}
    for name, model in models.items():
        scores[name] = model.fit(train[FEATURES].astype(float), train["failed"]).predict_proba(test[FEATURES].astype(float))[:, 1]
    rows = []
    for name, score in scores.items():
        ranked = test["failed"].to_numpy()[np.argsort(-score, kind="stable")]
        rows += [(name, n, int(ranked[:n].sum())) for n in picks]
    rows += [("Picking at random", n, round(n * test["failed"].mean(), 1)) for n in picks]
    return pd.DataFrame(rows, columns=["method", "sites_checked", "failures_found"])


def results(db: duckdb.DuckDBPyConnection) -> dict[str, pd.DataFrame]:
    year_2024, year_2025 = consecutive_years(db, 2024), consecutive_years(db, 2025)
    odds = pd.concat([odds_of_failing(year_2024).assign(year=2024), odds_of_failing(year_2025).assign(year=2025)], ignore_index=True)
    return {"fact_driver": odds, "fact_prediction": compare_predictions(year_2024, year_2025)}


def main() -> None:
    with duckdb.connect() as db:
        build(db)
        stop_if_wrong(db)
        tables = results(db)
    for name, table in tables.items():
        table.to_csv(GOLD / f"{name}.csv", index=False)
        print(table.round(3).to_string(index=False), end="\n\n")


if __name__ == "__main__":
    main()
