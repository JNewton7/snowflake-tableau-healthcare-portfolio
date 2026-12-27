# Validation Record

## Live Snowflake run — 2026-12-26

The default dataset (generator version 1.0.0, schema version 1.0.0, seed `20261226`) was loaded into a Snowflake trial account. The run used the CSV files in `data/raw/` with their SHA-256 checksums recorded in `data/raw/manifest.json`.

### Result

**All six files loaded successfully with zero errors, and all live validation checks returned zero failures.**

Snowflake reported server version `10.44.109`. The `PORTFOLIO_DB.HEALTH_ANALYTICS` schema contains the six tables below. The X-Small `PORTFOLIO_WH` warehouse was created with `AUTO_SUSPEND = 60`, `AUTO_RESUME = TRUE`, and `INITIALLY_SUSPENDED = TRUE`; after the final validation run it was explicitly suspended. Live warehouse metadata confirmed `SUSPENDED`, `X-Small`, auto-suspend 60, and auto-resume enabled.

### Loaded row counts

| Table | CSV rows / Snowflake rows | COPY status | Errors |
|---|---:|---|---:|
| `DIM_DATE` | 731 | `LOADED` | 0 |
| `DIM_PAYER` | 4 | `LOADED` | 0 |
| `DIM_PROVIDER` | 150 | `LOADED` | 0 |
| `DIM_PATIENT` | 5,000 | `LOADED` | 0 |
| `FACT_ENCOUNTER` | 20,000 | `LOADED` | 0 |
| `FACT_CLAIM` | 41,478 | `LOADED` | 0 |

Each `COPY INTO` reported `rows_parsed = rows_loaded`, `errors_seen = 0`, and `first_error = NULL`. The load matched CSV headers case-insensitively; blank CSV fields became SQL `NULL`.

### Live SQL checks (`sql/03_validation.sql`)

| Check | Rows checked / scope | Observed failures |
|---|---|---:|
| Row counts vs. default manifest | 6 tables | 0 variances / 0 row-count differences |
| Every row flagged synthetic | 6 tables | 0 non-synthetic rows |
| Orphan keys | Encounter → patient/provider/payer; claim → encounter/patient/provider/payer; patient → payer (8 relationships) | 0 orphans |
| Paid claim rule | 36,001 lines | 0 |
| Open claim rule | 2,193 lines | 0 |
| Denied claim rule | 3,284 lines | 0 |
| Other non-denied claim rules | 38,194 lines | 0 |
| Denial-reason allowed values | All lines with `denial_flag = TRUE` | 0 invalid |
| Amount sign and relationship bounds | 41,478 lines | 0 |
| Encounter dates, length-of-stay arithmetic, allowed types, and type-specific fields | 20,000 rows | 0 |
| Claim-to-encounter inherited fields and service date | 41,478 lines | 0 mismatches |
| Encounter payer vs. patient primary payer | 20,000 rows | 0 mismatches |
| Claim submission timing: 1–14 days after service and not after the snapshot | 41,478 lines | 0 invalid |
| Overlapping encounters for the same patient | 20,000 encounter rows, compared pairwise per patient | 0 overlapping pairs |

The claim-rule checks cover amount relationships and non-negativity, payment-date bounds, aging arithmetic against the 2026-01-31 snapshot, denial flags and allowed reason values, and required nullability. The encounter check covers inpatient admission-source and disposition values, observation rules, and same-day rules for outpatient, telehealth, and emergency encounters.

### Independent live aggregates

| Measure | Observed |
|---|---:|
| Paid claim lines | 36,001 |
| Open claim lines | 2,193 |
| Denied claim lines | 3,284 |
| Total billed amount | $66,182,199.13 |
| Total allowed amount | $31,162,447.46 |
| Total paid amount | $29,513,028.68 |
| Total outstanding amount | $1,649,418.78 |
| Patients with at least one encounter | 4,280 |
| Providers used | 150 |
| First encounter start / last encounter end | 2024-01-01 / 2025-12-31 |

These totals describe the invented dataset only. They are not real healthcare spending, reimbursement, or utilization measures.

## Core analytical query validation — 2026-12-26

