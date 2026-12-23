# Measure definitions

Every measure also has a description inside the Power BI model.

| Measure | Definition | Rule set by |
|---|---|---|
| Uptime | Share of the year a monitor was working | Company returns to the Environment Agency |
| Downtime adjustment | 100 x (1 - average uptime), in spills per overflow | Ofwat |
| Reported spills per overflow | Spills recorded per overflow + downtime adjustment | Ofwat |
| Share passing 90% | Overflows with uptime of 90% or more / overflows with spill data, rounded to one decimal | Environment Agency, from 2026 |
| Rating | Red below 95%, amber from 95% to 97.5%, green above 97.5% | Environment Agency, from 2026 |
| Days left | 36.5 - days offline this calendar year in the current outage | This project, from the 90% rule |
| Net gain | (Spills removed - spills revealed) / all overflows | This project |

**Spills removed** is the uptime regained x 100. **Spills revealed** is the uptime regained x the site's own yearly spill rate, because a working monitor records real spills. A monitor offline all year has no rate, so it is given the average for all sites.

Repairs are assumed to restore the typical uptime of a passing monitor (the median, 99.99%). Overflows that are being closed are left out of the ranking.

The Environment Agency also requires more than 99.5% of overflows to have spill data for green. Anglian met that in 2025 (99.7%), so the report does not model it.
