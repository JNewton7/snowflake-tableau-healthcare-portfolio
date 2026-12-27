# Analytical Query Pack

The eight core queries in [`sql/04_analytical_queries.sql`](../sql/04_analytical_queries.sql) turn the synthetic star schema into dashboard-ready financial and utilization measures. All eight executed successfully against Snowflake on 2026-12-26. Each result was also independently recomputed from the raw CSV files with Python `Decimal` arithmetic and matched the SQL result row for row.

The expanded Phase 2 pack adds six operational and population queries in [`sql/05_expanded_analytics.sql`](../sql/05_expanded_analytics.sql) for admissions/readmissions and patient/provider utilization. Those are documented in [EXPANDED_ANALYTICS.md](EXPANDED_ANALYTICS.md); the repository now contains **14 verified analytical queries** in total.

These are properties of an invented dataset. They are not estimates of real healthcare utilization, cost, reimbursement, or denial behavior.

## Shared definitions

- **Grain:** encounter questions use `fact_encounter` at one row per encounter; claim questions use `fact_claim` at one row per claim line.
- **Allowed cost proxy:** the sum of `allowed_amount`. It is the project's synthetic cost proxy, not actual hospital cost, payments, or negotiated reimbursement. Denied lines contribute zero allowed amount.
- **Snapshot:** outstanding balances and aging use 2026-01-31.
- **Synthetic only:** every result describes the generated data and must be labeled synthetic anywhere it is presented.

## Query index and verified snapshot

| Query | Question | Grain / rows | SQL techniques | Headline result |
|---|---|---|---|---|
| Q1 | How do encounter volume and allowed cost per encounter change by month? | Month / 24 | CTE, left join to encounter cost rollup, `LAG`, up-to-3-month rolling `AVG` windows | 20,000 encounters and $31,162,447.46 allowed across 24 months; monthly allowed per encounter ranged $1,163.30–$1,750.02. |
| Q2 | What is the payer mix by encounters and allowed dollars? | Payer / 4 | CTE, distinct counts, window totals for shares | Harbor Commercial had the largest encounter share (30.83%) and allowed-dollar share (36.28%); Medicaid had the lowest allowed per encounter ($1,120.82). |
| Q3 | How do utilization and cost profile differ by encounter type? | Encounter type / 5 | CTE, encounter-cost rollup, window share | Outpatient accounted for 51.53% of encounters; inpatient accounted for 79.04% of allowed amount at $7,779.95 per inpatient encounter. |
| Q4 | What is the inpatient length-of-stay distribution? | Inpatient LOS day / 12 | CTE, window total and cumulative running share | LOS 3 days was most common (599 stays, 18.92%); 75.81% of inpatient stays lasted 5 days or fewer. |
| Q5 | What is the unadjusted 30-day inpatient readmission rate by discharge month? | Index discharge month / 24 | CTE pipeline, `LEAD` within patient, date arithmetic, conditional flag | 3,020 eligible index discharges, 533 followed by a later inpatient stay in 1–30 days: **17.65%**. |
| Q6 | How does claim-line denial rate differ by payer? | Payer / 4 | CTE, `COUNT_IF`, conditional sums, window share of denials | Overall 3,284 of 41,478 lines denied (7.92%). Medicaid had the highest payer rate at 11.12%; Harbor Commercial had the lowest at 5.79%. |
| Q7 | How is open outstanding balance distributed by aging bucket? | Aging bucket / 6 | CTE, `DATEDIFF`, bucketing, grouped rollup, window share | 2,193 open lines and $1,649,418.78 outstanding; the 31–60 day bucket held the most balance ($518,650.48, 31.44%). |
| Q8 | Which denial reasons affect the most claim lines and billed dollars? | Denial reason / 7 | CTE, `ROW_NUMBER`, window share and cumulative share | Medical necessity and missing prior authorization were the top two reasons, together 43.15% of denied lines. |

## Q1 — Monthly utilization and allowed cost trend

**Question:** How do encounter volume and allowed cost per encounter change over the observation window?

**Grain:** one calendar month, 2024-01 through 2025-12.

**Logic:** roll claim lines up to one allowed amount per encounter, join to encounters, aggregate monthly, then use `LAG` for month-over-month encounter volume change and two rolling `AVG` windows with a maximum frame of three months. Rolling averages use unrounded per-month ratios; display columns are rounded. The first two result rows are partial 1-month and 2-month windows because the frame cannot reach before the start of the series; later rows use three months.

