# Measure definitions

Every measure also has a description inside the Power BI model.

| Measure | Definition | Rule set by |
|---|---|---|
| Uptime | Share of the year a monitor was working | Company returns |
| Spills added for downtime | 100 x (1 - average uptime), in spills per overflow | Ofwat |
| Reported spills per overflow | Spills recorded per overflow + spills added for downtime | Ofwat |
| Spills that lower the payment | Percentage points of average uptime below 97% (2025-26) | Ofwat |
| Payment | £1.35 million x (target of 19.92 - recorded spills per overflow - spills that lower the payment) | Ofwat formula, rate set by the CMA |
| Share passing 90% | Overflows at 90% uptime or more / overflows with spill data, to one decimal | Environment Agency, from 2026 |
| Uptime status | Red below 95%, amber from 95% to 97.5%, green above 97.5% | Environment Agency, from 2026 |
| Downtime at other companies | Total downtime / total monitors, so every monitor counts equally | This project |
| Rank | Fall in reported spills per overflow if the monitor had kept working | This project |

**Payment** is in 2022-23 prices. The formula gives £9.73 million for 2025-26. Anglian Water reported £9.76 million. The gap is small enough to be rounding in the published rate. Ofwat's uptime threshold rises each year: 97%, 97.25%, 97.5%, 97.75%, then 98% in 2029-30.

**Rank.** Regaining a full year of uptime removes 100 spills, but a working monitor also records spills that were missed. Those are estimated at the average rate for all sites, about 12 a year. A site's own rate is not safe to use: 11 spills in 24 days would become 165 a year at a site that normally has about 10. The result is simple: the longest offline comes first.

A repaired monitor is assumed to reach the typical uptime of a passing one (the median, 99.98%). Overflows that are being closed are left out.

**The order only matters for Ofwat's figure.** For the Environment Agency, any 46 of the 117 failing monitors reach amber. Three of the longest offline reported no spill data, so they barely move that measure. Without them it takes 43.

The Environment Agency also requires more than 99.5% of overflows to have spill data for green. Anglian Water met that in 2025 (99.7%), so it is not modelled.
