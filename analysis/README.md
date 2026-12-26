# Analysis Outputs

This folder contains the frozen, verified results that feed the Tableau dashboards. Every row is synthetic; each CSV carries `is_synthetic = TRUE`.

## Exports

`exports/` is a snapshot of the eight Snowflake queries in [`sql/04_analytical_queries.sql`](../sql/04_analytical_queries.sql), executed 2026-12-26. The CSVs are normalized outputs for Tableau Public rather than a substitute for the SQL.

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

`exports/manifest.json` records the source query file, snapshot date, row counts, and SHA-256 for each export. Amounts are in fictional dollars; percentage columns are on a 0–100 scale. Q1 rolling columns are up-to-3-month averages (partial for the first two months). Q5 includes 2025-12 with only 3 index discharges because the complete-follow-up cutoff is 2025-12-01; exclude or annotate that partial month in a trend view.

## Reproducible verification

From the repository root, after generating the default local raw dataset:

```bash
python -m generator.generate_data --output-dir data/raw
python analysis/verify_analytics.py
```

The verifier uses only the Python standard library. It independently reconstructs all eight result sets from `data/raw/*.csv` using `Decimal` arithmetic and checks every exported row and column, including ordering and rounded values. It also confirms each export's synthetic flag. The expected output is eight `PASS` lines ending with:

```text
ALL 8 FROZEN EXPORTS MATCH INDEPENDENT RAW-CSV RECOMPUTATION
```

See [`docs/ANALYTICAL_QUERIES.md`](../docs/ANALYTICAL_QUERIES.md) for metric definitions, observed values, and limits. These checks establish agreement with this frozen synthetic dataset, not real-world validity.
