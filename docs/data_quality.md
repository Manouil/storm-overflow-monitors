# Data quality

## Checks against published figures (2025)

| Measure | Ours | Published | Result |
|---|---|---|---|
| Storm overflows | 1,442 | 1,442 | Matches |
| Average uptime | 96.3% | 96.3% | Matches |
| Spills added for downtime, per overflow | 3.70 | 3.70 | Matches |
| Spills recorded by monitors | 17,322 | 17,325 | Differs by 3 |
| Overflows at 90% uptime or more, out of all overflows | 91.7% | 91.7% | Matches |
| Recorded spills per overflow with data | 12.0 | 12.0 | Matches |
| Ofwat payment | £9.73 million | £9.76 million | Differs by 0.03 |

The 2026 rule divides by overflows with spill data (1,438 of 1,442), so the report shows 92.0% passing for the same year.

## Which version of the 2025 return

After quality checks by the Environment Agency, Anglian Water resubmitted its 2025 return, and the file was reissued in August 2026. Spill counts changed at 103 sites, adding 543 spills, and uptime changed at 16. No monitor moved across the 90% line. The Rivers Trust copy still has the first version, which adds up to 16,779. This project uses the reissued file for Anglian Water, and the Rivers Trust copy for locations, other years and other companies.

## What was corrected or left out

| What is in the data | What we did |
|---|---|
| Site IDs changed in 2024 | Linked old and new IDs using the 2024 file, which has both |
| Two companies gave 2023 uptime as 0 to 1, not 0 to 100 | Converted to 0 to 100 |
| 127 of Welsh Water's 2023 rows, from one of its source files, also used 0 to 1 | Scale worked out per source file. This raised its 2023 average from 86.3% to 91.3% |
| One 2024 uptime value is above 100% | Capped at 100% |
| 131 Anglian overflows have no uptime in 2023, because their permits were being withdrawn | Left out |
| The start year changed meaning in 2025, from the first year with data to the first full year | Used the 2024 values |
| The same reason is spelled in different ways | Made consistent |

## Why 2023 is not compared with later years

The guide to the 2023 return says uptime counts from the day a monitor was installed. So a monitor installed in December could show 100% after a few weeks. 381 of Anglian Water's 1,432 monitors, 27%, were installed in 2023. The averages for that year are not comparable with 2024 and 2025, so the report starts in 2024. 2023 is only used to see whether monitors that failed one year failed again the next.

## Site returns and published uptime

Uptime comes from two places. The site returns are the only source for individual monitors, so everything by site or type of site uses them. For ranking companies, the project uses the uptime each one reported to Ofwat. The two are close for most, but not for Welsh Water (97.9% in the returns, 93.7% published) and Wessex (98.8% and 96.9%). Ofwat's figure counts overflows without a working monitor as 0%.

## The live feed is not used

Anglian Water also publishes a live feed of its overflows. An earlier version of this project used it to list offline monitors. Anglian Water's notes on the feed say that offline status is not kept up to date there, and that the verified position is in the annual return. So the list was removed.

## Things to keep in mind

- Figures by type of site cover nine other companies. Hafren Dyfrdwy gives no site types, and Welsh Water gives one for only 122 of its 2,266 overflows.
- Reasons cannot be compared over time. In 2023, 97% of Anglian Water's failing monitors were recorded as communications failures. Power failures first appear in 2025.
- Monitors that failed one year had higher odds of failing the next: 2.7 times in 2024 and 8.2 times in 2025.
- The prediction test covers one year. The gap between the simple rule and the random forest is one monitor, which is within chance.
