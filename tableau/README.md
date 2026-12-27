# Tableau Dashboard Build Record

**Status: published.** The interactive workbook is live at [Snowflake + Tableau Healthcare Analytics Portfolio](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATARevenueIntegrity). The tracked packaged copy is [`Snowflake_Tableau_Portfolio_Public.twbx`](Snowflake_Tableau_Portfolio_Public.twbx): two fixed 1200 × 800 dashboards, eight worksheets, and eight embedded Tableau extracts. Local machine paths and workbook fingerprint identifiers were removed from the packaged workbook before publication; it was reopened to confirm it renders from the embedded extracts. Screenshots are in [`docs/images/`](../docs/images/).

Tableau Desktop Public Edition connects to files, so the frozen CSV extracts are the intended data source. They match the verified Snowflake queries in `sql/04_analytical_queries.sql` and contain only fictional data. Each CSV includes `is_synthetic = TRUE`.

## Global presentation rules

- Put **SYNTHETIC DATA** in every dashboard title and a short subtitle: "Fictional healthcare claims dataset · not real-world benchmarks."
- Identify allowed amount as a synthetic cost proxy, not actual cost or reimbursement.
- Keep every percentage on its printed 0–100 scale.
- Use one consistent palette across both dashboards, for example navy `#16324F`, teal `#2A9D8F`, amber `#E9A23B`, red-clay `#C44536`, and slate `#5B6770`. Do not rely on red/green alone to encode meaning.
- Tooltips should repeat the metric definition and synthetic status where space allows.
- Keep dashboards at a readable fixed size for publication, with titles and KPI labels large enough when embedded at 800–1000 px wide. Check a smaller viewport before publishing.

## Dashboard 1 — Utilization & Cost

**Title:** SYNTHETIC DATA | Utilization & Cost
**Subtitle:** Fictional claims dataset, 2024–2025 · allowed amount is a synthetic cost proxy

### KPI row

| KPI | Value | Source |
|---|---:|---|
| Encounters | 20,000 | Sum of `q1_monthly_utilization_cost.encounter_count` |
| Patients with an encounter | 4,280 | Snowflake `COUNT(DISTINCT patient_id)` in `fact_encounter`; not additive from monthly rows |
| Allowed cost proxy | $31,162,447.46 | Sum of `q1.total_allowed_amount` |
| Allowed per encounter | $1,558.12 | Total allowed / total encounters; not the average of monthly ratios |
| 30-day inpatient readmission rate | 17.65% | `q5_readmission_by_month`: sum of `readmissions_30d` / sum of `index_discharges` |

### Design notes for future refinement

1. **Monthly encounters and allowed cost per encounter** — `q1_monthly_utilization_cost.csv`. Bars for `encounter_count`; a second axis/line for `allowed_per_encounter`. The first two rolling-average rows are partial 1- and 2-month windows, so if using the rolling field, label it "up to 3 months." Keep the actual monthly count and ratio as the primary marks.
2. **Encounter-type profile** — `q3_encounter_type_profile.csv`. Sorted horizontal bars of `total_allowed_amount` by `encounter_type`; show `allowed_per_encounter` and `encounter_share_pct` as labels or tooltips. A companion bar of encounter count makes the volume-versus-cost contrast explicit.
3. **Payer mix: volume versus dollars** — `q2_payer_mix.csv`. Two side-by-side horizontal bars or a grouped bar for `encounter_share_pct` and `allowed_amount_share_pct` by `payer_name`. Avoid a pie alone; the question is the gap between volume share and dollar share. Label payer names as synthetic through the global title/subtitle.
4. **Inpatient length of stay** — `q4_inpatient_los_distribution.csv`. Columns for `length_of_stay_days` on the x-axis, `inpatient_stays` as the bar height, with `cumulative_pct` optionally on a second axis. Subtitle: "Inpatient encounters only · n = 3,166."
5. **30-day readmission trend** — `q5_readmission_by_month.csv`. Line for `readmission_rate_pct` over `discharge_month`, with `index_discharges` as bar context or tooltip. **Exclude or clearly annotate 2025-12-01:** it has only 3 index discharges because the complete-follow-up cutoff is 2025-12-01. The preferred published trend uses the 23 months January 2024–November 2025. Subtitle: "Unadjusted · inpatient-only readmissions · complete 30-day follow-up."

## Dashboard 2 — Revenue Integrity

**Title:** SYNTHETIC DATA | Revenue Integrity
**Subtitle:** Fictional claim lines and balances at the 2026-01-31 snapshot · allowed and paid amounts are not real reimbursement

### KPI row

| KPI | Value | Source |
|---|---:|---|
| Claim lines | 41,478 | Sum of `q6_denial_rate_by_payer.claim_lines` |
| Denied lines | 3,284 | Sum of `q6.denied_lines` / `q8.denied_lines` |
| Denial rate | 7.92% | Total denied lines / total claim lines |
| Denied billed charges | $5,415,697.44 | Sum of `q8.denied_billed_amount`; gross fictional charges, not lost profit |
| Open outstanding | $1,649,418.78 | Sum of `q7_open_ar_aging.outstanding_amount` |

### Design notes for future refinement

1. **Denial rate by payer** — `q6_denial_rate_by_payer.csv`. Horizontal bars sorted by `denial_rate_pct`, labeled with rate and `denied_lines`; include `claim_lines`, `denied_billed_amount`, and `share_of_denied_lines_pct` in tooltips. Use a rate axis that starts at zero.
2. **Open AR by aging bucket** — `q7_open_ar_aging.csv`. Bars ordered by bucket order (0–30, 31–60, 61–90, 91–180, 181–365, 366+ days), with `outstanding_amount` as bar and `pct_of_open_outstanding` as label/tooltip. Optionally show `open_lines` in tooltip. A sequential blue or amber ramp is enough; do not imply that every older bucket is automatically bad.
3. **Denial reasons ranked** — `q8_denial_reasons_ranked.csv`. Horizontal bars ordered by `reason_rank` for `denied_lines`, with `pct_of_denied_lines` and `denied_billed_amount` as labels/tooltips. Optionally plot `cumulative_pct_of_denied_lines` on a second axis to show concentration: the first two reasons account for 43.15% of denied lines.

## Authoring and publication checklist

- [x] Install/sign in to Tableau Desktop Public Edition with a Tableau Public profile.
- [x] Connect each CSV from `analysis/exports/` as a text file; confirm date fields parse and numeric fields are measures or deliberate category keys.
- [x] Build the two dashboards using the titles, KPI definitions, and sheets above.
- [x] Confirm visible titles carry SYNTHETIC DATA and no sheet suggests real-world benchmarks.
- [x] Do not plot the partial Q5 December 2025 point. Q5 is not a trend sheet in the published workbook; the readmission KPI uses the complete-follow-up overall result (533 / 3,020 = 17.65%).
- [x] Check dashboard size/readability in a fresh view and inspect the rendered values against the export values.
- [x] Save the packaged workbook, add screenshots under `docs/images/`, and update the top-level README with dashboard links.
- [x] Publish to Tableau Public; keep GitHub private until the final repository checks are complete.

See [`docs/ANALYTICAL_QUERIES.md`](../docs/ANALYTICAL_QUERIES.md) for every metric definition and observed value. The CSV field-level notes are in [`analysis/README.md`](../analysis/README.md).