The eight statements in `sql/04_analytical_queries.sql` executed successfully against Snowflake. Every returned row was then compared with an independent recomputation from the raw CSVs using Python standard-library `csv`, `Decimal`, dates, and grouping logic—not Snowflake and not the generator's internal functions.

- **8/8 queries matched**, including column names, row order, and every displayed value. The frozen outputs and the independent recomputation script are committed under `analysis/`; rerun `python analysis/verify_analytics.py` from the repository root after generating the default raw dataset.
- **86/86 result rows matched** across the eight result sets (24, 4, 5, 12, 24, 4, 6, and 7 rows).
- Cross-foot checks agree: monthly and encounter-type allowed totals both equal $31,162,447.46; payer-denial and denial-reason counts both equal 3,284 denied lines and $5,415,697.44 denied billed charges; open aging buckets sum to 2,193 lines and $1,649,418.78 outstanding.
- The query pack records a 17.65% unadjusted 30-day inpatient readmission rate on 3,020 eligible index discharges after enforcing a complete follow-up window. This differs from earlier exploratory counts that did not apply the complete-follow-up rule.

[`docs/ANALYTICAL_QUERIES.md`](ANALYTICAL_QUERIES.md) documents each metric, definition, observed snapshot, and limit. Matching the raw CSV establishes internal consistency for this frozen synthetic dataset, not real-world validity or performance.

### Expanded analytical validation — Q9–Q14

The six Phase 2 statements in `sql/05_expanded_analytics.sql` executed successfully against the loaded Snowflake tables on 2026-12-26. Each returned row was independently recomputed from the raw CSVs using standard-library Python and `Decimal` arithmetic, including ascending `patient_id` as the explicit tie-breaker for utilization deciles.

- **6/6 expanded queries matched**, with **59/59 rows** across Q9–Q14 (23, 3, 4, 7, 10, 12 rows). Combined with the core pack, the repository contains **14/14 passing result sets and 145/145 matching rows**.
- **Readmission reconciliation:** Q10 and Q11 each sum to 3,166 inpatient stays, 3,020 eligible index discharges, and 533 readmissions, reproducing the 17.65% overall rate. Q9 covers only the 23 complete months Jan 2024–Nov 2025 and sums to 3,017 index discharges / 533 readmissions = 17.67%; it excludes the partial final month from the plotted trend.
- **Patient reconciliation:** Q12 bands sum to 5,000 patients and 20,000 encounters; the 720 zero-use enrollees are 14.40%, and 447 enrollees (413 + 34) have 10+ encounters. Q13 has ten groups of 500, sums to 20,000 encounters, and puts 6,439 encounters (32.20%) in the top decile.
- **Provider reconciliation:** Q14 sums to 150 providers, 150 active providers, 20,000 encounters, and 12 specialties; the top four specialties account for 67.45% of encounters.

The definitions, detailed results, and limits are in [`docs/EXPANDED_ANALYTICS.md`](EXPANDED_ANALYTICS.md). The tracked verifier now checks all 14 exports and ends with `ALL 14 FROZEN EXPORTS MATCH INDEPENDENT RAW-CSV RECOMPUTATION`.

## Tableau Public initial release — 2026-12-26

*Historical record of the original two-dashboard release. The current tracked workbook, links, and verification are in the expanded-publication section below.*

The workbook [`tableau/Snowflake_Tableau_Portfolio_Public.twbx`](../tableau/Snowflake_Tableau_Portfolio_Public.twbx) was built and saved in Tableau Public 2026.3 and published from that signed-in desktop app to the profile of Joe Newton. The public page showed the published workbook and its Revenue Integrity view; the Tableau Public profile listed exactly one vizz after cleanup.

