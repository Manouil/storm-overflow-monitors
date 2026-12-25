# Which storm overflow monitors should be fixed first?

Anglian Water reported **15.71 spills per storm overflow** for 2025-26, the lowest in the sector. **3.70 of those were not recorded spills.** Ofwat adds them for the time monitors were offline, as if an unmonitored overflow spilled 100 times a year.

This project uses public data to trace that downtime to individual monitors, and to work out what fixing it would change for each regulator.

**[Read the report (PDF, 5 pages)](docs/report.pdf)** or the [memo](docs/memo.md).

[![First page of the report: offline monitors added 3.70 of Anglian Water's 15.71 spills per overflow](docs/report.png)](docs/report.pdf)

## What it found

- **The gap is on the sewer network.** Those monitors are 32% of sites but had 68% of the downtime in 2025. They were offline 7.7% of the time, up from 4.5% in 2024. At other companies it fell from 5.5% to 3.6%.
- **Only part of the downtime costs money.** Ofwat's payments ignore downtime above 97% uptime. So 0.70 of the 3.70 counted, which took about £0.9 million off Anglian's reward of £9.76 million. About £0.8 million of that could have been won back, because working monitors also record more spills. (2022-23 prices)
- **The two regulators ask for different amounts of work.** Ofwat looks at total downtime, so on 2025 data restoring the 12 monitors that were offline longest would have reached its 97%. The Environment Agency counts how many monitors fail, so it would have taken 46 to turn its new uptime measure from red to amber.
- **Last year's list is not enough.** 82 of the 119 monitors that failed in 2025 had passed the year before. Fixing every 2024 failure would still have left 2025 in the red, at 94.4%. Every monitor has to stay under 36 days offline in the year, and the typical failing one was offline for 113.
- **A simple rule did as well as machine learning.** Checking the 50 worst monitors of 2024 finds 26 of the 2025 failures. A random forest finds 25, a logistic regression 23, and chance about 4.

These are patterns in the data, not proof of cause. The [memo](docs/memo.md) turns them into a recommendation.

## How it works

```
public data  ->  data/raw  ->  silver tables  ->  gold star schema  ->  Power BI report
                 (as is)       (cleaned)          (dimensions, facts)
```

| Folder | What is in it |
|---|---|
| `src/monitors` | Download, regulator rules, pipeline and failure analysis |
| `sql` | Cleaning (silver) and star schema (gold), run with DuckDB |
| `powerbi` | Power BI project, saved as text so changes can be reviewed |
| `tests` | The regulators' rules, the cleaning steps, and the figures quoted here |
| `docs` | [Report](docs/report.pdf), [memo](docs/memo.md), [measure definitions](docs/measures.md), [data quality](docs/data_quality.md) |

The pipeline recalculates seven published figures from site records. If any of them is too far out, it stops and exports nothing.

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

On Mac or Linux, activate with `source .venv/bin/activate`. GitHub runs the tests that work from the tables in `data/gold`. The ones that check the cleaning need the raw files, so they only run after a download.

To use the report itself, open `powerbi/StormOverflowMonitors.pbip` in Power BI Desktop and click Refresh. It reads the tables in `data/gold` from this repository. To use your own run instead, set the `DataFolder` parameter to your local `data\gold\` folder.

## Limits

- The red, amber and green results apply the 2026 rule to 2025 data. They are not official results.
- The "more working monitors" figures assume each one had worked normally all year and nothing else had failed.
- Companies choose the reason they give for downtime, and may not use the categories in the same way.
- The return shows what had been fixed when it was sent. It does not show what is working today.

## Sources

| Data | Publisher | Licence |
|---|---|---|
| Storm overflow annual returns, 2023 to 2025 | The Rivers Trust, from the Environment Agency, Dŵr Cymru Welsh Water and Hafren Dyfrdwy | [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) |
| [Anglian Water's revised 2025 return](https://environment.data.gov.uk/dataset/21e15f12-0df8-4bfc-b763-45226c16a8ac), August 2026 | Environment Agency | Open Government Licence |
| Annual Performance Report 2025-26 | Anglian Water, through Stream | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| 2025 uptime of the other companies | Each company's 2025-26 performance report | Figures quoted with their source |

Produced by The Rivers Trust. © Environment Agency copyright and/or database right 2024 and 2025. All rights reserved. © Dŵr Cymru/Welsh Water. © Hafren Dyfrdwy. The tables in `data/gold` are cleaned and combined from these sources, so they differ from the originals.

Rules:
- [Ofwat's storm overflow definition](https://webarchive.nationalarchives.gov.uk/ukgwa/20260602084938mp_/https://www.ofwat.gov.uk/wp-content/uploads/2025/03/Storm-overflows-%E2%80%93-FD-PC-definition.pdf), March 2025
- [Ofwat's performance report 2025-26](https://www.ofwat.gov.uk/wp-content/uploads/2026/10/Water-company-operational-performance-report-2025-26.pdf), page 35
- [Competition and Markets Authority final decision, volume 3](https://assets.publishing.service.gov.uk/media/69c5130d471d520038d0f692/Final_decision_volume_3.pdf), table 6.22, for the payment rate
- [Environment Agency assessment method, 2026 to 2030](https://www.gov.uk/government/publications/water-and-sewerage-companies-epa-methodology-for-2026-to-2030), section 2.6
- [Environment Agency data report for Anglian Water, 2025](https://www.gov.uk/government/publications/water-and-sewerage-companies-in-england-environmental-performance-report-2025/anglian-water-epa-data-report-2025)

This is an independent project and is not connected to Anglian Water.
