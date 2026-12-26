# Data Dictionary

All rows are synthetic. Fields named `is_synthetic` are `TRUE` for every row. Empty CSV fields represent `NULL` for nullable columns.

## Shared conventions

- Dates are ISO 8601 (`YYYY-MM-DD`). Snowflake target types are `DATE`.
- Money is stored to two decimal places in CSV and targets `NUMBER(14,2)` in Snowflake.
- Booleans are written as `TRUE` / `FALSE`.
- `date_key` is an integer `YYYYMMDD`; all other keys are descriptive strings with a `SYN-` prefix.
- Foreign keys are logical. The generator tests check relationships on a small generated dataset; `sql/03_validation.sql` rechecks the relationships listed in [VALIDATION_RECORD.md](VALIDATION_RECORD.md) on the loaded data. That record states the exact coverage and limits.

## `dim_date` — one row per calendar day

Covers 2024-01-01 through 2025-12-31 inclusive (731 rows).

| Column | Snowflake type | Definition |
|---|---|---|
| `date_key` | `NUMBER(8,0)` | Integer date key, `YYYYMMDD`; primary key. |
| `calendar_date` | `DATE` | Calendar date. |
| `year_number` | `NUMBER(4,0)` | Calendar year. |
| `quarter_number` | `NUMBER(1,0)` | Calendar quarter, 1–4. |
| `month_number` | `NUMBER(2,0)` | Calendar month, 1–12. |
| `month_name` | `VARCHAR(9)` | Full English month name. |
| `month_abbr` | `VARCHAR(3)` | Three-letter month abbreviation. |
| `day_of_week_number` | `NUMBER(1,0)` | ISO weekday: Monday = 1 through Sunday = 7. |
| `day_name` | `VARCHAR(9)` | Full English weekday name. |
| `is_weekend` | `BOOLEAN` | True for Saturday and Sunday. |
| `is_synthetic` | `BOOLEAN` | Always `TRUE`. |

## `dim_payer` — one row per fictional payer

| Column | Snowflake type | Definition |
|---|---|---|
| `payer_id` | `VARCHAR(16)` | Synthetic payer key; primary key (`SYN-PAY-001` through `SYN-PAY-004`). |
| `payer_name` | `VARCHAR(100)` | Fictional payer name, starting with `Synthetic`. |
| `payer_type` | `VARCHAR(24)` | `Commercial`, `Medicaid`, or `Medicare`. |
| `is_synthetic` | `BOOLEAN` | Always `TRUE`. |

The default payer rows are Synthetic Harbor Commercial (Commercial), Synthetic Summit Employer Plan (Commercial), Synthetic Northwood Medicaid (Medicaid), and Synthetic Evergreen Medicare (Medicare). These organizations are invented.

## `dim_provider` — one row per fictional provider

| Column | Snowflake type | Definition |
|---|---|---|
| `provider_id` | `VARCHAR(16)` | Synthetic provider key; primary key. |
| `specialty` | `VARCHAR(50)` | One of the generator's 12 specialty labels. |
| `practice_name` | `VARCHAR(100)` | Fictional practice label beginning `Synthetic Care Network`. |
| `is_synthetic` | `BOOLEAN` | Always `TRUE`. |

No real names, National Provider Identifiers, or other real provider identifiers are present. Providers are not assigned individual marketable identities.

## `dim_patient` — one row per fictional enrollee

| Column | Snowflake type | Definition / allowed values |
|---|---|---|
| `patient_id` | `VARCHAR(16)` | Synthetic enrollee key; primary key (`SYN-PAT-000001`, …). |
| `birth_date` | `DATE` | Fictional date of birth. Not a real date of birth. |
| `sex_at_birth` | `VARCHAR(12)` | `Female`, `Male`, or `Unknown`. |
| `primary_payer_id` | `VARCHAR(16)` | Logical foreign key to `dim_payer`; used as the payer on this enrollee's encounters and claim lines. |
| `is_synthetic` | `BOOLEAN` | Always `TRUE`. |

Patients have no names, addresses, phone numbers, email addresses, medical-record numbers, or other direct identifiers.

## `fact_encounter` — one row per encounter

| Column | Snowflake type | Definition / allowed values |
|---|---|---|
| `encounter_id` | `VARCHAR(20)` | Encounter key; primary key (`SYN-ENC-…`). |
| `patient_id` | `VARCHAR(16)` | Logical foreign key to `dim_patient`. |
| `provider_id` | `VARCHAR(16)` | Logical foreign key to `dim_provider`; attending/provider for the encounter. |
| `payer_id` | `VARCHAR(16)` | Logical foreign key to `dim_payer`; equals the patient's primary payer and the payer on all claim lines for the encounter. |
| `encounter_type` | `VARCHAR(20)` | `Outpatient`, `Telehealth`, `Emergency`, `Observation`, or `Inpatient`. |
| `encounter_start_date` | `DATE` | First day of the encounter; within the observation window. |
| `encounter_end_date` | `DATE` | Last day of the encounter; on or after start and within the observation window. |
| `length_of_stay_days` | `NUMBER(5,0)` | Calendar days from start through end, calculated as `end - start`. Zero for same-day outpatient, telehealth, emergency, and some observation encounters. |
| `admission_source` | `VARCHAR(40)` | Inpatient only: `Emergency department`, `Physician referral`, or `Direct admission`; otherwise `NULL`. |
| `discharge_disposition` | `VARCHAR(40)` | Inpatient: `Home`, `Home with home health`, `Skilled nursing facility`, or `Inpatient rehabilitation`. Observation: `Home` or `Home with home health`. Other types: `NULL`. |
| `is_synthetic` | `BOOLEAN` | Always `TRUE`. |