- **Live workbook:** [Snowflake_Tableau_Portfolio](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATARevenueIntegrity).
- **Contents:** eight embedded `.hyper` extracts, eight worksheets, and two fixed 1200 × 800 dashboards titled `SYNTHETIC DATA | Utilization & Cost` and `SYNTHETIC DATA | Revenue Integrity`.
- **Utilization & Cost rendered content:** five KPI cards (20,000 encounters; 4,280 patients; $31.16M allowed cost proxy; $1,558.12 allowed per encounter; 17.65% 30-day readmission) plus monthly encounters, allowed cost per encounter, allowed cost by payer, allowed cost by encounter type, and inpatient length-of-stay charts. The monthly series includes all 24 months. The readmission figure is the overall complete-follow-up rate; the partial final month in Q5 is not plotted as a trend.
- **Revenue Integrity rendered content:** five KPI cards (41,478 claim lines; 3,284 denied lines; 7.92% denial rate; $5.42M denied billed charges; $1.65M open outstanding) plus denial rate by payer, denial reasons ranked by denied lines, and open AR outstanding by six aging buckets. Both ranked charts were checked in descending order and aging buckets in chronological order.
- **Readback:** Rendered desktop workbook screenshots were inspected for both dashboards and saved as `docs/images/tableau-utilization-cost.png` and `docs/images/tableau-revenue-integrity.png`. The public browser page was opened and its rendered Revenue Integrity view and address were checked. Tableau Public displayed amounts rounded for readability (for example $31.16M and $5.42M); the underlying extracts retain the exact exported decimals.
- **Self-contained / clean package:** A saved public workbook was confirmed to reopen from its embedded extracts with no Snowflake connection or local CSV access; a second check opened the sanitized package successfully. Before committing, the tracked package was stripped of machine-specific extract paths and workbook fingerprint identifiers, then scanned for local paths, account identifiers, and credentials. Its SHA-256 is `435a858c3674ef0fa2fcaed8d4679e5c36ed3b3bb2245334fae8512bc8dafb6b`.

- **Independent workbook review:** An independent review checked package CRCs and member counts, workbook structure and titles, sorting rules, the absence of a Q5 worksheet, all ten KPI text values, and the screenshot bar/line counts and ordering. It also checked the sanitization diff, hashes, links, and the full raw-CSV recomputation. No blocking or major issues were found. Limits: the JavaScript-rendered public page was not fetched directly and server-side revision history was not inspected; the published-page observations in this record come from signed-in browser checks.
- **Publication history note:** A preliminary upload preceded the metadata cleanup described above. The same public workbook title was then republished from the sanitized copy, and an accidental duplicate proof publication was deleted. Tableau Public server-side revision history and cached copies were not inspectable from this machine.

## Expanded Tableau Public publication — four dashboards, 2026-12-26

Joe approved Phase 2 to surface operational and population data beyond the original cost/revenue views. The original two dashboards remain in the same workbook and the two new dashboards were added to the same Tableau Public workbook URL.

