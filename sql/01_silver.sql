-- Silver layer: one clean, typed row per site per year, for every company.
-- Input is the untouched CSV files in data/raw. Every correction is listed in docs/data_quality.md.

-- Anglian Water resubmitted its 2025 return, and the Environment Agency reissued it in August 2026.
-- The Rivers Trust copy still has the first version, so the revised figures replace it here.
CREATE OR REPLACE TABLE silver_returns_raw AS
WITH returns AS (
    SELECT 2023 AS year, * FROM read_csv(getvariable('raw') || '/annual_return_2023.csv', all_varchar = true)
    UNION ALL BY NAME
    SELECT 2024 AS year, * FROM read_csv(getvariable('raw') || '/annual_return_2024.csv', all_varchar = true)
    UNION ALL BY NAME
    SELECT 2025 AS year, * FROM read_csv(getvariable('raw') || '/annual_return_2025.csv', all_varchar = true)
)
SELECT
    r.* REPLACE (
        CASE WHEN v.UID IS NULL THEN r.countedSpills       ELSE v.countedSpills       END AS countedSpills,
        CASE WHEN v.UID IS NULL THEN r.edmOperationPercent ELSE v.edmOperationPercent END AS edmOperationPercent,
        CASE WHEN v.UID IS NULL THEN r.edmOperationReason  ELSE v.edmOperationReason  END AS edmOperationReason,
        CASE WHEN v.UID IS NULL THEN r.edmOperationAction  ELSE v.edmOperationAction  END AS edmOperationAction
    ),
    v.UID IS NOT NULL AS is_revised
FROM returns r
LEFT JOIN read_csv(getvariable('raw') || '/annual_return_2025_anglian_revised.csv', all_varchar = true) v
       ON r.year = 2025 AND r.UID = v.UID;

CREATE OR REPLACE TABLE silver_site_year AS
WITH typed AS (
    SELECT
        year,
        is_revised,
        waterCompanyName                                    AS company,
        sourceDB                                            AS source_file,
        UID                                                 AS source_id,
        UIDPre2024                                          AS id_before_2024,
        siteNameWASC                                        AS site_name,
        CASE
            WHEN assetType LIKE 'SO on sewer network%'      THEN 'Sewer network'
            WHEN assetType LIKE '%pumping station%'         THEN 'Pumping station'
            WHEN assetType LIKE '%WwTW%'                    THEN 'Treatment works'
            ELSE 'Other'
        END                                                 AS site_type,
        TRY_CAST(TRY_CAST(edmCommissionYear AS DOUBLE) AS INTEGER) AS reported_start_year,
        TRY_CAST(countedSpills AS DOUBLE)                   AS counted_spills,
        TRY_CAST(edmOperationPercent AS DOUBLE)             AS reported_uptime,
        -- The same reason is spelled with different capitals between companies.
        UPPER(LEFT(edmOperationReason, 1)) || LOWER(SUBSTR(edmOperationReason, 2)) AS downtime_reason,
        edmOperationAction                                  AS downtime_action,
        recievingWaterName                                  AS receiving_water,
        localAuthority                                      AS local_authority,
        TRY_CAST(Latitude AS DOUBLE)                        AS latitude,
        TRY_CAST(Longitude AS DOUBLE)                       AS longitude
    FROM silver_returns_raw
),
scaled AS (
    -- Some 2023 uptimes are 0-1 instead of 0-100. Welsh Water's rows come from more than one source
    -- file and only one of them uses 0-1, so the scale is worked out per company and source file.
    SELECT *, MAX(reported_uptime) OVER (PARTITION BY company, year, source_file) <= 1 AS is_fraction
    FROM typed
)
SELECT
    * EXCLUDE (is_fraction),
    -- One 2024 value is above 100%, which is impossible, so it is capped.
    -- (LEAST() is avoided here: it ignores NULL and would turn missing uptime into 100%.)
    CASE
        WHEN is_fraction           THEN reported_uptime * 100
        WHEN reported_uptime > 100 THEN 100
        ELSE reported_uptime
    END                                                     AS uptime_pct
FROM scaled;

-- Site IDs changed in 2024. The 2024 file holds both, so it links 2023 to later years.
-- The start year changed meaning in 2025, from "first recorded data" to "first full calendar year", so the
-- 2024 value is used where there is one.
CREATE OR REPLACE TABLE silver_anglian AS
WITH link AS (
    SELECT id_before_2024, source_id AS site_id, reported_start_year
    FROM silver_site_year
    WHERE company = 'Anglian Water' AND year = 2024
)
SELECT
    s.* EXCLUDE (source_id, id_before_2024, reported_start_year, source_file),
    COALESCE(old.site_id, s.source_id)                      AS site_id,
    COALESCE(same.reported_start_year,
             CASE WHEN s.year = 2025 THEN s.reported_start_year - 1 ELSE s.reported_start_year END) AS first_data_year
FROM silver_site_year s
LEFT JOIN link old  ON s.year = 2023 AND s.source_id = old.id_before_2024
LEFT JOIN link same ON same.site_id = COALESCE(old.site_id, s.source_id)
WHERE s.company = 'Anglian Water';

CREATE OR REPLACE TABLE silver_performance_report AS
SELECT DISTINCT
    RAG_4_reference                                         AS line,
    Line_Description                                        AS description,
    REPLACE(Attribute, chr(10), ' ')                        AS attribute,
    Value                                                   AS value
FROM read_csv(getvariable('raw') || '/performance_report_2025_26.csv')
WHERE RAG_4_reference LIKE '3%';
