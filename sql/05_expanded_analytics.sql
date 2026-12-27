-- Expanded analytical query pack for the synthetic healthcare portfolio.
-- Target: Snowflake; run after 00_setup through 03_validation and after sql/04.
-- All data is fictional. Results describe this dataset only.
--
-- These six queries power the two Phase 2 Tableau dashboards:
--   SYNTHETIC DATA | Admissions & Readmissions
--   SYNTHETIC DATA | Patients & Provider Network
--
-- Definitions:
--   * An eligible index inpatient stay ends on or before 2025-12-01, leaving at
--     least 30 days of observable follow-up through 2025-12-31.
--   * A 30-day readmission is the next Inpatient encounter for the same patient
--     starting 1-30 days after the index discharge. ED/observation returns are
--     not counted. This is unadjusted, all-cause, inpatient-only, and synthetic.
--   * Length of stay is end date minus start date in calendar days for inpatients.
--   * Patient utilization is measured across the full 2024-2025 observation
--     window. Zero-use enrollees remain in the denominator (5,000 enrollees).
--
-- Query index:
--   Q9   Monthly inpatient index discharges and readmission rate (complete months)
--   Q10  Admission-source profile and readmission rate by source
--   Q11  Discharge-disposition profile and readmission rate by disposition
--   Q12  Patients and encounters by encounter-count band
--   Q13  Encounter concentration by patient utilization decile
--   Q14  Provider specialty profile: providers, encounters, and patient reach

-- Q9. Monthly inpatient index discharges and readmission rate (complete months).
-- Grain: one discharge month, Jan 2024 through Nov 2025. December 2025 is excluded
-- from the trend because only discharges through Dec 1 are eligible and the month
-- would be partial. Overall readmission KPIs use all 3,020 eligible index stays.
WITH inpatient_stays AS (
    SELECT
        encounter_id,
        patient_id,
        encounter_end_date AS discharge_date,
        LEAD(encounter_start_date) OVER (
            PARTITION BY patient_id
            ORDER BY encounter_start_date, encounter_end_date, encounter_id
        ) AS next_inpatient_start_date
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER
    WHERE encounter_type = 'Inpatient'
),
eligible AS (
    SELECT *
    FROM inpatient_stays
    WHERE discharge_date <= DATEADD('day', -30, TO_DATE('2025-12-31'))
      AND discharge_date < TO_DATE('2025-12-01')
),
flagged AS (
    SELECT
        discharge_date,
        CASE
            WHEN next_inpatient_start_date IS NOT NULL
             AND DATEDIFF('day', discharge_date, next_inpatient_start_date) BETWEEN 1 AND 30
            THEN 1 ELSE 0
        END AS readmitted_30d
    FROM eligible
),
monthly AS (
    SELECT
        DATE_TRUNC('month', discharge_date) AS discharge_month,
        COUNT(*) AS index_discharges,
        SUM(readmitted_30d) AS readmissions_30d
    FROM flagged
    GROUP BY 1
)
SELECT
    discharge_month,
    index_discharges,
    readmissions_30d,
    ROUND(100.0 * readmissions_30d / NULLIF(index_discharges, 0), 2)
        AS readmission_rate_pct
FROM monthly
ORDER BY discharge_month;

-- Q10. Admission-source profile and readmission rate by source.
-- Grain: one admission source. Volume and average length of stay use all Inpatient
-- stays; readmission rate uses eligible index discharges only. Denominators differ.
WITH inpatient_stays AS (
    SELECT
        encounter_id,
        patient_id,
        admission_source,
        length_of_stay_days,
        encounter_end_date AS discharge_date,
        LEAD(encounter_start_date) OVER (
            PARTITION BY patient_id
            ORDER BY encounter_start_date, encounter_end_date, encounter_id
        ) AS next_inpatient_start_date
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER
    WHERE encounter_type = 'Inpatient'
),
source_totals AS (
    SELECT
        admission_source,
        COUNT(*) AS inpatient_admissions,
        AVG(length_of_stay_days) AS avg_length_of_stay_days
    FROM inpatient_stays
    GROUP BY admission_source
),
eligible AS (
    SELECT *
    FROM inpatient_stays
    WHERE discharge_date <= DATEADD('day', -30, TO_DATE('2025-12-31'))
),
readmissions AS (
    SELECT
        admission_source,
        COUNT(*) AS eligible_index_discharges,
        SUM(
            CASE
                WHEN next_inpatient_start_date IS NOT NULL
                 AND DATEDIFF('day', discharge_date, next_inpatient_start_date) BETWEEN 1 AND 30
                THEN 1 ELSE 0
            END
        ) AS readmissions_30d
    FROM eligible
    GROUP BY admission_source
)
SELECT
    S.admission_source,
    S.inpatient_admissions,
    ROUND(100.0 * S.inpatient_admissions
          / NULLIF(SUM(S.inpatient_admissions) OVER (), 0), 2) AS share_of_inpatient_admissions_pct,
    ROUND(S.avg_length_of_stay_days, 2) AS avg_length_of_stay_days,
    R.eligible_index_discharges,
    R.readmissions_30d,
    ROUND(100.0 * R.readmissions_30d / NULLIF(R.eligible_index_discharges, 0), 2)
        AS readmission_rate_pct