For a given patient, generated encounter intervals do not overlap. Encounters are assigned identifiers after date ordering. Some inpatient stays are followed within 30 days by another inpatient stay; that pattern is deliberately generated for the synthetic readmission exercise.

## `fact_claim` — one row per claim line

| Column | Snowflake type | Definition / allowed values |
|---|---|---|
| `claim_line_id` | `VARCHAR(20)` | Claim-line key; primary key (`SYN-CLM-…`). |
| `encounter_id` | `VARCHAR(20)` | Logical foreign key to `fact_encounter`. |
| `patient_id` | `VARCHAR(16)` | Logical foreign key to `dim_patient`; equals the encounter's patient. |
| `provider_id` | `VARCHAR(16)` | Logical foreign key to `dim_provider`; equals the encounter's provider. |
| `payer_id` | `VARCHAR(16)` | Logical foreign key to `dim_payer`; equals the encounter's payer. |
| `service_date` | `DATE` | Equals the parent encounter's `encounter_end_date` in this frozen extract. |
| `submitted_date` | `DATE` | Service date plus 1–14 synthetic days. |
| `paid_date` | `DATE` | Present only for `Paid` lines; between `submitted_date` and the snapshot date. `NULL` for `Open` or `Denied`. |
| `claim_status` | `VARCHAR(12)` | `Paid`, `Open`, or `Denied`. |
| `service_category` | `VARCHAR(40)` | Fictional service grouping such as Evaluation & Management, Laboratory, Imaging, or Surgery. |
| `procedure_code` | `VARCHAR(24)` | Synthetic code starting `SYN-`; not a real CPT, HCPCS, DRG, or revenue code. |
| `billed_amount` | `NUMBER(14,2)` | Fictional gross charge; always greater than zero. Inpatient Room & Board is charged per diem for the stay; other lines use a procedure-specific range. |
| `allowed_amount` | `NUMBER(14,2)` | Fictional covered amount for a non-denied line; greater than zero and no more than billed. `0.00` on a `Denied` line. |
| `paid_amount` | `NUMBER(14,2)` | For `Paid`: equals allowed. For `Open` or `Denied`: `0.00`. |
| `patient_responsibility` | `NUMBER(14,2)` | Fictional cost-sharing estimate for a non-denied line; no more than allowed. `0.00` on a denied line. It is not a separate cash-collections measure. |
| `outstanding_amount` | `NUMBER(14,2)` | For `Open`: equals allowed. For `Paid` or `Denied`: `0.00`. |
| `denial_flag` | `BOOLEAN` | `TRUE` exactly when `claim_status = 'Denied'`. |
| `denial_reason` | `VARCHAR(60)` | Populated only on denied lines: `Medical necessity`, `Missing prior authorization`, `Eligibility or coverage`, `Coding error`, `Duplicate claim`, `Timely filing`, or `Coordination of benefits`. |
| `aging_days` | `NUMBER(5,0)` | For `Open`: snapshot date minus `submitted_date`; otherwise `NULL`. |
| `is_synthetic` | `BOOLEAN` | Always `TRUE`. |

### Status and balance invariants

| `claim_status` | `allowed_amount` | `paid_amount` | `outstanding_amount` | `denial_flag` | `paid_date` | `aging_days` |
|---|---|---|---|---|---|---|
| `Paid` | > 0 | equals allowed | 0 | `FALSE` | populated | `NULL` |
| `Open` | > 0 | 0 | equals allowed | `FALSE` | `NULL` | snapshot − submission |
| `Denied` | 0 | 0 | 0 | `TRUE` | `NULL` | `NULL` |

On every non-denied line, `patient_responsibility` is a cost-sharing portion of `allowed_amount`. For a `Paid` line the total paid is assumed to equal the allowed amount; this simple status model does not represent separate patient-payment receipts or partial payments. Denial rates are naturally measured using `denial_flag` at the claim-line grain unless another grain is explicitly stated.

## Fixed dates and reproducibility

| Item | Value |
|---|---|
| Observation start | 2024-01-01 |
| Observation end | 2025-12-31 |
| Snapshot / as-of date | 2026-01-31 |
| Default random seed | 20261226 |

The manifest records generator and schema versions, parameters, row counts, and SHA-256 hashes. Same generator code + same parameters and seed produces byte-identical CSV files. Changing Python versions is not guaranteed to produce identical random streams; pin the generated snapshot alongside published results rather than regenerating later.