**Snapshot:** the 24 months sum to 20,000 encounters and $31,162,447.46 allowed. Overall allowed per encounter is $1,558.12. Monthly encounter counts ranged from 721 to 976 and monthly allowed per encounter ranged from $1,163.30 to $1,750.02. The rolling-average columns ranged from 739.0 to 913.7 encounters and from $1,400.86 to $1,699.24 allowed per encounter. The series is a synthetic pattern and is not seasonally adjusted. December 2025 has the lowest monthly allowed per encounter in this snapshot; it should not be treated as a real trend.

## Q2 — Payer mix and allowed cost profile

**Question:** How are encounters and allowed dollars distributed across the four fictional payers?

**Grain:** one payer.

**Logic:** count distinct encounters and patients for each payer; sum synthetic allowed amounts; use window totals across payers for percentage shares. A single encounter can contribute multiple claim lines, so volume share is calculated from encounters while dollar share is calculated from the allowed sum.

**Snapshot:** Synthetic Harbor Commercial leads on encounters (6,165, 30.83%) and allowed dollars ($11,307,269.00, 36.28%). Synthetic Evergreen Medicare has 5,151 encounters (25.76%). Synthetic Summit Employer Plan has 4,383 encounters (21.92%) and Synthetic Northwood Medicaid has 4,301 (21.51%). Medicaid's allowed per encounter is lowest at $1,120.82. These payer labels and differences are invented; do not infer real payer behavior.

## Q3 — Encounter-type utilization and allowed cost profile

**Question:** Which settings account for encounter volume versus allowed cost?

**Grain:** one encounter type.

**Logic:** attach an encounter-level allowed cost rollup to each encounter; aggregate counts, distinct patients, allowed sum, average allowed, and average length of stay; use a window total for encounter share.

**Snapshot:**

| Encounter type | Encounters | Encounter share | Allowed amount | Allowed per encounter | Average LOS days |
|---|---:|---:|---:|---:|---:|
| Outpatient | 10,306 | 51.53% | $2,232,572.04 | $216.63 | 0.00 |
| Inpatient | 3,166 | 15.83% | $24,631,318.10 | $7,779.95 | 4.11 |
| Emergency | 3,084 | 15.42% | $2,978,734.67 | $965.87 | 0.00 |
| Telehealth | 2,032 | 10.16% | $137,036.79 | $67.44 | 0.00 |
| Observation | 1,412 | 7.06% | $1,182,785.86 | $837.67 | 0.92 |

Inpatient encounters generate most of the synthetic allowed amount because of room-and-board, surgery, and professional-service pricing in the generator. Outpatient accounts for the largest share of encounters.

## Q4 — Inpatient length-of-stay distribution

**Question:** How long are fictional inpatient stays?

**Grain:** one observed `length_of_stay_days` value among `Inpatient` encounters only. Emergency, outpatient, telehealth, and Observation encounters are excluded.

**Logic:** group counts by day; compute a window total for percentage and a running window sum for cumulative percentage. Whole-day difference is end date minus start date.

**Snapshot:** 12 observed lengths (1–10, 12, and 14 days). Three days is the mode: 599 stays, 18.92%. Cumulative share is 50.41% through 3 days and 75.81% through 5 days. The data is synthetic, so this is not a clinical length-of-stay benchmark.

## Q5 — All-cause 30-day inpatient readmission rate

**Question:** After an inpatient discharge, how often does the same synthetic patient begin another inpatient stay within 30 days?

**Grain:** one index discharge month.

**Logic:** restrict to `Inpatient` encounters and order each patient's stays by start date. `LEAD` finds the next inpatient start. Flag `readmitted_30d = 1` when that next start is 1–30 days after the index discharge date. Exclude index stays discharged after 2025-12-01 so each included stay has a complete 30-day follow-up window through 2025-12-31. The December 2025 cell contains only 3 discharges and should not be interpreted as a stable monthly rate.

**Snapshot:** 3,020 eligible index discharges and 533 readmissions gives **17.65%** overall. Monthly rates among the 23 months through November 2025 ranged from 12.80% to 23.77%. This is an unadjusted, inpatient-only, all-cause measure using only readmissions observable inside the observation window; it does not exclude planned returns because the dataset has no planned flag, does not count ED or observation returns, and has no clinical risk adjustment.

## Q6 — Claim-line denial rate by payer

**Question:** Which fictional payer has the highest share of denied claim lines?

**Grain:** one payer.

**Logic:** count all claim lines, denied lines via `COUNT_IF(denial_flag)`, gross billed charges overall and on denied lines, then compute denial rate as denied lines divided by all lines. Use a window total for each payer's share of all denied lines.