FROM source_totals S
JOIN readmissions R ON R.admission_source = S.admission_source
ORDER BY S.inpatient_admissions DESC;

-- Q11. Discharge-disposition profile and readmission rate by disposition.
-- Grain: one discharge disposition. Volume and average length of stay use all
-- Inpatient stays; readmission rate uses eligible index discharges only.
WITH inpatient_stays AS (
    SELECT
        encounter_id,
        patient_id,
        discharge_disposition,
        length_of_stay_days,
        encounter_end_date AS discharge_date,
        LEAD(encounter_start_date) OVER (
            PARTITION BY patient_id
            ORDER BY encounter_start_date, encounter_end_date, encounter_id
        ) AS next_inpatient_start_date
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER
    WHERE encounter_type = 'Inpatient'
),
disposition_totals AS (
    SELECT
        discharge_disposition,
        COUNT(*) AS inpatient_discharges,
        AVG(length_of_stay_days) AS avg_length_of_stay_days
    FROM inpatient_stays
    GROUP BY discharge_disposition
),
eligible AS (
    SELECT *
    FROM inpatient_stays
    WHERE discharge_date <= DATEADD('day', -30, TO_DATE('2025-12-31'))
),
readmissions AS (
    SELECT
        discharge_disposition,
        COUNT(*) AS eligible_index_discharges,
        SUM(
            CASE
                WHEN next_inpatient_start_date IS NOT NULL
                 AND DATEDIFF('day', discharge_date, next_inpatient_start_date) BETWEEN 1 AND 30
                THEN 1 ELSE 0
            END
        ) AS readmissions_30d
    FROM eligible
    GROUP BY discharge_disposition
)
SELECT
    D.discharge_disposition,
    D.inpatient_discharges,
    ROUND(100.0 * D.inpatient_discharges
          / NULLIF(SUM(D.inpatient_discharges) OVER (), 0), 2) AS share_of_inpatient_discharges_pct,
    ROUND(D.avg_length_of_stay_days, 2) AS avg_length_of_stay_days,
    R.eligible_index_discharges,
    R.readmissions_30d,
    ROUND(100.0 * R.readmissions_30d / NULLIF(R.eligible_index_discharges, 0), 2)
        AS readmission_rate_pct
FROM disposition_totals D
JOIN readmissions R ON R.discharge_disposition = D.discharge_disposition
ORDER BY D.inpatient_discharges DESC;

