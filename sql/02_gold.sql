-- Gold layer: the star schema that Power BI reads.

CREATE OR REPLACE TABLE dim_year AS
SELECT DISTINCT year FROM silver_site_year ORDER BY year;

CREATE OR REPLACE TABLE dim_site_type AS
SELECT * FROM (VALUES ('Sewer network', 1), ('Pumping station', 2), ('Treatment works', 3), ('Other', 4)) t(site_type, sort_order);

CREATE OR REPLACE TABLE dim_company AS
SELECT DISTINCT company, company = 'Anglian Water' AS is_anglian FROM silver_site_year ORDER BY company;

-- One row per Anglian site, described by its most recent return.
CREATE OR REPLACE TABLE dim_site AS
SELECT
    site_id, site_name, site_type, first_data_year, receiving_water, local_authority, latitude, longitude,
    year AS last_return_year
FROM silver_anglian
QUALIFY ROW_NUMBER() OVER (PARTITION BY site_id ORDER BY year DESC) = 1
ORDER BY site_id;

-- Short reason labels, which also merge two spellings of the maintenance reason.
CREATE OR REPLACE MACRO short_reason(reason) AS CASE
    WHEN reason LIKE 'Power%'        THEN 'Power'
    WHEN reason LIKE 'Comms%'        THEN 'Communications'
    WHEN reason LIKE 'Sensor%'       THEN 'Sensor'
    WHEN reason LIKE 'Telemetry%'    THEN 'Data transfer or storage'
    WHEN reason LIKE 'Installation%' THEN 'Installation or design'
    WHEN reason LIKE 'Capital%'      THEN 'Maintenance works'
    WHEN reason LIKE 'No longer%'    THEN 'Overflow closing'
    WHEN reason IS NULL              THEN 'Not given'
    ELSE 'Other'
END;

CREATE OR REPLACE TABLE fact_site_year AS
SELECT
    year, site_id, uptime_pct,
    100 - uptime_pct                                        AS downtime_pct,
    counted_spills,
    counted_spills IS NOT NULL                              AS has_spill_data,
    uptime_pct >= 90                                        AS meets_90,
    CASE WHEN uptime_pct < 90 THEN short_reason(downtime_reason) END AS downtime_reason,
    -- What the company said it had done about a failing monitor when it sent the return.
    CASE
        WHEN uptime_pct >= 90                               THEN 'Passed'
        WHEN downtime_reason LIKE 'No longer%'              THEN 'Closing'
        WHEN downtime_action LIKE 'Resolved%after reporting year' THEN 'Resolved after year end'
        WHEN downtime_action LIKE 'Resolved%'               THEN 'Resolved in the year'
        ELSE 'Still open'
    END                                                     AS status
FROM silver_anglian
WHERE uptime_pct IS NOT NULL
ORDER BY year, site_id;

-- Industry comparison, kept as sums so that Power BI can average them correctly.
-- 2023 is left out: that year's uptime was counted from the day a monitor was installed, not from
-- 1 January, and 27% of Anglian's monitors were installed during 2023. See docs/data_quality.md.
CREATE OR REPLACE TABLE fact_company_year AS
SELECT
    year, company, site_type,
    COUNT(uptime_pct)                                       AS sites,
    SUM(100 - uptime_pct)                                   AS downtime_points
FROM silver_site_year
WHERE year >= 2024
GROUP BY ALL
ORDER BY ALL;

-- Uptime as each company reported it to Ofwat, which is the figure Ofwat compares.
CREATE OR REPLACE TABLE fact_published_uptime AS
SELECT company, uptime_pct, RANK() OVER (ORDER BY uptime_pct DESC) AS place
FROM read_csv(getvariable('reference') || '/published_uptime_2025.csv')
ORDER BY place;

CREATE OR REPLACE TABLE fact_reason AS
SELECT company, short_reason(downtime_reason) AS downtime_reason, COUNT(*) AS sites_below_90
FROM silver_site_year
WHERE year = 2025 AND uptime_pct < 90
GROUP BY ALL
ORDER BY ALL;

-- What happened next to each site, by its state the year before.
CREATE OR REPLACE TABLE fact_turnover AS
SELECT
    now.year, before.status AS status_before,
    COUNT(*)                                                AS sites,
    COUNT(*) FILTER (WHERE now.uptime_pct < 90)             AS failed
FROM fact_site_year now
JOIN fact_site_year before ON before.site_id = now.site_id AND before.year = now.year - 1
GROUP BY ALL
ORDER BY ALL;

-- One row per monitored overflow for the map. Power BI draws the states in alphabetical order, so these
-- names put the open faults on top.
CREATE OR REPLACE TABLE fact_map AS
SELECT
    s.site_id, s.site_name, s.latitude, s.longitude,
    CASE f.status WHEN 'Passed' THEN 'At 90% or more' WHEN 'Still open' THEN 'Below 90%, still open' ELSE 'Below 90%, resolved or closing' END AS state
FROM dim_site s
JOIN fact_site_year f ON f.site_id = s.site_id AND f.year = 2025
WHERE s.latitude IS NOT NULL
ORDER BY s.site_id;
