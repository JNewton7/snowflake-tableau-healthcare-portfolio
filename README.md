# Snowflake + Tableau Healthcare Analytics Portfolio

An independent portfolio project turning a **fictional healthcare claims and utilization dataset** into a governed star schema, reusable analytical SQL, and four Tableau Public dashboards.

> **Status: published — expanded edition.** The synthetic data generator, Snowflake warehouse load, 14 analytical queries, independent validation, and four interactive Tableau Public dashboards are complete. Phase 2 adds inpatient admissions/readmissions and patient/provider utilization views beyond the original cost and revenue views. The portfolio describes fictional data and synthetic patterns only.

## Live dashboards

**Explore the published workbook:** [Snowflake + Tableau Healthcare Analytics Portfolio on Tableau Public](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATARevenueIntegrity)

- [SYNTHETIC DATA | Utilization & Cost](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATAUtilizationCost) — encounters and allowed cost over time, payer and encounter-type mix, inpatient length of stay, and readmission KPIs.
- [SYNTHETIC DATA | Revenue Integrity](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATARevenueIntegrity) — denial rate by payer, denial reasons, and open accounts-receivable aging.
- [SYNTHETIC DATA | Admissions & Readmissions](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATAAdmissionsReadmissions) — inpatient index-discharge volume, monthly 30-day readmission rate, admission sources, and discharge dispositions.
- [SYNTHETIC DATA | Patients & Provider Network](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATAPatientsProviderNetwork) — encounter-count bands, concentration across patient deciles, and encounters by provider specialty.

The interactive workbook uses 14 data extracts built from the verified CSV exports and materialized inside the packaged workbook, so it does not require the Snowflake trial to stay active. Every dashboard title identifies the data as synthetic.

### Utilization & Cost

![Synthetic-data Utilization and Cost dashboard](docs/images/tableau-utilization-cost.png)

### Revenue Integrity

![Synthetic-data Revenue Integrity dashboard](docs/images/tableau-revenue-integrity.png)

### Admissions & Readmissions

![Synthetic-data Admissions and Readmissions dashboard](docs/images/tableau-admissions-readmissions.png)

### Patients & Provider Network

![Synthetic-data Patients and Provider Network dashboard](docs/images/tableau-patients-provider-network.png)

## Synthetic-data notice

**Every record in this project is fictional and produced by code in this repository.** No real patients, enrollees, providers, payers, claims, or protected health information were used. This dataset is not a sample, extract, or transformation of any real dataset.

- Patient, provider, and payer keys start with `SYN-`; procedure codes are synthetic labels.
- Payer and practice names start with `Synthetic`.
- Every table has an `is_synthetic` column, set to `TRUE` for every row.
- The data contains no names, addresses, contact details, medical-record numbers, or real provider identifiers.
- Built-in patterns are illustrative design choices, **not real-world rates, prices, clinical findings, or benchmarks**. Do not use this dataset for clinical, insurance, actuarial, reimbursement, or financial decisions.

## What the project demonstrates

1. A repeatable synthetic-data workflow with relational integrity checks.
2. Dimensional modeling and data loading in Snowflake.
3. Analytical SQL using CTEs and window functions for utilization, cost, readmissions, revenue integrity, admissions, patient concentration, and provider reach.
4. Four Tableau Public dashboards: **Utilization & Cost**, **Revenue Integrity**, **Admissions & Readmissions**, and **Patients & Provider Network**.
5. A clear validation record explaining what was checked and what was not.

## Dataset at a glance

The default run is deterministic: seed `20261226` produces the same files every time.

| Table | Grain | Default rows |
|---|---|---:|
| `dim_patient` | One fictional enrollee | 5,000 |
| `dim_provider` | One fictional provider and specialty | 150 |
| `dim_payer` | One fictional payer | 4 |
| `dim_date` | One calendar day | 731 |
| `fact_encounter` | One encounter | 20,000 |
| `fact_claim` | One claim line | 41,478 |

- **Observation window:** 2024-01-01 through 2025-12-31.
- **Claim snapshot date:** 2026-01-31.
- **Default parameters:** 5,000 patients, 150 providers, 20,000 encounters.

Generated row counts are recorded in `data/raw/manifest.json`, along with a SHA-256 checksum for each CSV.

The generator uses only the Python standard library: there are no package installations and no external data inputs.

## Model

