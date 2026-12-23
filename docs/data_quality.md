# Data quality

## Checks against published figures (2025)

| Measure | Ours | Published | Result |
|---|---|---|---|
| Storm overflows | 1,442 | 1,442 | Matches |
| Average uptime | 96.3% | 96.3% | Matches |
| Downtime adjustment | 3.70 | 3.70 | Matches |
| Overflows at 90% uptime or more, out of all overflows | 91.7% | 91.7% | Matches |
| Monitored spills | 16,779 | 17,325 | **3.2% lower, reason not known** |

The 2026 rule divides by overflows with spill data (1,438), so the report shows 92.0% for the same year.

## Faults found and how they are handled

| Fault | What we did |
|---|---|
| Site IDs changed in 2024 | Linked old and new IDs using the 2024 file, which has both |
| Two companies gave 2023 uptime as 0 to 1, not 0 to 100 | Converted to 0 to 100 |
| Some 2024 uptime values are above 100% | Capped at 100% |
| 131 Anglian sites have no uptime in 2023 | Left out, never filled in |
| Install years in the 2025 file are one year later for almost every site | Used the 2024 values |
| The same reason is spelled with different capitals | Made consistent |
| The 2022 file has no site IDs, and a third of uptime values are missing | Not used |

## Things to keep in mind

- Reasons cannot be compared over time. In 2023, 97% of Anglian's failing monitors were recorded as communications failures. Power failures first appear in 2025.
- Sewer network monitors had the most downtime in all three years, but were clearly more likely to fail the 90% test only in 2023 and 2025.
- Failing one year raised the odds of failing the next year in both years tested, by about 2.7 times in 2024 and 8.2 times in 2025.
