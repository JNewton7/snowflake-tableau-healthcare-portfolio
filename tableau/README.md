# Tableau Dashboard Build Record

**Status: published — expanded edition.** The interactive workbook is live at [Snowflake + Tableau Healthcare Analytics Portfolio](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATAUtilizationCost). The tracked packaged copy is [`Snowflake_Tableau_Portfolio_Public.twbx`](Snowflake_Tableau_Portfolio_Public.twbx): **four** fixed 1200 × 800 dashboards, 16 worksheets, and 14 embedded Tableau extracts. Local machine paths and workbook fingerprint identifiers were removed from the packaged workbook before publication; it was reopened to confirm it renders from the embedded extracts alone. Screenshots for all four dashboards are in [`docs/images/`](../docs/images/).

Tableau Desktop Public Edition connects to files, so the frozen CSV extracts are the data source. They match the verified Snowflake queries in `sql/04_analytical_queries.sql` (Q1–Q8) and `sql/05_expanded_analytics.sql` (Q9–Q14) and contain only fictional data. Each CSV includes `is_synthetic = TRUE`.

## Global presentation rules

- Put **SYNTHETIC DATA** in every dashboard title and a short subtitle: "Fictional healthcare claims dataset · not real-world benchmarks."
- Identify allowed amount as a synthetic cost proxy, not actual cost or reimbursement.
- Keep every percentage on its printed 0–100 scale.
- Use one consistent palette across all four dashboards, for example navy `#16324F`, teal `#2A8C82`, amber `#D98B1F`, red-clay `#C44536`, and slate `#546E7A`. Do not rely on red/green alone to encode meaning.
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
5. **30-day readmission trend** — this concept moved to the expanded Admissions & Readmissions dashboard using `q9_monthly_readmission_trend.csv` so the published trend covers exactly the 23 complete months January 2024–November 2025. Q5 remains the historical overall-KPI source and includes the partial December row for transparency.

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

## Dashboard 3 — Admissions & Readmissions

**Title:** SYNTHETIC DATA | Admissions & Readmissions
**Subtitle:** Fictional inpatient stays · monthly charts Jan 2024–Nov 2025 (23 complete months) · unadjusted inpatient-only readmissions; not a benchmark
**Published:** [Admissions & Readmissions on Tableau Public](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATAAdmissionsReadmissions)

This dashboard was added in Phase 2 to show the operational richness of the encounter table beyond financial measures.

| KPI | Value | Source |
|---|---:|---|
| Inpatient admissions | 3,166 | Count of inpatient `fact_encounter` rows / sum of `q10.inpatient_admissions` |
| Average inpatient length of stay | 4.11 days | Mean `length_of_stay_days` over all 3,166 inpatient stays / Q10–Q11 |
| Eligible index discharges | 3,020 | Inpatient stays ending on or before 2025-12-01, with 30 observable follow-up days |
| 30-day readmissions | 533 | Eligible index stays followed by the patient's next inpatient start 1–30 days later / sum of Q10–Q11 |
| 30-day readmission rate | 17.65% | 533 / 3,020; unadjusted, all-cause, inpatient-only |

**Published views:** monthly index discharges (Q9, 23 complete months), monthly readmission rate (Q9), admissions by source (Q10 volume), readmission rate by admission source (Q10 rate), and discharge disposition mix (Q11 volume). Volume and average LOS use all inpatient stays; readmission rates use eligible index discharges only. Q9's complete-month total is 3,017 index discharges / 533 readmissions = 17.67%; the 17.65% KPI includes all 3,020 eligible stays. The chart deliberately does not show risk adjustment, ED returns, observation returns, or real-world quality benchmarks.

## Dashboard 4 — Patients & Provider Network

**Title:** SYNTHETIC DATA | Patients & Provider Network
**Subtitle:** Fictional enrollees and providers, 2024–2025 · all 5,000 enrollees and 150 providers included; descriptive patterns only
**Published:** [Patients & Provider Network on Tableau Public](https://public.tableau.com/app/profile/joe.newton4302/viz/Snowflake_Tableau_Portfolio/SYNTHETICDATAPatientsProviderNetwork)

| KPI | Value | Source |
|---|---:|---|
| Enrolled patients | 5,000 | Total `dim_patient` rows / sum of `q12.patients` |
| Patients with an encounter | 4,280 | Enrollees in non-zero Q12 bands; 85.60% of enrollees |
| Encounters per active patient | 4.67 | 20,000 encounters / 4,280 active patients |
| Patients with 10+ encounters | 447 | Q12 bands `10-19` (413) + `20+` (34); 8.94% of all enrollees |
| Top 10% share of encounters | 32.20% | `q13.pct_of_encounters` for decile 1 (top 500 enrollees) |

**Published views:** encounters by provider specialty (Q14, sorted descending), patients by encounter-count band (Q12, band order 0 → 20+), and encounter share by patient utilization decile (Q13, decile 1 highest → bottom 10%). All 5,000 enrollees are included; the 720 zero-use enrollees stay in the denominator and span the bottom two deciles (220 in Decile 9, 500 in Bottom 10%). All 150 providers had at least one encounter. These are descriptive synthetic patterns, not patient risk, provider efficiency, or causal findings.

## Authoring and publication checklist

- [x] Install/sign in to Tableau Desktop Public Edition with a Tableau Public profile.
- [x] Connect each CSV from `analysis/exports/` as a text file; confirm date fields parse and numeric fields are measures or deliberate category keys.
- [x] Build the original two dashboards, then add the Phase 2 Admissions & Readmissions and Patients & Provider Network dashboards.
- [x] Confirm visible titles carry SYNTHETIC DATA and no sheet suggests real-world benchmarks.
- [x] Do not plot the partial Q5 December 2025 point. Q5 is not a trend sheet in the published workbook; the readmission KPI uses the complete-follow-up overall result (533 / 3,020 = 17.65%).
- [x] Check dashboard size/readability in a fresh view and inspect the rendered values against the export values.
- [x] Save the packaged workbook, add screenshots under `docs/images/`, and update the top-level README with dashboard links.
- [x] Publish to Tableau Public after final checks; complete repository checks before public release.
- [x] Expanded scope: added six validated queries, six new extracts (three per new dashboard), eight new worksheets, two new dashboards, updated screenshots and publication checks.

See [`docs/ANALYTICAL_QUERIES.md`](../docs/ANALYTICAL_QUERIES.md) for Q1–Q8 metric definitions, [`docs/EXPANDED_ANALYTICS.md`](../docs/EXPANDED_ANALYTICS.md) for Q9–Q14, and [`analysis/README.md`](../analysis/README.md) for CSV field notes. The workbook contains **14 datasources, 16 worksheets, four dashboards, and 20 windows** in its final expanded form.
