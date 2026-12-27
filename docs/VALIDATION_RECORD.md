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

## Analytical query validation — 2026-12-26

The eight statements in `sql/04_analytical_queries.sql` executed successfully against Snowflake. Every returned row was then compared with an independent recomputation from the raw CSVs using Python standard-library `csv`, `Decimal`, dates, and grouping logic—not Snowflake and not the generator's internal functions.

- **8/8 queries matched**, including column names, row order, and every displayed value. The frozen outputs and the independent recomputation script are committed under `analysis/`; rerun `python analysis/verify_analytics.py` from the repository root after generating the default raw dataset.
- **86/86 result rows matched** across the eight result sets (24, 4, 5, 12, 24, 4, 6, and 7 rows).
- Cross-foot checks agree: monthly and encounter-type allowed totals both equal $31,162,447.46; payer-denial and denial-reason counts both equal 3,284 denied lines and $5,415,697.44 denied billed charges; open aging buckets sum to 2,193 lines and $1,649,418.78 outstanding.
- The query pack records a 17.65% unadjusted 30-day inpatient readmission rate on 3,020 eligible index discharges after enforcing a complete follow-up window. This differs from earlier exploratory counts that did not apply the complete-follow-up rule.

[`docs/ANALYTICAL_QUERIES.md`](ANALYTICAL_QUERIES.md) documents each metric, definition, observed snapshot, and limit. Matching the raw CSV establishes internal consistency for this frozen synthetic dataset, not real-world validity or performance.

## Tableau Public publication — 2026-12-26

The workbook [`tableau/Snowflake_Tableau_Portfolio_Public.twbx`](../tableau/Snowflake_Tableau_Portfolio_Public.twbx) was built and saved in Tableau Public 2026.3 and published from that signed-in desktop app to the profile of Joe Newton. The public page showed the published workbook and its Revenue Integrity view; the Tableau Public profile listed exactly one vizz after cleanup.

- **Live workbook:** [Snowflake_Tableau_Portfolio](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATARevenueIntegrity).
- **Contents:** eight embedded `.hyper` extracts, eight worksheets, and two fixed 1200 × 800 dashboards titled `SYNTHETIC DATA | Utilization & Cost` and `SYNTHETIC DATA | Revenue Integrity`.
- **Utilization & Cost rendered content:** five KPI cards (20,000 encounters; 4,280 patients; $31.16M allowed cost proxy; $1,558.12 allowed per encounter; 17.65% 30-day readmission) plus monthly encounters, allowed cost per encounter, allowed cost by payer, allowed cost by encounter type, and inpatient length-of-stay charts. The monthly series includes all 24 months. The readmission figure is the overall complete-follow-up rate; the partial final month in Q5 is not plotted as a trend.
- **Revenue Integrity rendered content:** five KPI cards (41,478 claim lines; 3,284 denied lines; 7.92% denial rate; $5.42M denied billed charges; $1.65M open outstanding) plus denial rate by payer, denial reasons ranked by denied lines, and open AR outstanding by six aging buckets. Both ranked charts were checked in descending order and aging buckets in chronological order.
- **Readback:** Rendered desktop workbook screenshots were inspected for both dashboards and saved as `docs/images/tableau-utilization-cost.png` and `docs/images/tableau-revenue-integrity.png`. The public browser page was opened and its rendered Revenue Integrity view and address were checked. Tableau Public displayed amounts rounded for readability (for example $31.16M and $5.42M); the underlying extracts retain the exact exported decimals.
- **Self-contained / clean package:** A saved public workbook was confirmed to reopen from its embedded extracts with no Snowflake connection or local CSV access; a second check opened the sanitized package successfully. Before committing, the tracked package was stripped of machine-specific extract paths and workbook fingerprint identifiers, then scanned for local paths, account identifiers, and credentials. Its SHA-256 is `435a858c3674ef0fa2fcaed8d4679e5c36ed3b3bb2245334fae8512bc8dafb6b`.

- **Independent workbook review:** An independent review checked package CRCs and member counts, workbook structure and titles, sorting rules, the absence of a Q5 worksheet, all ten KPI text values, and the screenshot bar/line counts and ordering. It also checked the sanitization diff, hashes, links, and the full raw-CSV recomputation. No blocking or major issues were found. Limits: the JavaScript-rendered public page was not fetched directly and server-side revision history was not inspected; the published-page observations in this record come from signed-in browser checks.
- **Publication history note:** A preliminary upload preceded the metadata cleanup described above. The same public workbook title was then republished from the sanitized copy, and an accidental duplicate proof publication was deleted. Tableau Public server-side revision history and cached copies were not inspectable from this machine.

## Local generator validation

The local `unittest` suite has 12 tests, passing on Python 3.11.9, 3.13.0, and 3.14.7. It covers deterministic reproduction, CSV/manifest checksums, synthetic identifiers, primary-key uniqueness, dimensions, encounter dates/non-overlap, claim relationships and financial/status invariants, locale-independent English date labels, and very small encounter targets.

The full default local output was also audited: all six SHA-256 hashes matched the manifest, all primary keys were unique, referential and date rules passed, and regenerating on Python 3.11 produced byte-identical CSV files.

## What this does and does not establish

**Established:** the repository's CSV output agrees with its manifest; Snowflake accepted the DDL, six compressed CSV uploads, and six `COPY INTO` loads; stored row counts match; every check listed in the live table above returned zero failures; the warehouse is suspended.

**Not established:** every convention in the data dictionary beyond the predicates checked above—for example, ID prefixes and enumerations such as `sex_at_birth`, `payer_type`, and specialty are generator-test concerns, not exhaustive live SQL checks; the SQL checks were not mutation-tested against deliberately corrupted rows in Snowflake; clinical, actuarial, or real-world validity of the invented patterns; correctness of the Tableau dashboards; performance at larger scale; behavior after refreshing or changing the seed. A fresh default load is reproducible from the generator, not an ongoing live data feed.