- **Current workbook:** [`tableau/Snowflake_Tableau_Portfolio_Public.twbx`](../tableau/Snowflake_Tableau_Portfolio_Public.twbx), **50,533 bytes**, SHA-256 `9abf6fcb1d23af18741e3d6faaf14f9d9b5572dc909d62f151f286f41d15e07b`.
- **Current package contents:** one `.twb` + **14 embedded `.hyper` extracts**; **14 datasources, 16 worksheets, four fixed 1200 × 800 dashboards, 20 windows**; no macros or external data connections are required at view time. All 14 new CSV exports are synthetic-flagged.
- **Live workbook:** [Snowflake_Tableau_Portfolio on Tableau Public](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATAUtilizationCost). The signed-in browser was checked after republishing and displayed the updated Utilization & Cost view with the revised `INPATIENT 30-DAY READMISSION` KPI and the updated public URL including `SYNTHETICDATAUtilizationCost`.
- **Added dashboards:** [Admissions & Readmissions](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATAAdmissionsReadmissions) and [Patients & Provider Network](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATAPatientsProviderNetwork), linked here using the published workbook's sheet-name convention; original Util/Revenue deep links remain unchanged.
- **Admissions & Readmissions rendered content:** five KPI cards (3,166 inpatient admissions; 4.11 average inpatient days; 3,020 eligible index discharges; 533 readmissions; 17.65% 30-day readmission rate); monthly index discharges for 23 complete months; monthly readmission rate for the same 23 months; admissions by three sources (ED 1,771; physician referral 901; direct 494); readmission rate by admission source (19.01%, 17.47%, 16.99% ordered descending); discharge disposition mix (home 2,050; home health 592; SNF 359; inpatient rehab 165). All rendered views were inspected after the final label refinements.
- **Patients & Provider Network rendered content:** five KPI cards (5,000 enrolled; 4,280 with an encounter; 4.67 encounters per active patient; 447 patients with 10+ encounters; 32.20% top-decile encounter share); encounters by 12 provider specialties sorted descending from Internal Medicine 3,786 to Orthopedics 482; patients in seven encounter-count bands in order 0 → 20+ (including 720 zero-use); encounter share for ten deciles from Top 10% 32.20% to Bottom 10% 0.00%. All rendered views were inspected after the final label refinements.
- **Screenshots:** `docs/images/tableau-admissions-readmissions.png` (SHA-256 `1fc0eb3e728e73da173fcbd21efbb762b6c7f267566a0b85763f8d9b557a0452`) and `docs/images/tableau-patients-provider-network.png` (SHA-256 `998dcf7fe208423749b339d0ec29312e5ec7776805be7652a28442ebcff9dbd9`), both 1119 × 744 crops of clean rendered views. The two original screenshots were refreshed; Utilization now carries the clearer inpatient readmission KPI label (SHA-256 `3056c77357fac88cf56c529038cc8255d64e52f12395db2c69064cc6ac057de0`); Revenue screenshot remains `87cab44d3a55a69343f90b04b20c0d5ed11412ac97a52a41efa2ca72b9114fda`. The Admissions subtitle now states `Monthly charts: Jan 2024-Nov 2025 (23 complete months)` so the date-axis boundary ticks cannot be mistaken for plotted December records.
- **Clean package:** built from a new 14-source Tableau-saved starter, stripped of machine paths/fingerprint identifiers, scanned for local paths/account IDs/tokens, and reopened from the sanitized package in Tableau Public where all four dashboards rendered. The tracked workbook is the exact sanitized copy opened for verification, with no local CSV access required.
- **Publication state:** expanded workbook republished through the signed-in Tableau Public desktop app under the existing workbook title; one workbook remains on the profile. Server-side revision history/cached copies are not inspectable from this machine; this record does not claim they were purged.
- **Independent review:** An independent review recomputed the inpatient/readmission and patient/provider metrics from raw CSVs and checked SQL definitions and denominators, all 14 exports/manifest hashes, workbook structure/sorts/sanitization, screenshots, links, and public metadata. **No blocking or major issues were found.** Four minor documentation/wording findings and the optional date-axis clarity note were fixed, and a follow-up check confirmed all five resolved. The review did not independently execute Q9–Q14 live in Snowflake, use the Tableau desktop UI, or inspect server-side revision history; the live query run and rendered-view observations in this record come from the signed-in validation. Public metadata confirmed one visible workbook, revision 1.3, and view entries for all four dashboard slugs.

**Expanded-scope limits:** the two new dashboards are descriptive synthetic views only. The readmission measure is unadjusted and inpatient-only, and provider/patient concentration is a designed generator property rather than a real-world finding.

## Local generator validation

The local `unittest` suite has 12 tests, passing on Python 3.11.9, 3.13.0, and 3.14.7. It covers deterministic reproduction, CSV/manifest checksums, synthetic identifiers, primary-key uniqueness, dimensions, encounter dates/non-overlap, claim relationships and financial/status invariants, locale-independent English date labels, and very small encounter targets.

The full default local output was also audited: all six SHA-256 hashes matched the manifest, all primary keys were unique, referential and date rules passed, and regenerating on Python 3.11 produced byte-identical CSV files.

## What this does and does not establish

**Established:** the repository's CSV output agrees with its manifest; Snowflake accepted the DDL, six compressed CSV uploads, and six `COPY INTO` loads; stored row counts match; every check listed in the live table above returned zero failures; the warehouse is suspended.

**Not established:** every convention in the data dictionary beyond the predicates checked above—for example, ID prefixes and enumerations such as `sex_at_birth`, `payer_type`, and specialty are generator-test concerns, not exhaustive live SQL checks; the SQL checks were not mutation-tested against deliberately corrupted rows in Snowflake; clinical, actuarial, or real-world validity of the invented patterns; Tableau server-side revision history or live data-refresh behavior; independent anonymous browser rendering of the two new deep links; performance at larger scale; behavior after changing the seed. A fresh default load is reproducible from the generator, not an ongoing live data feed.
