-- Post-load checks for the default generator run (seed 20261226).
-- Expected counts change if generator parameters are changed.
-- Each query is diagnostic; investigate any unexpected row before proceeding.
-- Last executed successfully live on 2026-12-26.

USE WAREHOUSE PORTFOLIO_WH;
USE DATABASE PORTFOLIO_DB;
USE SCHEMA HEALTH_ANALYTICS;

-- 1. Row counts against the default manifest.
SELECT table_name, actual_rows, expected_rows, actual_rows - expected_rows AS row_variance
FROM (
    SELECT 'DIM_DATE' AS table_name, COUNT(*) AS actual_rows, 731 AS expected_rows FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_DATE
    UNION ALL
    SELECT 'DIM_PAYER', COUNT(*), 4 FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PAYER
    UNION ALL
    SELECT 'DIM_PROVIDER', COUNT(*), 150 FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PROVIDER
    UNION ALL
    SELECT 'DIM_PATIENT', COUNT(*), 5000 FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PATIENT
    UNION ALL
    SELECT 'FACT_ENCOUNTER', COUNT(*), 20000 FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER
    UNION ALL
    SELECT 'FACT_CLAIM', COUNT(*), 41478 FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
)
ORDER BY table_name;

-- 2. Null counts and synthetic flags: every row should be flagged synthetic.
SELECT 'DIM_DATE' AS table_name, COUNT_IF(is_synthetic IS DISTINCT FROM TRUE) AS non_synthetic_rows FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_DATE
UNION ALL
SELECT 'DIM_PAYER', COUNT_IF(is_synthetic IS DISTINCT FROM TRUE) FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PAYER
UNION ALL
SELECT 'DIM_PROVIDER', COUNT_IF(is_synthetic IS DISTINCT FROM TRUE) FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PROVIDER
UNION ALL
SELECT 'DIM_PATIENT', COUNT_IF(is_synthetic IS DISTINCT FROM TRUE) FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PATIENT
UNION ALL
SELECT 'FACT_ENCOUNTER', COUNT_IF(is_synthetic IS DISTINCT FROM TRUE) FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER
UNION ALL
SELECT 'FACT_CLAIM', COUNT_IF(is_synthetic IS DISTINCT FROM TRUE) FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM;

-- 3. Orphan foreign keys: every count should be zero.
SELECT 'encounter_patient' AS relationship, COUNT(*) AS orphan_rows
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER F
LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PATIENT D ON F.patient_id = D.patient_id
WHERE D.patient_id IS NULL
UNION ALL
SELECT 'encounter_provider', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER F
LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PROVIDER D ON F.provider_id = D.provider_id
WHERE D.provider_id IS NULL
UNION ALL
SELECT 'encounter_payer', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER F
LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PAYER D ON F.payer_id = D.payer_id
WHERE D.payer_id IS NULL
UNION ALL
SELECT 'claim_encounter', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM F
LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER D ON F.encounter_id = D.encounter_id
WHERE D.encounter_id IS NULL
UNION ALL
SELECT 'claim_patient', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM F
LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PATIENT D ON F.patient_id = D.patient_id
WHERE D.patient_id IS NULL
UNION ALL
SELECT 'claim_provider', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM F
LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PROVIDER D ON F.provider_id = D.provider_id
WHERE D.provider_id IS NULL
UNION ALL
SELECT 'claim_payer', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM F
LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PAYER D ON F.payer_id = D.payer_id
WHERE D.payer_id IS NULL
UNION ALL
SELECT 'patient_payer', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PATIENT P
LEFT JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PAYER D ON P.primary_payer_id = D.payer_id
WHERE D.payer_id IS NULL;

-- 4. Claim status and amount rules: every count should be zero.
SELECT 'paid_rule' AS check_name, COUNT(*) AS failing_rows
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
WHERE claim_status = 'Paid'
  AND NOT (
      paid_amount = allowed_amount
      AND outstanding_amount = 0
      AND paid_date IS NOT NULL
      AND paid_date BETWEEN submitted_date AND TO_DATE('2026-01-31')
      AND aging_days IS NULL
      AND denial_flag = FALSE
      AND denial_reason IS NULL
  )
UNION ALL
SELECT 'open_rule', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
WHERE claim_status = 'Open'
  AND NOT (
      paid_amount = 0
      AND outstanding_amount = allowed_amount
      AND paid_date IS NULL
      AND aging_days IS NOT NULL
      AND aging_days = DATEDIFF('day', submitted_date, TO_DATE('2026-01-31'))
      AND denial_flag = FALSE
      AND denial_reason IS NULL
  )