**Snapshot:** overall 3,284 of 41,478 lines denied (7.92%).

| Payer | Claim lines | Denied lines | Denial rate | Denied billed charges | Share of denied lines |
|---|---:|---:|---:|---:|---:|
| Synthetic Northwood Medicaid | 8,984 | 999 | 11.12% | $1,597,490.35 | 30.42% |
| Synthetic Evergreen Medicare | 10,610 | 845 | 7.96% | $1,365,470.85 | 25.73% |
| Synthetic Summit Employer Plan | 9,199 | 705 | 7.66% | $1,358,144.48 | 21.47% |
| Synthetic Harbor Commercial | 12,685 | 735 | 5.79% | $1,094,591.76 | 22.38% |

The line-weighted rate differs from a dollar-weighted view. Denied billed charges are fictional gross charges, not lost revenue or profit. The payer differences were built into the generator as illustrative variation.

## Q7 — Open accounts-receivable aging buckets

**Question:** At the claim snapshot, how is outstanding balance distributed by age since submission?

**Grain:** one aging bucket. Only `claim_status = 'Open'` lines with positive outstanding amount are included.

**Logic:** calculate `days_outstanding = 2026-01-31 - submitted_date`, assign ordered buckets, aggregate counts and balances, then use a window total for percentage of open outstanding. Boundary buckets are inclusive: 0–30, 31–60, 61–90, 91–180, 181–365, and 366+ days.

**Snapshot:** 2,193 open lines and $1,649,418.78 outstanding. The largest balance is in 31–60 days (657 lines, $518,650.48, 31.44%). Altogether 14.54% of outstanding dollars are in the 366+ day bucket ($239,820.95), which reflects deliberately retained long-dated open balances in the synthetic pattern.

| Aging bucket | Open lines | Outstanding amount | Share of open outstanding | Average days outstanding |
|---|---:|---:|---:|---:|
| 0–30 | 277 | $168,003.45 | 10.19% | 25.9 |
| 31–60 | 657 | $518,650.48 | 31.44% | 45.3 |
| 61–90 | 372 | $259,723.03 | 15.75% | 74.8 |
| 91–180 | 400 | $307,257.47 | 18.63% | 134.0 |
| 181–365 | 140 | $155,963.40 | 9.46% | 270.2 |
| 366+ | 347 | $239,820.95 | 14.54% | 557.7 |

## Q8 — Denied claim-line reasons ranked

**Question:** Which denial reasons account for the most denied lines and denied billed dollars?

**Grain:** one denial reason among `denial_flag = TRUE` lines.

**Logic:** count denied lines and distinct affected encounters, sum billed charges on denied lines, rank with `ROW_NUMBER`, then use window totals and an ordered running window for shares and cumulative line share.

**Snapshot:** 3,284 denied lines and $5,415,697.44 denied billed charges. Medical necessity is first (756 lines, 23.02%), followed by missing prior authorization (661 lines, 20.13%); together they account for 43.15% of denied lines. Coding error (14.89%), eligibility or coverage (14.43%), duplicate claim (9.68%), coordination of benefits (9.32%), and timely filing (8.53%) complete the seven reasons. These are invented patterns, not industry denial benchmarks.

## Validation method

1. Executed `sql/04_analytical_queries.sql` in order against the loaded Snowflake tables; all eight statements succeeded.
2. Read every returned row with exact decimal strings where applicable.
3. Recomputed every expected row independently from the raw CSVs using Python standard-library `csv`, `Decimal`, `date`, and dictionaries. This did not use the generator's internal functions or Snowflake.
4. Compared column names and every value, including ordering and rounded display values, for all rows of all eight result sets.

**Result:** 8/8 queries matched, 86 total result rows across Q1–Q8 (24 + 4 + 5 + 12 + 24 + 4 + 6 + 7). Cross-foot checks also agree: total allowed across Q1/Q3 equals $31,162,447.46; denied lines and denied billed charges across Q6/Q8 equal 3,284 and $5,415,697.44; Q7 buckets sum to 2,193 lines and $1,649,418.78 outstanding. These checks establish internal consistency for this frozen synthetic snapshot, not real-world validity.

The frozen query outputs are committed under [`analysis/exports/`](../analysis/exports/), with checksums in its manifest. The independent check is reproducible without Snowflake: after generating the default raw dataset, run `python analysis/verify_analytics.py` from the repository root. The expanded Q9–Q14 verification is documented in [EXPANDED_ANALYTICS.md](EXPANDED_ANALYTICS.md).