-- Q12. Patients and encounters by encounter-count band.
-- Grain: one mutually exclusive encounter-count band. Includes all 5,000 enrollees:
-- 720 zero-use patients remain visible rather than dropping out of the denominator.
WITH patient_encounters AS (
    SELECT
        P.patient_id,
        COUNT(E.encounter_id) AS encounter_count
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PATIENT P
    LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER E
      ON E.patient_id = P.patient_id
    GROUP BY P.patient_id
),
banded AS (
    SELECT
        patient_id,
        encounter_count,
        CASE
            WHEN encounter_count = 0 THEN '0'
            WHEN encounter_count = 1 THEN '1'
            WHEN encounter_count = 2 THEN '2'
            WHEN encounter_count <= 4 THEN '3-4'
            WHEN encounter_count <= 9 THEN '5-9'
            WHEN encounter_count <= 19 THEN '10-19'
            ELSE '20+'
        END AS encounter_band,
        CASE
            WHEN encounter_count = 0 THEN 1
            WHEN encounter_count = 1 THEN 2
            WHEN encounter_count = 2 THEN 3
            WHEN encounter_count <= 4 THEN 4
            WHEN encounter_count <= 9 THEN 5
            WHEN encounter_count <= 19 THEN 6
            ELSE 7
        END AS band_order
    FROM patient_encounters
)
SELECT
    band_order,
    encounter_band,
    COUNT(*) AS patients,
    ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2)
        AS pct_of_enrolled_patients,
    SUM(encounter_count) AS encounters,
    ROUND(100.0 * SUM(encounter_count)
          / NULLIF(SUM(SUM(encounter_count)) OVER (), 0), 2) AS pct_of_encounters,
    ROUND(AVG(encounter_count), 2) AS avg_encounters_per_patient
FROM banded
GROUP BY band_order, encounter_band
ORDER BY band_order;

-- Q13. Encounter concentration by patient utilization decile.
-- Grain: one decile of 500 enrollees, ranked by encounter count descending with
-- patient_id ascending as the deterministic tie-breaker. Decile 1 is the
-- highest-utilizing 10% of all enrollees. Zero-use patients remain in the data
-- and span the bottom two deciles (220 in decile 9, 500 in bottom decile).
-- Percentages use all 20,000 encounters and all 5,000 enrollees.
WITH patient_encounters AS (
    SELECT
        P.patient_id,
        COUNT(E.encounter_id) AS encounter_count
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PATIENT P
    LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER E
      ON E.patient_id = P.patient_id
    GROUP BY P.patient_id
),
ranked AS (
    SELECT
        patient_id,
        encounter_count,
        ROW_NUMBER() OVER (ORDER BY encounter_count DESC, patient_id) AS patient_row,
        COUNT(*) OVER () AS patient_count
    FROM patient_encounters
),
decile_data AS (
    SELECT
        patient_id,
        encounter_count,
        FLOOR((patient_row - 1) * 10.0 / patient_count) + 1 AS decile_rank
    FROM ranked
)
SELECT
    decile_rank,
    CASE
        WHEN decile_rank = 1 THEN 'Top 10%'
        WHEN decile_rank = 10 THEN 'Bottom 10%'
        ELSE 'Decile ' || TO_VARCHAR(decile_rank)
    END AS patient_decile,
    COUNT(*) AS patients,
    MIN(encounter_count) AS min_encounters,
    MAX(encounter_count) AS max_encounters,
    SUM(encounter_count) AS encounters,
    ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2)
        AS pct_of_enrolled_patients,
    ROUND(100.0 * SUM(encounter_count)
          / NULLIF(SUM(SUM(encounter_count)) OVER (), 0), 2) AS pct_of_encounters
FROM decile_data
GROUP BY decile_rank
ORDER BY decile_rank;

-- Q14. Provider specialty profile: providers, encounters, and patient reach.
-- Grain: one specialty. Uses all 150 providers and all 20,000 encounters.
WITH specialty_providers AS (
    SELECT
        specialty,
        COUNT(*) AS providers
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PROVIDER
    GROUP BY specialty
),
specialty_encounters AS (
    SELECT
        PR.specialty,
        COUNT(E.encounter_id) AS encounters,
        COUNT(DISTINCT E.patient_id) AS unique_patients,
        COUNT(DISTINCT E.provider_id) AS active_providers
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PROVIDER PR
    LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER E
      ON E.provider_id = PR.provider_id
    GROUP BY PR.specialty
)
SELECT
    S.specialty,
    S.providers,
    E.active_providers,
    E.encounters,
    E.unique_patients,
    ROUND(100.0 * E.encounters / NULLIF(SUM(E.encounters) OVER (), 0), 2)
        AS share_of_encounters_pct,
    ROUND(E.encounters / NULLIF(S.providers, 0), 1) AS avg_encounters_per_provider,
    ROUND(E.encounters / NULLIF(E.unique_patients, 0), 2) AS avg_encounters_per_patient
FROM specialty_providers S
JOIN specialty_encounters E ON E.specialty = S.specialty
ORDER BY E.encounters DESC, S.specialty;