```mermaid
erDiagram
    DIM_PAYER ||--o{ DIM_PATIENT : "primary coverage for"
    DIM_PATIENT ||--o{ FACT_ENCOUNTER : has
    DIM_PROVIDER ||--o{ FACT_ENCOUNTER : attends
    DIM_PAYER ||--o{ FACT_ENCOUNTER : covers
    DIM_DATE ||--o{ FACT_ENCOUNTER : "start date"
    FACT_ENCOUNTER ||--o{ FACT_CLAIM : "billed through"
    DIM_PATIENT ||--o{ FACT_CLAIM : "claim belongs to"
    DIM_PROVIDER ||--o{ FACT_CLAIM : "claim attributed to"
    DIM_PAYER ||--o{ FACT_CLAIM : "claim sent to"
    DIM_DATE ||--o{ FACT_CLAIM : "service date"
```

`fact_claim` carries denormalized patient, provider, and payer keys from its encounter so each line can be analyzed directly. Supported encounters are `Outpatient`, `Telehealth`, `Emergency`, `Observation`, and `Inpatient`.

### Definitions that matter

| Concept | Definition used in this dataset |
|---|---|
| Encounter | One `fact_encounter` row. `length_of_stay_days = encounter_end_date - encounter_start_date`; outpatient, emergency, and telehealth encounters are same-day. Inpatient stays have a positive length of stay. |
| Claim line | One `fact_claim` row. In this frozen extract, a line's `service_date` equals its encounter's end date. |
| Billed amount | Fictional gross charge for a line. Inpatient room-and-board lines scale with length of stay. |
| Allowed amount | Fictional covered amount for a non-denied line. Zero on a denied line. |
| Paid amount | Total assumed paid to date: equal to allowed for a `Paid` line; zero for `Open` or `Denied`. |
| Patient responsibility | Fictional cost-sharing component of allowed for a non-denied line. It is not a separate cash-receipts ledger. |
| Outstanding amount | `allowed_amount - paid_amount`; positive only for `Open` lines. |
| Claim status | `Paid` (allowed = paid), `Open` (unpaid allowed balance), or `Denied` (no allowed amount; billed amount retained). |
| Aging days | Snapshot date minus submission date, populated only for `Open` lines; otherwise null. |
| 30-day readmission | For an inpatient discharge, a later **inpatient** encounter for the same patient starting 1–30 days after that discharge. This is a deliberately simple all-cause, inpatient-only, synthetic measure; it is not a clinical or regulatory specification. |

The generator deliberately creates variation across payers, service categories, claim statuses, and time so the analysis has usable structure. For example, a share of eligible inpatient discharges receives a later readmission, and some older claims remain open at the snapshot. These patterns are invented for practice and should not be interpreted as observed healthcare behavior.

