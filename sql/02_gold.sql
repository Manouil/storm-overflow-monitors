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
    site_id, site_name, site_type, install_year, receiving_water, local_authority, latitude, longitude,
    year AS last_return_year
FROM silver_anglian
QUALIFY ROW_NUMBER() OVER (PARTITION BY site_id ORDER BY year DESC) = 1;

CREATE OR REPLACE TABLE fact_site_year AS
SELECT
    year, site_id, uptime_pct,
    100 - uptime_pct                                        AS downtime_pct,
    counted_spills,
    counted_spills IS NOT NULL                              AS has_spill_data,
    uptime_pct >= 90                                        AS meets_90,
    downtime_reason, downtime_action
FROM silver_anglian
WHERE uptime_pct IS NOT NULL;

-- Industry comparison, kept as sums so that Power BI can average them correctly.
CREATE OR REPLACE TABLE fact_company_year AS
SELECT
    year, company, site_type,
    COUNT(uptime_pct)                                       AS sites,
    SUM(100 - uptime_pct)                                   AS downtime_points,
    COUNT(*) FILTER (WHERE uptime_pct < 90)                 AS sites_below_90,
    SUM(counted_spills)                                     AS counted_spills
FROM silver_site_year
GROUP BY ALL;

CREATE OR REPLACE TABLE fact_reason AS
SELECT
    company,
    -- Short labels, which also merge two spellings of the maintenance reason.
    CASE
        WHEN downtime_reason LIKE 'Power%'               THEN 'Power'
        WHEN downtime_reason LIKE 'Comms%'               THEN 'Communications'
        WHEN downtime_reason LIKE 'Sensor%'              THEN 'Sensor'
        WHEN downtime_reason LIKE 'Telemetry%'           THEN 'Data transfer or storage'
        WHEN downtime_reason LIKE 'Installation%'        THEN 'Installation or design'
        WHEN downtime_reason LIKE 'Capital%'             THEN 'Maintenance works'
        WHEN downtime_reason LIKE 'No longer%'           THEN 'Overflow closing'
        WHEN downtime_reason IS NULL                     THEN 'Not given'
        ELSE 'Other'
    END                                                  AS downtime_reason,
    COUNT(*)                                             AS sites_below_90
FROM silver_site_year
WHERE year = 2025 AND uptime_pct < 90
GROUP BY ALL;

-- Monitors the live feed shows as offline. 36.5 days is 10% of a year, so an outage longer than that
-- would miss the 90% test if it counts as downtime. It may not: see docs/data_quality.md.
CREATE OR REPLACE TABLE fact_offline_now AS
WITH outage AS (
    SELECT
        site_id, status_start, snapshot_time,
        date_diff('minute', status_start, snapshot_time) / 1440.0 AS days_offline,
        date_diff('minute', GREATEST(status_start, date_trunc('year', snapshot_time)), snapshot_time) / 1440.0 AS days_offline_this_year
    FROM silver_live
    WHERE status = 'Offline'
)
SELECT
    outage.*,
    GREATEST(36.5 - days_offline_this_year, 0)              AS days_left,
    CASE WHEN days_offline_this_year >= 36.5 THEN 'Over 36.5 days' ELSE 'Under 36.5 days' END AS state,
    -- Most urgent first: outages still under the limit, starting with the fewest days left.
    ROW_NUMBER() OVER (ORDER BY days_offline_this_year >= 36.5, days_offline_this_year DESC, outage.site_id) AS priority,
    last_return.uptime_pct                                  AS uptime_2025
FROM outage
LEFT JOIN fact_site_year last_return ON last_return.site_id = outage.site_id AND last_return.year = 2025;

-- One row per monitored overflow for the map, so offline monitors can be seen among the rest.
CREATE OR REPLACE TABLE fact_map AS
SELECT s.site_id, COALESCE(o.state, 'All other monitors') AS state, s.latitude, s.longitude
FROM dim_site s
LEFT JOIN fact_offline_now o USING (site_id)
WHERE s.last_return_year = 2025 AND s.latitude IS NOT NULL;

-- The published spill figure, split into its two parts (performance report lines 3E.12 and 3E.13).
CREATE OR REPLACE TABLE fact_spill_figure AS
SELECT CASE line WHEN '3E.12' THEN 'Recorded by monitors' ELSE 'Added for offline monitors' END AS component, value AS spills_per_overflow
FROM silver_performance_report
WHERE line IN ('3E.12', '3E.13') AND attribute LIKE 'Performance level%';