UNION ALL
SELECT 'denied_rule', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
WHERE claim_status = 'Denied'
  AND NOT (
      denial_flag
      AND allowed_amount = 0
      AND paid_amount = 0
      AND patient_responsibility = 0
      AND outstanding_amount = 0
      AND paid_date IS NULL
      AND aging_days IS NULL
      AND denial_reason IN (
          'Medical necessity',
          'Missing prior authorization',
          'Eligibility or coverage',
          'Coding error',
          'Duplicate claim',
          'Timely filing',
          'Coordination of benefits'
      )
  )
UNION ALL
SELECT 'non_denied_rule', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
WHERE claim_status <> 'Denied'
  AND NOT (
      claim_status IN ('Paid', 'Open')
      AND allowed_amount > 0
      AND allowed_amount <= billed_amount
      AND patient_responsibility <= allowed_amount
      AND denial_flag = FALSE
      AND denial_reason IS NULL
  )
UNION ALL
SELECT 'denial_reason_invalid', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
WHERE denial_flag = TRUE
  AND (
      denial_reason IS NULL
      OR denial_reason NOT IN (
          'Medical necessity',
          'Missing prior authorization',
          'Eligibility or coverage',
          'Coding error',
          'Duplicate claim',
          'Timely filing',
          'Coordination of benefits'
      )
  )
UNION ALL
SELECT 'amount_bounds_invalid', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
WHERE billed_amount <= 0
   OR allowed_amount < 0
   OR paid_amount < 0
   OR patient_responsibility < 0
   OR outstanding_amount < 0
   OR allowed_amount > billed_amount
   OR paid_amount > allowed_amount
   OR outstanding_amount > allowed_amount
   OR patient_responsibility > allowed_amount
   OR (claim_status = 'Denied' AND denial_flag = FALSE)
   OR (claim_status <> 'Denied' AND denial_flag = TRUE);

-- 5. Date, length-of-stay, and cross-table consistency: every count should be zero.
SELECT 'encounter_date_or_los_invalid' AS check_name, COUNT(*) AS failing_rows
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER
WHERE encounter_end_date < encounter_start_date
   OR length_of_stay_days <> DATEDIFF('day', encounter_start_date, encounter_end_date)
   OR encounter_start_date < TO_DATE('2024-01-01')
   OR encounter_end_date > TO_DATE('2025-12-31')
   OR encounter_type NOT IN ('Outpatient', 'Telehealth', 'Emergency', 'Observation', 'Inpatient')
   OR (
       encounter_type = 'Inpatient'
       AND (
           length_of_stay_days < 1
           OR admission_source IS NULL
           OR admission_source NOT IN ('Emergency department', 'Physician referral', 'Direct admission')
           OR discharge_disposition IS NULL
           OR discharge_disposition NOT IN ('Home', 'Home with home health', 'Skilled nursing facility', 'Inpatient rehabilitation')
       )
   )
   OR (
       encounter_type = 'Observation'
       AND (
           length_of_stay_days NOT BETWEEN 0 AND 2
           OR admission_source IS NOT NULL
           OR discharge_disposition IS NULL
           OR discharge_disposition NOT IN ('Home', 'Home with home health')
       )
   )
   OR (
       encounter_type NOT IN ('Inpatient', 'Observation')
       AND (
           length_of_stay_days <> 0
           OR admission_source IS NOT NULL
           OR discharge_disposition IS NOT NULL
       )
   )
UNION ALL
SELECT 'claim_encounter_field_mismatch', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM C
JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER E ON C.encounter_id = E.encounter_id
WHERE C.patient_id <> E.patient_id
   OR C.provider_id <> E.provider_id
   OR C.payer_id <> E.payer_id
   OR C.service_date <> E.encounter_end_date
UNION ALL
SELECT 'encounter_primary_payer_mismatch', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER E
JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.DIM_PATIENT P ON E.patient_id = P.patient_id
WHERE E.payer_id <> P.primary_payer_id
UNION ALL
SELECT 'claim_timing_invalid', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_CLAIM
WHERE submitted_date <= service_date
   OR submitted_date > DATEADD('day', 14, service_date)
   OR submitted_date > TO_DATE('2026-01-31')
UNION ALL
SELECT 'overlapping_patient_encounters', COUNT(*)
FROM PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER A
JOIN PORTFOLIO_DB.HEALTH_ANALYTICS.FACT_ENCOUNTER B
  ON A.patient_id = B.patient_id
 AND A.encounter_id < B.encounter_id
 AND A.encounter_start_date <= B.encounter_end_date
 AND B.encounter_start_date <= A.encounter_end_date;
