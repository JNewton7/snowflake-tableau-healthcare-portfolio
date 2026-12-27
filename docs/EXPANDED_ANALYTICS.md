# Expanded Analytics: Admissions and Patient/Provider Utilization

The six queries in [`sql/05_expanded_analytics.sql`](../sql/05_expanded_analytics.sql) power the two Phase 2 dashboards. All six executed successfully against Snowflake on 2026-12-26, and every returned row was independently recomputed from the raw CSVs.

These are descriptive properties of a fictional dataset. They are **not** risk-adjusted quality measures, real admission rates, provider-efficiency findings, or healthcare benchmarks.

## Shared definitions

- **Admissions / discharges:** `fact_encounter` rows with `encounter_type = 'Inpatient'`. The same stay is an admission on its start date and a discharge on its end date.
- **Eligible index discharge:** an inpatient stay ending on or before 2025-12-01, which leaves at least 30 observable follow-up days through 2025-12-31.
- **30-day readmission:** the next inpatient encounter for that patient starts 1–30 days after the index discharge. ED and observation returns are not counted. The measure is unadjusted, all-cause, and inpatient-only.
- **Length of stay:** `encounter_end_date - encounter_start_date` in calendar days.
- **Patient utilization:** encounters per `dim_patient` row across the full 2024–2025 window. All 5,000 enrollees are included, including 720 with no encounter.
- **Provider specialty:** the synthetic specialty attribute on `dim_provider`. Individual provider identities do not exist in the data.

## Query index and verified snapshot

| Query | Question | Grain / rows | SQL techniques | Headline result |
|---|---|---|---|---|
| Q9 | How do monthly inpatient index discharges and 30-day readmission rates move? | Discharge month / 23 | CTE, `LEAD` within patient, date arithmetic, complete-month filter | 3,017 eligible index discharges across Jan 2024–Nov 2025; 533 readmissions = **17.67%** for those complete months. |
| Q10 | Where do inpatient admissions originate, and how do readmission rates vary by source? | Admission source / 3 | CTE, conditional aggregation, window share | Emergency department origin = 1,771 stays (55.94%); physician referrals had the highest source rate (19.01%). |
| Q11 | Where are inpatients discharged, and how do readmission rates vary by disposition? | Discharge disposition / 4 | CTE, conditional aggregation, window share | Home = 2,050 discharges (64.75%); home with home health = 592 (18.70%). |
| Q12 | How many patients fall into each encounter-count band? | Encounter-count band / 7 | Left join, `CASE` bands, window shares | 720 enrollees (14.40%) had no encounter; 447 (8.94% of enrollees) had 10 or more. |
| Q13 | How concentrated are encounters across the enrollee population? | Utilization decile / 10 | `ROW_NUMBER`, `COUNT(*) OVER`, decile assignment | Top 10% of enrollees accounted for **32.20%** of all encounters; bottom 10% accounted for 0.00%. |
| Q14 | Which specialties carry the encounter volume and patient reach? | Provider specialty / 12 | CTE, grouped aggregates, `COUNT(DISTINCT)`, window share | Internal Medicine led with 3,786 encounters (18.93%); all 150 providers were active. |

## Q9 — Monthly inpatient index discharges and readmission rate

**Grain:** one discharge month. **Coverage:** discharges in Jan 2024–Nov 2025, 23 complete months.

Q5 includes December 2025 with only three eligible discharges because the complete-follow-up cutoff falls on Dec 1. Q9 excludes that partial month so the trend is not distorted. It returns 3,017 index discharges and 533 readmissions (17.67%). The 17.65% overall KPI uses all 3,020 eligible index discharges, including those three December records. Monthly index discharges in the plotted series range from 109 to 152; monthly readmission rates range from 12.80% to 23.77%.

## Q10 — Admission source profile

| Admission source | Inpatient admissions | Share | Average LOS (days) | Eligible index | Readmissions | Readmission rate |
|---|---:|---:|---:|---:|---:|---:|
| Emergency department | 1,771 | 55.94% | 4.07 | 1,677 | 285 | 16.99% |
| Physician referral | 901 | 28.46% | 4.15 | 868 | 165 | 19.01% |
| Direct admission | 494 | 15.60% | 4.16 | 475 | 83 | 17.47% |
| **Total** | **3,166** | **100.00%** | **4.11** | **3,020** | **533** | **17.65%** |

Volume and average LOS use all inpatient stays; the readmission rate uses eligible index discharges only. The denominators differ. The source-rate differences are small descriptive patterns in synthetic data and should not be interpreted as clinical risk.

## Q11 — Discharge disposition profile

| Discharge disposition | Inpatient discharges | Share | Average LOS (days) | Eligible index | Readmissions | Readmission rate |
|---|---:|---:|---:|---:|---:|---:|
| Home | 2,050 | 64.75% | 4.14 | 1,952 | 348 | 17.83% |
| Home with home health | 592 | 18.70% | 4.16 | 563 | 103 | 18.29% |
| Skilled nursing facility | 359 | 11.34% | 3.87 | 345 | 57 | 16.52% |
| Inpatient rehabilitation | 165 | 5.21% | 4.10 | 160 | 25 | 15.63% |
| **Total** | **3,166** | **100.00%** | **4.11** | **3,020** | **533** | **17.65%** |

Discharge disposition is a synthetic field populated for inpatient stays. It is not a claim payment destination or proof that post-acute care was received.