The full field list and accepted values are in [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

## Quick start

Run these commands from the repository root with Python 3.11 or newer.

```bash
# Regenerate the full default dataset into data/raw/
python -m generator.generate_data --output-dir data/raw

# Run the test suite
python -m unittest discover -s tests -v
```

On Windows, use `py -3.14 -m ...` or `python -m ...` if `python` is on PATH. The generator was tested with Python 3.11, 3.13, and 3.14.

Example with smaller parameters:

```bash
python -m generator.generate_data --output-dir data/demo --seed 7 --patients 250 --providers 36 --encounters 750
```

`--providers` must be at least 12 so every required specialty is represented. `--encounters` is the final encounter-row count; the generator adds some readmission encounters and removes an equal number of unprotected baseline records. Changing the seed, row counts, or any generator logic changes the output. Do not regenerate over a frozen snapshot once analysis results are published.

Generated files are ignored by Git because they are reproducible from the pinned generator and seed. Re-running the generator overwrites files in the chosen output directory.

## Repository layout

```text
.
├── README.md
├── analysis/
│   ├── README.md
│   ├── verify_analytics.py
│   └── exports/                  # 14 verified CSV extracts + manifest
├── docs/
│   ├── ANALYTICAL_QUERIES.md
│   ├── DATA_DICTIONARY.md
│   ├── EXPANDED_ANALYTICS.md
│   ├── VALIDATION_RECORD.md
│   └── images/
│       ├── tableau-admissions-readmissions.png
│       ├── tableau-patients-provider-network.png
│       ├── tableau-revenue-integrity.png
│       └── tableau-utilization-cost.png
├── generator/
│   ├── __init__.py
│   └── generate_data.py
├── sql/
│   ├── 00_setup.sql
│   ├── 01_create_tables.sql
│   ├── 02_load_data.sql
│   ├── 03_validation.sql
│   ├── 04_analytical_queries.sql
│   └── 05_expanded_analytics.sql
├── tableau/
│   ├── README.md                 # dashboard build record
│   └── Snowflake_Tableau_Portfolio_Public.twbx
└── tests/
    └── test_generate_data.py
```

## Snowflake workflow

These scripts were executed successfully against the portfolio Snowflake trial account on 2026-12-26. They require a role that can create a database, schema, warehouse, stage, and tables.

1. Run `sql/00_setup.sql` to create `PORTFOLIO_DB`, schema `HEALTH_ANALYTICS`, and an X-Small warehouse that auto-suspends.
2. Run `sql/01_create_tables.sql` to create the CSV format, internal stage, and six tables.
3. Generate the CSVs locally. In Snowsight, upload each file to its table-named stage subfolder: `@PORTFOLIO_DB.HEALTH_ANALYTICS.CSV_STAGE/<table>/` (for example, `.../dim_payer/dim_payer.csv`).
4. Run `sql/02_load_data.sql` to `COPY INTO` each table by matching CSV headers. Columns that are blank in CSV are treated as `NULL`.
5. Run `sql/03_validation.sql` and compare with `data/raw/manifest.json`.
6. Run `sql/04_analytical_queries.sql` for the eight core analyses, then `sql/05_expanded_analytics.sql` for the six expanded admissions and patient/provider analyses.

The X-Small warehouse is configured to auto-suspend after 60 seconds idle. It was explicitly suspended after the live validation run. Drop or suspend objects when finished; a trial has limited credits and time.

## Analytical queries

The core query pack in [`sql/04_analytical_queries.sql`](sql/04_analytical_queries.sql) uses CTEs and window functions for monthly utilization and allowed cost, payer mix, encounter-type cost, inpatient length of stay, 30-day readmissions, payer denial rates, open accounts-receivable aging, and denial reasons. The expanded pack in [`sql/05_expanded_analytics.sql`](sql/05_expanded_analytics.sql) adds monthly inpatient index discharges and readmission rate, admission-source and discharge-disposition profiles, patient encounter-count bands, utilization deciles, and provider-specialty reach. [The analytical query guide](docs/ANALYTICAL_QUERIES.md) covers Q1–Q8; [the expanded analytics guide](docs/EXPANDED_ANALYTICS.md) defines Q9–Q14 and their results.

Frozen Tableau-ready outputs of those queries are in [`analysis/exports/`](analysis/exports/), with a checksum manifest and notes in [`analysis/README.md`](analysis/README.md). After regenerating the raw data, `python analysis/verify_analytics.py` recomputes all 14 result sets independently from the raw CSVs and checks every value in the frozen exports.

Headline snapshot: 20,000 encounters across 4,280 of 5,000 enrollees; $31,162,447.46 allowed cost proxy; 7.92% claim-line denial rate; $1,649,418.78 open outstanding. There were 3,166 inpatient admissions with an average 4.11-day stay; 533 of 3,020 eligible index discharges were followed by an inpatient readmission within 30 days (17.65% unadjusted). The top 10% of enrollees accounted for 32.20% of encounters, and 720 enrollees (14.40%) had none. These are invented patterns for the portfolio, not real-world benchmarks.

## Validation

The local `unittest` suite checks a smaller deterministic dataset for:

- exact requested dimension and encounter counts, primary-key uniqueness, and complete date coverage;
- same-seed reproducibility and different-seed variation;
- synthetic identifiers, columns, and flags;
- encounter date bounds, length-of-stay rules, provider/payer keys, and non-overlapping patient encounters;
- claim-to-encounter key inheritance, submission timing, and service-date alignment;
- monetary invariants and status rules for `Paid`, `Open`, and `Denied` lines;
- CSV headers, manifest row counts, SHA-256 checksums, and repeatable file bytes.

The full default run is checked separately for output counts and manifest consistency. The Snowflake bootstrap, DDL, six-table load, and expanded validation SQL were executed live on 2026-12-26. Every row count matched; synthetic-flag, orphan-key, claim-rule, and cross-table consistency checks all returned zero failures. The [live validation record](docs/VALIDATION_RECORD.md) lists the observed results and limits. All 14 analytical queries executed successfully against Snowflake and every returned row matched an independent recomputation from the raw CSVs (14/14 result sets, 145/145 rows); the recomputation is reproducible through [`analysis/verify_analytics.py`](analysis/verify_analytics.py). The four Tableau Public dashboards were checked in rendered views and published from a self-contained workbook with 14 embedded extracts.

## Roadmap

- [x] Deterministic synthetic-data generator
- [x] Local generator tests
- [x] Snowflake database, schema, stage, tables, and warehouse created
- [x] All six CSVs loaded; live structural and relational validation passed
- [x] Eight documented analytical SQL queries executed; all results independently reconciled
- [x] Two Tableau Public dashboards published
- [x] Public release with screenshots, validation record, and dashboard links
- [x] Expanded scope: six additional validated analytical queries (Q9–Q14)
- [x] Expanded scope: two additional Tableau Public dashboards — Admissions & Readmissions and Patients & Provider Network
- [x] Expanded workbook, screenshots, documentation, and validation record updated

The project stays focused: four dashboards built on one documented synthetic model, with each number traceable back to validated SQL and an independent raw-CSV recomputation.
