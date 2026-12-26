-- Analytical query pack for the synthetic healthcare portfolio.
-- Target: Snowflake; run after 00_setup through 03_validation.
-- All data is fictional. Results describe this dataset only.
--
-- Definitions used throughout:
--   * Allowed amount is the synthetic cost proxy (not real cost or reimbursement).
--   * Claim-line metrics use fact_claim at one row per claim line.
--   * Encounter metrics use fact_encounter at one row per encounter.
--   * The claim snapshot for balances and aging is 2026-01-31.
--
-- Query index:
--   Q1  Monthly utilization and allowed cost trend
--   Q2  Payer mix and allowed cost profile
--   Q3  Encounter-type utilization and allowed cost profile
--   Q4  Inpatient length-of-stay distribution
--   Q5  All-cause 30-day inpatient readmission rate by discharge month
--   Q6  Claim-line denial rate by payer
--   Q7  Open accounts-receivable aging buckets
--   Q8  Denied-line reasons ranked

-- Q1. Monthly utilization and allowed cost trend.
-- Grain: one calendar month in the observation window.
-- CTE + window functions: 3-month rolling averages and month-over-month volume change.
WITH encounter_costs AS (
    SELECT
        encounter_id,
        SUM(allowed_amount) AS allowed_amount
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
    GROUP BY encounter_id
),
monthly AS (
    SELECT
        DATE_TRUNC('month', E.encounter_start_date) AS month_start,
        COUNT(*) AS encounter_count,
        COUNT(DISTINCT E.patient_id) AS unique_patients,
        SUM(COALESCE(C.allowed_amount, 0)) AS total_allowed_amount
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER E
    LEFT JOIN encounter_costs C ON C.encounter_id = E.encounter_id
    GROUP BY 1
),
trend AS (
    SELECT
        month_start,
        encounter_count,
        unique_patients,
        ROUND(total_allowed_amount, 2) AS total_allowed_amount,
        ROUND(total_allowed_amount / NULLIF(encounter_count, 0), 2) AS allowed_per_encounter,
        ROUND(AVG(total_allowed_amount / NULLIF(encounter_count, 0))
              OVER (ORDER BY month_start ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2)
            AS allowed_per_encounter_3mo_avg,
        ROUND(AVG(encounter_count)
              OVER (ORDER BY month_start ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 1)
            AS encounters_3mo_avg,
        ROUND(
            100.0 * (encounter_count - LAG(encounter_count) OVER (ORDER BY month_start))
            / NULLIF(LAG(encounter_count) OVER (ORDER BY month_start), 0),
            1
        ) AS encounters_mom_pct_change
    FROM monthly
)
SELECT *
FROM trend
ORDER BY month_start;

-- Q2. Payer mix and allowed cost profile.
-- Grain: one payer. Shares use the payer totals as the window denominator.
WITH payer_totals AS (
    SELECT
        P.payer_id,
        P.payer_name,
        P.payer_type,
        COUNT(DISTINCT E.encounter_id) AS encounter_count,
        COUNT(DISTINCT E.patient_id) AS unique_patients,
        SUM(COALESCE(C.allowed_amount, 0)) AS total_allowed_amount
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PAYER P
    LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER E ON E.payer_id = P.payer_id
    LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM C ON C.encounter_id = E.encounter_id
    GROUP BY P.payer_id, P.payer_name, P.payer_type
)
SELECT
    payer_id,
    payer_name,
    payer_type,
    encounter_count,
    unique_patients,
    ROUND(100.0 * encounter_count / NULLIF(SUM(encounter_count) OVER (), 0), 2)
        AS encounter_share_pct,
    ROUND(total_allowed_amount, 2) AS total_allowed_amount,
    ROUND(100.0 * total_allowed_amount / NULLIF(SUM(total_allowed_amount) OVER (), 0), 2)
        AS allowed_amount_share_pct,
    ROUND(total_allowed_amount / NULLIF(encounter_count, 0), 2) AS allowed_per_encounter
FROM payer_totals
ORDER BY encounter_count DESC;

-- Q3. Encounter-type utilization and allowed cost profile.
-- Grain: one encounter type. Shows how volume, cost proxy, and stay length differ by setting.
WITH encounter_costs AS (
    SELECT encounter_id, SUM(allowed_amount) AS allowed_amount
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
    GROUP BY encounter_id
),
typed AS (
    SELECT
        E.encounter_type,
        COUNT(*) AS encounter_count,
        COUNT(DISTINCT E.patient_id) AS unique_patients,
        SUM(COALESCE(C.allowed_amount, 0)) AS total_allowed_amount,
        AVG(COALESCE(C.allowed_amount, 0)) AS avg_allowed_amount,
        AVG(E.length_of_stay_days) AS avg_length_of_stay_days
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER E
    LEFT JOIN encounter_costs C ON C.encounter_id = E.encounter_id
    GROUP BY E.encounter_type
)
SELECT
    encounter_type,
    encounter_count,
    unique_patients,
    ROUND(100.0 * encounter_count / NULLIF(SUM(encounter_count) OVER (), 0), 2)
        AS encounter_share_pct,
    ROUND(total_allowed_amount, 2) AS total_allowed_amount,
    ROUND(avg_allowed_amount, 2) AS allowed_per_encounter,
    ROUND(avg_length_of_stay_days, 2) AS avg_length_of_stay_days
FROM typed
ORDER BY encounter_count DESC;

-- Q4. Inpatient length-of-stay distribution.
-- Grain: one observed inpatient length-of-stay in whole days. Outpatient/ED/telehealth
-- and Observation are excluded because their same-day or short-stay semantics differ.
WITH inpatient_los AS (
    SELECT
        length_of_stay_days,
        COUNT(*) AS inpatient_stays
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER
    WHERE encounter_type = 'Inpatient'
    GROUP BY length_of_stay_days
)
SELECT
    length_of_stay_days,
    inpatient_stays,
    ROUND(100.0 * inpatient_stays / NULLIF(SUM(inpatient_stays) OVER (), 0), 2)
        AS pct_of_inpatient_stays,
    ROUND(
        100.0 * SUM(inpatient_stays) OVER (ORDER BY length_of_stay_days ROWS UNBOUNDED PRECEDING)
        / NULLIF(SUM(inpatient_stays) OVER (), 0),
        2
    ) AS cumulative_pct
FROM inpatient_los
ORDER BY length_of_stay_days;

-- Q5. All-cause 30-day inpatient readmission rate by discharge month.
-- Grain: one index discharge month. An index stay is an Inpatient encounter ending on
-- or before 2025-12-01, leaving at least 30 days of observable follow-up through
-- 2025-12-31. A readmission is the next Inpatient encounter for the same patient
-- starting 1-30 days after the index discharge. ED/observation return visits are not
-- counted; this is unadjusted, inpatient-only, and synthetic.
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
    SELECT encounter_id, discharge_date, next_inpatient_start_date
    FROM inpatient_stays
    WHERE discharge_date <= DATEADD('day', -30, TO_DATE('2025-12-31'))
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
    ROUND(100.0 * readmissions_30d / NULLIF(index_discharges, 0), 2) AS readmission_rate_pct
FROM monthly
ORDER BY discharge_month;

-- Q6. Claim-line denial rate by payer.
-- Grain: one payer. The primary rate is denied claim lines / all claim lines.
-- denied_billed_amount is gross billed charges on denied lines, not lost profit.
WITH payer_lines AS (
    SELECT
        P.payer_id,
        P.payer_name,
        P.payer_type,
        COUNT(*) AS claim_lines,
        COUNT_IF(C.denial_flag) AS denied_lines,
        SUM(C.billed_amount) AS total_billed_amount,
        SUM(CASE WHEN C.denial_flag THEN C.billed_amount ELSE 0 END) AS denied_billed_amount
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM C
    JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PAYER P ON P.payer_id = C.payer_id
    GROUP BY P.payer_id, P.payer_name, P.payer_type
)
SELECT
    payer_id,
    payer_name,
    payer_type,
    claim_lines,
    denied_lines,
    ROUND(100.0 * denied_lines / NULLIF(claim_lines, 0), 2) AS denial_rate_pct,
    ROUND(total_billed_amount, 2) AS total_billed_amount,
    ROUND(denied_billed_amount, 2) AS denied_billed_amount,
    ROUND(100.0 * denied_lines / NULLIF(SUM(denied_lines) OVER (), 0), 2)
        AS share_of_denied_lines_pct,
    ROUND(denied_billed_amount / NULLIF(denied_lines, 0), 2) AS avg_denied_billed_per_line
FROM payer_lines
ORDER BY denial_rate_pct DESC, denied_lines DESC;

-- Q7. Open accounts-receivable aging buckets at the 2026-01-31 snapshot.
-- Grain: one aging bucket. Only unpaid Open lines with positive outstanding balance
-- are included. Aging is calculated from submitted_date to the snapshot date.
WITH open_lines AS (
    SELECT
        claim_line_id,
        outstanding_amount,
        DATEDIFF('day', submitted_date, TO_DATE('2026-01-31')) AS days_outstanding
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
    WHERE claim_status = 'Open'
      AND outstanding_amount > 0
),
bucketed AS (
    SELECT
        claim_line_id,
        outstanding_amount,
        days_outstanding,
        CASE
            WHEN days_outstanding <= 30 THEN '0-30'
            WHEN days_outstanding <= 60 THEN '31-60'
            WHEN days_outstanding <= 90 THEN '61-90'
            WHEN days_outstanding <= 180 THEN '91-180'
            WHEN days_outstanding <= 365 THEN '181-365'
            ELSE '366+'
        END AS aging_bucket,
        CASE
            WHEN days_outstanding <= 30 THEN 1
            WHEN days_outstanding <= 60 THEN 2
            WHEN days_outstanding <= 90 THEN 3
            WHEN days_outstanding <= 180 THEN 4
            WHEN days_outstanding <= 365 THEN 5
            ELSE 6
        END AS bucket_order
    FROM open_lines
),
grouped AS (
    SELECT
        aging_bucket,
        bucket_order,
        COUNT(*) AS open_lines,
        SUM(outstanding_amount) AS outstanding_amount,
        AVG(days_outstanding) AS avg_days_outstanding
    FROM bucketed
    GROUP BY aging_bucket, bucket_order
)
SELECT
    aging_bucket,
    open_lines,
    ROUND(outstanding_amount, 2) AS outstanding_amount,
    ROUND(100.0 * outstanding_amount / NULLIF(SUM(outstanding_amount) OVER (), 0), 2)
        AS pct_of_open_outstanding,
    ROUND(avg_days_outstanding, 1) AS avg_days_outstanding
FROM grouped
ORDER BY bucket_order;

-- Q8. Denied claim-line reasons ranked by denied line count.
-- Grain: one denial reason. Gross billed charges on denied lines and shares of
-- denied lines / denied billed dollars are shown for prioritization.
WITH denied AS (
    SELECT
        denial_reason,
        COUNT(*) AS denied_lines,
        COUNT(DISTINCT encounter_id) AS affected_encounters,
        SUM(billed_amount) AS denied_billed_amount
    FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
    WHERE denial_flag = TRUE
    GROUP BY denial_reason
),
ranked AS (
    SELECT
        ROW_NUMBER() OVER (
            ORDER BY denied_lines DESC, denied_billed_amount DESC, denial_reason
        ) AS reason_rank,
        denial_reason,
        denied_lines,
        affected_encounters,
        denied_billed_amount
    FROM denied
)
SELECT
    reason_rank,
    denial_reason,
    denied_lines,
    affected_encounters,
    ROUND(denied_billed_amount, 2) AS denied_billed_amount,
    ROUND(100.0 * denied_lines / NULLIF(SUM(denied_lines) OVER (), 0), 2)
        AS pct_of_denied_lines,
    ROUND(100.0 * denied_billed_amount / NULLIF(SUM(denied_billed_amount) OVER (), 0), 2)
        AS pct_of_denied_billed,
    ROUND(
        100.0 * SUM(denied_lines) OVER (
            ORDER BY denied_lines DESC, denied_billed_amount DESC, denial_reason
            ROWS UNBOUNDED PRECEDING
        ) / NULLIF(SUM(denied_lines) OVER (), 0),
        2
    ) AS cumulative_pct_of_denied_lines
FROM ranked
ORDER BY reason_rank;
