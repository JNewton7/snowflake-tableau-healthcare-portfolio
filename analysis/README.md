# Analysis Outputs

This folder contains the frozen, verified results that feed the Tableau dashboards. Every row is synthetic; each CSV carries `is_synthetic = TRUE`.

## Exports

`exports/` is a snapshot of the 14 Snowflake queries in [`sql/04_analytical_queries.sql`](../sql/04_analytical_queries.sql) and its Phase 2 companion [`sql/05_expanded_analytics.sql`](../sql/05_expanded_analytics.sql), executed 2026-12-26. The CSVs are normalized outputs for Tableau Public rather than a substitute for the SQL.

| File | Query | Rows | Dashboard |
|---|---|---:|---|
| `q1_monthly_utilization_cost.csv` | Monthly utilization and allowed cost trend | 24 | Utilization & Cost |
| `q2_payer_mix.csv` | Payer mix and allowed cost profile | 4 | Utilization & Cost |
| `q3_encounter_type_profile.csv` | Encounter-type utilization and allowed cost | 5 | Utilization & Cost |
| `q4_inpatient_los_distribution.csv` | Inpatient length-of-stay distribution | 12 | Utilization & Cost |
| `q5_readmission_by_month.csv` | 30-day inpatient readmission rate by discharge month | 24 | Utilization & Cost |
| `q6_denial_rate_by_payer.csv` | Claim-line denial rate by payer | 4 | Revenue Integrity |
| `q7_open_ar_aging.csv` | Open accounts-receivable aging buckets | 6 | Revenue Integrity |
| `q8_denial_reasons_ranked.csv` | Denial reasons ranked | 7 | Revenue Integrity |
| `q9_monthly_readmission_trend.csv` | Monthly inpatient index discharges and readmission rate, complete months | 23 | Admissions & Readmissions |
| `q10_admission_source_profile.csv` | Admission-source volume and readmission rate | 3 | Admissions & Readmissions |
| `q11_discharge_disposition_profile.csv` | Discharge-disposition mix and readmission rate | 4 | Admissions & Readmissions |
| `q12_patient_encounter_bands.csv` | Patients and encounters by encounter-count band | 7 | Patients & Provider Network |
| `q13_patient_utilization_deciles.csv` | Encounter concentration by patient utilization decile | 10 | Patients & Provider Network |
| `q14_provider_specialty_profile.csv` | Provider specialty volume, reach, and provider counts | 12 | Patients & Provider Network |

`exports/manifest.json` records both source query files, snapshot date, row counts, and SHA-256 for each export. Amounts are in fictional dollars; percentage columns are on a 0–100 scale. Q1 rolling columns are up-to-3-month averages (partial for the first two months). Q5 includes 2025-12 with only 3 index discharges because the complete-follow-up cutoff is 2025-12-01; it feeds the historical overall readmission KPI only. Q9 is the complete-month trend for the Admissions dashboard and excludes that partial December. Q12 and Q13 include all 5,000 enrollees, with zero-use patients retained. Q13 uses descending encounter count then ascending `patient_id` as the deterministic decile tie-breaker.

## Reproducible verification

From the repository root, after generating the default local raw dataset:

```bash
python -m generator.generate_data --output-dir data/raw
python analysis/verify_analytics.py
```

The verifier uses only the Python standard library. It independently reconstructs all 14 result sets from `data/raw/*.csv` using `Decimal` arithmetic and checks every exported row and column, including ordering and rounded values. It also confirms each export's synthetic flag. The expected output is 14 `PASS` lines ending with:

```text
ALL 14 FROZEN EXPORTS MATCH INDEPENDENT RAW-CSV RECOMPUTATION
```

See [`docs/ANALYTICAL_QUERIES.md`](../docs/ANALYTICAL_QUERIES.md) for the core metric definitions, [`docs/EXPANDED_ANALYTICS.md`](../docs/EXPANDED_ANALYTICS.md) for Q9–Q14, and [`docs/VALIDATION_RECORD.md`](../docs/VALIDATION_RECORD.md) for verification limits. These checks establish agreement with this frozen synthetic dataset, not real-world validity.
