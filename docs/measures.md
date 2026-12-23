# Measure definitions

Every measure also has a description inside the Power BI model.

| Measure | Definition | Rule set by |
|---|---|---|
| Uptime | Share of the year a monitor was working | Company returns to the Environment Agency |
| Downtime adjustment | 100 x (1 - average uptime), in spills per overflow | Ofwat |
| Reported spills per overflow | Spills recorded per overflow + downtime adjustment | Ofwat |
| Share passing 90% | Overflows with uptime of 90% or more / overflows with spill data, rounded to one decimal | Environment Agency, from 2026 |
| Rating | Red below 95%, amber from 95% to 97.5%, green above 97.5% | Environment Agency, from 2026 |
| Days left | 36.5 - days shown as offline this calendar year in the current outage | This project, from the 90% rule |
| Net gain | (Spills removed - spills revealed) / all overflows | This project |

**Spills removed** is the uptime regained x 100. **Spills revealed** is the uptime regained x the site's expected spills in a full year, because a working monitor records real spills. Expected spills are the ones the site recorded, plus the average rate for the time it was offline.

An earlier version stretched each site's own rate to a full year. That failed for monitors that barely worked: 11 spills in 24 days became 165 a year at a site that normally has about 10. Two sites have a slightly negative gain, because they really do spill about 100 times a year.

Repairs are assumed to restore the typical uptime of a passing monitor (the median, 99.99%). Overflows that are being closed are left out of the ranking.

The Environment Agency also requires more than 99.5% of overflows to have spill data for green. Anglian met that in 2025 (99.7%), so the report does not model it.