## Q12 — Patients and encounters by encounter-count band

| Band | Patients | % of enrollees | Encounters | % of encounters | Average per patient |
|---|---:|---:|---:|---:|---:|
| 0 | 720 | 14.40% | 0 | 0.00% | 0.00 |
| 1 | 822 | 16.44% | 822 | 4.11% | 1.00 |
| 2 | 731 | 14.62% | 1,462 | 7.31% | 2.00 |
| 3–4 | 1,019 | 20.38% | 3,540 | 17.70% | 3.47 |
| 5–9 | 1,261 | 25.22% | 8,214 | 41.07% | 6.51 |
| 10–19 | 413 | 8.26% | 5,180 | 25.90% | 12.54 |
| 20+ | 34 | 0.68% | 782 | 3.91% | 23.00 |
| **Total** | **5,000** | **100.00%** | **20,000** | **100.00%** | **4.00** |

The 720 zero-use enrollees remain visible rather than dropping from the denominator. Active patients = 4,280 (85.60%); encounters per active patient = 4.67. Patients with 10+ encounters = 447 (413 + 34), 8.94% of all enrollees.

## Q13 — Encounter concentration by patient decile

All 5,000 enrollees are ranked by encounter count descending, with synthetic `patient_id` ascending as the deterministic tie-breaker. The rank is split into ten groups of 500.

| Patient decile | Patients | Encounters per patient (min–max) | Encounters | Share of encounters |
|---|---:|---:|---:|---:|
| Top 10% | 500 | 9–28 | 6,439 | **32.20%** |
| Decile 2 | 500 | 7–9 | 3,868 | 19.34% |
| Decile 3 | 500 | 5–7 | 2,829 | 14.15% |
| Decile 4 | 500 | 4–5 | 2,208 | 11.04% |
| Decile 5 | 500 | 3–4 | 1,691 | 8.46% |
| Decile 6 | 500 | 2–3 | 1,227 | 6.14% |
| Decile 7 | 500 | 1–2 | 958 | 4.79% |
| Decile 8 | 500 | 1 | 500 | 2.50% |
| Decile 9 | 500 | 0–1 | 280 | 1.40% |
| Bottom 10% | 500 | 0 | 0 | 0.00% |
| **Total** | **5,000** | — | **20,000** | **100.00%** |

The concentration is a designed property of the generator's encounter assignment. It describes synthetic utilization only. It is not a measure of patient risk, cost, or clinical need, and deciles contain ties split by `patient_id`.

## Q14 — Provider specialty profile

| Specialty | Providers | Active | Encounters | Share | Unique patients | Encounters per provider | Encounters per patient |
|---|---:|---:|---:|---:|---:|---:|---:|
| Internal Medicine | 13 | 13 | 3,786 | 18.93% | 2,258 | 291.2 | 1.68 |
| Hospital Medicine | 13 | 13 | 3,356 | 16.78% | 2,049 | 258.2 | 1.64 |
| Family Medicine | 13 | 13 | 3,264 | 16.32% | 2,105 | 251.1 | 1.55 |
| Emergency Medicine | 13 | 13 | 3,084 | 15.42% | 2,034 | 237.2 | 1.52 |
| Psychiatry | 12 | 12 | 1,242 | 6.21% | 1,013 | 103.5 | 1.23 |
| Cardiology | 13 | 13 | 1,117 | 5.59% | 922 | 85.9 | 1.21 |
| Pediatrics | 13 | 13 | 955 | 4.78% | 837 | 73.5 | 1.14 |
| Pulmonology | 12 | 12 | 800 | 4.00% | 718 | 66.7 | 1.11 |
| Neurology | 12 | 12 | 682 | 3.41% | 618 | 56.8 | 1.10 |
| Surgery | 12 | 12 | 668 | 3.34% | 601 | 55.7 | 1.11 |
| Oncology | 12 | 12 | 564 | 2.82% | 517 | 47.0 | 1.09 |
| Orthopedics | 12 | 12 | 482 | 2.41% | 448 | 40.2 | 1.08 |
| **Total** | **150** | **150** | **20,000** | **100.00%** | **4,280** | **133.3** | **4.67** |

The top four specialties account for 67.45% of encounters. Provider counts are nearly even (12–13 per specialty); volume reflects synthetic assignment, not real staffing or productivity. Unique-patient counts overlap across specialties.

## Validation method

1. Executed `sql/05_expanded_analytics.sql` against loaded Snowflake tables; all six statements succeeded with row counts 23, 3, 4, 7, 10, and 12.
2. Recomputed each expected result independently from raw CSVs with standard-library Python, `Decimal` arithmetic, dates, and grouping logic; used deterministic `patient_id` tie-breaking for Q13.
3. Extended `analysis/verify_analytics.py` to check all 14 exports, including column names, every displayed value, ordering, and synthetic flags.

**Result:** 14/14 queries matched, 145/145 total result rows (86 from Q1–Q8 + 59 from Q9–Q14). Cross-checks: Q10 totals 3,166 admissions, 3,020 eligible index discharges, and 533 readmissions; Q11 matches those totals; Q12 and Q13 both total 5,000 patients and 20,000 encounters; Q14 totals 150 providers and 20,000 encounters. These checks establish internal consistency for the frozen synthetic snapshot, not real-world validity or causal relationships.
