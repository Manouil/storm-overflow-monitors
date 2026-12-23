# Which storm overflow monitors should be fixed first?

Anglian Water reported **15.71 spills per storm overflow** for 2025-26, the lowest in the sector. **3.70 of those were not recorded spills.** Ofwat counts an overflow as spilling 100 times a year for any time its monitor is offline.

This project uses public data to show where that downtime comes from, which repairs matter most, and what they would achieve.

## What it found

- **Anglian fell from 2nd to 8th of 11 companies for monitor uptime between 2023 and 2025.** Its uptime slipped from 96.9% to 96.3%, while every other company improved.
- **The gap is on the sewer network.** Those monitors are 32% of sites but 68% of downtime. In 2025 they were offline 7.7% of the time, against an average of 3.9% at other companies.
- **Power is the reason to look into first.** It is given for 35% of Anglian's failing monitors, and 3% elsewhere.
- **46 repairs would move the 2026 uptime rating from red to amber**, and 83 would reach green, based on 2025 figures.
- **A simple rule beat machine learning.** Checking last year's 50 worst monitors finds 26 of the next year's failures. A random forest finds 25, a logistic regression 23, and chance about 4.

These are patterns in the data, not proof of cause.

## How it works

```
public data  ->  data/raw  ->  silver tables  ->  gold star schema  ->  Power BI report
                 (as is)       (cleaned)          (dimensions, facts)
```

| Folder | What is in it |
|---|---|
| `src/monitors` | Download, regulator rules, pipeline and cause analysis |
| `sql` | Cleaning (silver) and star schema (gold), run with DuckDB |
| `powerbi` | Power BI project, saved as text so changes can be reviewed |
| `tests` | The regulators' rules, known data faults, and checks against published figures |
| `docs` | [Memo](docs/memo.md), [measure definitions](docs/measures.md), [data quality](docs/data_quality.md) |

The pipeline recalculates four published figures from site records and has to match them before the results are used.

## Run it

```
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
python -m monitors.download
python -m monitors.pipeline
python -m monitors.drivers
pytest
```

To see the report, open `powerbi/StormOverflowMonitors.pbip` in Power BI Desktop and click Refresh. It reads the tables in `data/gold` from this repository. To use your own run instead, set the `DataFolder` parameter to your local `data\gold\` folder.

## Limits

- Repairs are assumed to bring a monitor back to normal uptime for a full year.
- Reasons for downtime are reported by the companies, who may not use the categories in the same way. Anglian recorded no power failures before 2025.
- The live feed is only used as a list to check. Four monitors it showed as offline in 2025 were reported at 99.7% uptime or more that year.
- The 2025 rating applies the 2026 rule to 2025 data, to show where things stood. It is not an official rating.

## Sources

- Storm overflow annual returns 2023 to 2025: Environment Agency and Natural Resources Wales data, published by The Rivers Trust
- Annual Performance Report 2025-26 and live storm overflow feed: Anglian Water, through Stream (CC BY 4.0)
- [Environment Agency performance assessment method, 2026 to 2030](https://www.gov.uk/government/publications/water-and-sewerage-companies-epa-methodology-for-2026-to-2030)
- [Environment Agency data report for Anglian Water, 2025](https://www.gov.uk/government/publications/water-and-sewerage-companies-in-england-environmental-performance-report-2025/anglian-water-epa-data-report-2025)

This is an independent project and is not connected to Anglian Water.
