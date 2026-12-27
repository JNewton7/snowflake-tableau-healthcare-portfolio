"""Recompute all 14 analytics result sets from raw CSVs and check frozen exports."""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP


def read(name):
    with open(f"data/raw/{name}.csv", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def D(value):
    return Decimal(str(value))


def R(value, places):
    return D(value).quantize(Decimal("1").scaleb(-places), rounding=ROUND_HALF_UP)


encounters = read("fact_encounter")
claims = read("fact_claim")
payers = {r["payer_id"]: r for r in read("dim_payer")}
patients = read("dim_patient")
providers = {r["provider_id"]: r for r in read("dim_provider")}

enc_allowed = defaultdict(Decimal)
for c in claims:
    enc_allowed[c["encounter_id"]] += D(c["allowed_amount"])
enc_cost = {e["encounter_id"]: enc_allowed[e["encounter_id"]] for e in encounters}
total_allowed = sum(enc_cost.values(), Decimal(0))

EXPORT_FILES = {
    "Q1": "q1_monthly_utilization_cost.csv",
    "Q2": "q2_payer_mix.csv",
    "Q3": "q3_encounter_type_profile.csv",
    "Q4": "q4_inpatient_los_distribution.csv",
    "Q5": "q5_readmission_by_month.csv",
    "Q6": "q6_denial_rate_by_payer.csv",
    "Q7": "q7_open_ar_aging.csv",
    "Q8": "q8_denial_reasons_ranked.csv",
    "Q9": "q9_monthly_readmission_trend.csv",
    "Q10": "q10_admission_source_profile.csv",
    "Q11": "q11_discharge_disposition_profile.csv",
    "Q12": "q12_patient_encounter_bands.csv",
    "Q13": "q13_patient_utilization_deciles.csv",
    "Q14": "q14_provider_specialty_profile.csv",
}
actual_sets = {}
for qid, filename in EXPORT_FILES.items():
    with open(f"analysis/exports/{filename}", newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows or any(row.pop("is_synthetic", None) != "TRUE" for row in rows):
        raise AssertionError(f"{qid}: export is missing TRUE synthetic flags")
    actual_sets[qid] = {"rows": rows}
expected_sets = {}


def compare(qid, expected):
    actual = actual_sets[qid]["rows"]
    if len(actual) != len(expected):
        raise AssertionError(f"{qid}: expected {len(expected)} rows, got {len(actual)}")
    for i, (a, e) in enumerate(zip(actual, expected)):
        if set(a) != set(e):
            raise AssertionError(f"{qid} row {i}: columns differ {set(a) ^ set(e)}")
        for key, ev in e.items():
            av = a[key]
            if ev is None:
                ok = av in (None, "")
            elif isinstance(ev, (Decimal, int)):
                ok = av is not None and D(av) == D(ev)
            else:
                ok = str(av) == str(ev)
            if not ok:
                raise AssertionError(f"{qid} row {i} {key}: expected {ev!r}, export contains {av!r}")
    expected_sets[qid] = expected
    print(f"{qid}: PASS ({len(expected)} rows)")


# Q1 Monthly utilization and allowed cost trend.
monthly = {}
for e in encounters:
    m = e["encounter_start_date"][:7] + "-01"
    b = monthly.setdefault(m, {"count": 0, "patients": set(), "allowed": Decimal(0)})
    b["count"] += 1
    b["patients"].add(e["patient_id"])
    b["allowed"] += enc_cost[e["encounter_id"]]
months = sorted(monthly)
q1 = []
for i, m in enumerate(months):
    b = monthly[m]
    window = [monthly[x] for x in months[max(0, i - 2):i + 1]]
    avg_enc = sum(D(x["allowed"]) / D(x["count"]) for x in window) / len(window)
    avg_vol = sum(x["count"] for x in window) / D(len(window))
    if i == 0:
        mom = None
    else:
        prev = monthly[months[i - 1]]["count"]
        mom = R(D(100) * D(b["count"] - prev) / D(prev), 1)
    q1.append({
        "month_start": m,
        "encounter_count": b["count"],
        "unique_patients": len(b["patients"]),
        "total_allowed_amount": R(b["allowed"], 2),
        "allowed_per_encounter": R(D(b["allowed"]) / D(b["count"]), 2),
        "allowed_per_encounter_3mo_avg": R(avg_enc, 2),
        "encounters_3mo_avg": R(avg_vol, 1),
        "encounters_mom_pct_change": mom,
    })
compare("Q1", q1)

# Q2 Payer mix and allowed cost profile.
pt = {}
for e in encounters:
    b = pt.setdefault(e["payer_id"], {"enc": 0, "pat": set(), "allowed": Decimal(0)})
    b["enc"] += 1
    b["pat"].add(e["patient_id"])
    b["allowed"] += enc_cost[e["encounter_id"]]
q2 = []
for pid, b in sorted(pt.items(), key=lambda kv: -kv[1]["enc"]):
    p = payers[pid]
    q2.append({
        "payer_id": pid, "payer_name": p["payer_name"], "payer_type": p["payer_type"],
        "encounter_count": b["enc"], "unique_patients": len(b["pat"]),
        "encounter_share_pct": R(D(100) * D(b["enc"]) / D(len(encounters)), 2),
        "total_allowed_amount": R(b["allowed"], 2),
        "allowed_amount_share_pct": R(D(100) * b["allowed"] / total_allowed, 2),
        "allowed_per_encounter": R(b["allowed"] / D(b["enc"]), 2),
    })
compare("Q2", q2)

# Q3 Encounter-type utilization and allowed cost profile.
tt = {}
for e in encounters:
    b = tt.setdefault(e["encounter_type"], {"enc": 0, "pat": set(), "allowed": Decimal(0), "los": 0})
    b["enc"] += 1
    b["pat"].add(e["patient_id"])
    b["allowed"] += enc_cost[e["encounter_id"]]
    b["los"] += int(e["length_of_stay_days"])
q3 = []
for typ, b in sorted(tt.items(), key=lambda kv: -kv[1]["enc"]):
    q3.append({
        "encounter_type": typ, "encounter_count": b["enc"], "unique_patients": len(b["pat"]),
        "encounter_share_pct": R(D(100) * D(b["enc"]) / D(len(encounters)), 2),
        "total_allowed_amount": R(b["allowed"], 2),
        "allowed_per_encounter": R(b["allowed"] / D(b["enc"]), 2),
        "avg_length_of_stay_days": R(D(b["los"]) / D(b["enc"]), 2),
    })
compare("Q3", q3)

# Q4 Inpatient length-of-stay distribution.
los = defaultdict(int)
for e in encounters:
    if e["encounter_type"] == "Inpatient":
        los[int(e["length_of_stay_days"])] += 1
total_los = sum(los.values())
q4, running = [], 0
for length in sorted(los):
    count = los[length]
    running += count
    q4.append({
        "length_of_stay_days": length, "inpatient_stays": count,
        "pct_of_inpatient_stays": R(D(100) * D(count) / D(total_los), 2),
        "cumulative_pct": R(D(100) * D(running) / D(total_los), 2),
    })
compare("Q4", q4)

# Q5 All-cause 30-day inpatient readmission rate by discharge month.
stays = defaultdict(list)
for e in encounters:
    if e["encounter_type"] == "Inpatient":
        stays[e["patient_id"]].append(e)
for rows in stays.values():
    rows.sort(key=lambda e: (e["encounter_start_date"], e["encounter_end_date"], e["encounter_id"]))
cutoff = date(2025, 12, 31) - timedelta(days=30)
rm = defaultdict(lambda: [0, 0])
for rows in stays.values():
    for i, e in enumerate(rows):
        discharge = date.fromisoformat(e["encounter_end_date"])
        if discharge > cutoff:
            continue
        month = discharge.isoformat()[:7] + "-01"
        rm[month][0] += 1
        if i + 1 < len(rows):
            next_start = date.fromisoformat(rows[i + 1]["encounter_start_date"])
            if 1 <= (next_start - discharge).days <= 30:
                rm[month][1] += 1
q5 = []
for m in sorted(rm):
    index, readmit = rm[m]
    q5.append({"discharge_month": m, "index_discharges": index, "readmissions_30d": readmit,
               "readmission_rate_pct": R(D(100) * D(readmit) / D(index), 2)})
compare("Q5", q5)
print("  Q5 overall eligible/readmitted:", sum(v[0] for v in rm.values()), sum(v[1] for v in rm.values()),
      "rate_pct=", R(D(100) * D(sum(v[1] for v in rm.values())) / D(sum(v[0] for v in rm.values())), 2))

# Q6 Claim-line denial rate by payer.
pl = {}
for c in claims:
    b = pl.setdefault(c["payer_id"], {"lines": 0, "denied": 0, "billed": Decimal(0), "denied_billed": Decimal(0)})
    b["lines"] += 1
    b["billed"] += D(c["billed_amount"])
    if c["denial_flag"] == "TRUE":
        b["denied"] += 1
        b["denied_billed"] += D(c["billed_amount"])
total_denied = sum(b["denied"] for b in pl.values())
q6 = []
for pid, b in pl.items():
    p = payers[pid]
    q6.append({
        "payer_id": pid, "payer_name": p["payer_name"], "payer_type": p["payer_type"],
        "claim_lines": b["lines"], "denied_lines": b["denied"],
        "denial_rate_pct": R(D(100) * D(b["denied"]) / D(b["lines"]), 2),
        "total_billed_amount": R(b["billed"], 2), "denied_billed_amount": R(b["denied_billed"], 2),
        "share_of_denied_lines_pct": R(D(100) * D(b["denied"]) / D(total_denied), 2),
        "avg_denied_billed_per_line": R(b["denied_billed"] / D(b["denied"]), 2),
    })
q6.sort(key=lambda r: (-r["denial_rate_pct"], -r["denied_lines"]))
compare("Q6", q6)

# Q7 Open accounts-receivable aging buckets at 2026-01-31.
snapshot = date(2026, 1, 31)
def bucket(days):
    if days <= 30: return "0-30", 1
    if days <= 60: return "31-60", 2
    if days <= 90: return "61-90", 3
    if days <= 180: return "91-180", 4
    if days <= 365: return "181-365", 5
    return "366+", 6
ab = defaultdict(lambda: {"n": 0, "balance": Decimal(0), "days": 0})
for c in claims:
    if c["claim_status"] == "Open" and D(c["outstanding_amount"]) > 0:
        days = (snapshot - date.fromisoformat(c["submitted_date"])).days
        assert days == int(c["aging_days"])
        label, _ = bucket(days)
        b = ab[label]
        b["n"] += 1; b["balance"] += D(c["outstanding_amount"]); b["days"] += days
total_open = sum(b["balance"] for b in ab.values())
q7 = []
for label, _, order in [(bucket(d)[0], 1, bucket(d)[1]) for d in [0, 31, 61, 91, 181, 366]]:
    if label in ab and not any(r["aging_bucket"] == label for r in q7):
        b = ab[label]
        q7.append({"aging_bucket": label, "open_lines": b["n"], "outstanding_amount": R(b["balance"], 2),
                   "pct_of_open_outstanding": R(D(100) * b["balance"] / total_open, 2),
                   "avg_days_outstanding": R(D(b["days"]) / D(b["n"]), 1)})
q7.sort(key=lambda r: {"0-30": 1, "31-60": 2, "61-90": 3, "91-180": 4, "181-365": 5, "366+": 6}[r["aging_bucket"]])
compare("Q7", q7)

# Q8 Denied claim-line reasons ranked.
dr = defaultdict(lambda: {"n": 0, "enc": set(), "billed": Decimal(0)})
for c in claims:
    if c["denial_flag"] == "TRUE":
        b = dr[c["denial_reason"]]
        b["n"] += 1; b["enc"].add(c["encounter_id"]); b["billed"] += D(c["billed_amount"])
ordered = sorted(dr.items(), key=lambda kv: (-kv[1]["n"], -kv[1]["billed"], kv[0]))
total_denied_billed = sum(b["billed"] for _, b in ordered)
q8, cumulative = [], 0
for rank, (reason, b) in enumerate(ordered, 1):
    cumulative += b["n"]
    q8.append({
        "reason_rank": rank, "denial_reason": reason, "denied_lines": b["n"],
        "affected_encounters": len(b["enc"]), "denied_billed_amount": R(b["billed"], 2),
        "pct_of_denied_lines": R(D(100) * D(b["n"]) / D(total_denied), 2),
        "pct_of_denied_billed": R(D(100) * b["billed"] / total_denied_billed, 2),
        "cumulative_pct_of_denied_lines": R(D(100) * D(cumulative) / D(total_denied), 2),
    })
compare("Q8", q8)

# Q9-Q14 expanded pack. The readmission definition is shared: next Inpatient stay
# for the same patient starting 1-30 days after an eligible index discharge.
def readmitted_next(rows, i):
    if i + 1 >= len(rows):
        return False
    discharge = date.fromisoformat(rows[i]["encounter_end_date"])
    next_start = date.fromisoformat(rows[i + 1]["encounter_start_date"])
    return 1 <= (next_start - discharge).days <= 30


# Q9 Monthly inpatient index discharges and readmission rate, complete months only.
q9_monthly = defaultdict(lambda: [0, 0])
for rows in stays.values():
    for i, e in enumerate(rows):
        discharge = date.fromisoformat(e["encounter_end_date"])
        if discharge > cutoff or discharge >= date(2025, 12, 1):
            continue
        month = discharge.isoformat()[:7] + "-01"
        q9_monthly[month][0] += 1
        q9_monthly[month][1] += int(readmitted_next(rows, i))
q9 = []
for m in sorted(q9_monthly):
    index, readmit = q9_monthly[m]
    q9.append({
        "discharge_month": m,
        "index_discharges": index,
        "readmissions_30d": readmit,
        "readmission_rate_pct": R(D(100) * D(readmit) / D(index), 2),
    })
compare("Q9", q9)

# Q10 Admission-source profile and readmission rate by source.
source_totals = defaultdict(lambda: {"n": 0, "los": 0, "eligible": 0, "readmit": 0})
for rows in stays.values():
    for i, e in enumerate(rows):
        b = source_totals[e["admission_source"]]
        b["n"] += 1
        b["los"] += int(e["length_of_stay_days"])
        if date.fromisoformat(e["encounter_end_date"]) <= cutoff:
            b["eligible"] += 1
            b["readmit"] += int(readmitted_next(rows, i))
total_inpatient = sum(b["n"] for b in source_totals.values())
q10 = []
for source, b in sorted(source_totals.items(), key=lambda kv: (-kv[1]["n"], kv[0])):
    q10.append({
        "admission_source": source,
        "inpatient_admissions": b["n"],
        "share_of_inpatient_admissions_pct": R(D(100) * D(b["n"]) / D(total_inpatient), 2),
        "avg_length_of_stay_days": R(D(b["los"]) / D(b["n"]), 2),
        "eligible_index_discharges": b["eligible"],
        "readmissions_30d": b["readmit"],
        "readmission_rate_pct": R(D(100) * D(b["readmit"]) / D(b["eligible"]), 2),
    })
compare("Q10", q10)

# Q11 Discharge-disposition profile and readmission rate by disposition.
disposition_totals = defaultdict(lambda: {"n": 0, "los": 0, "eligible": 0, "readmit": 0})
for rows in stays.values():
    for i, e in enumerate(rows):
        b = disposition_totals[e["discharge_disposition"]]
        b["n"] += 1
        b["los"] += int(e["length_of_stay_days"])
        if date.fromisoformat(e["encounter_end_date"]) <= cutoff:
            b["eligible"] += 1
            b["readmit"] += int(readmitted_next(rows, i))
total_discharges = sum(b["n"] for b in disposition_totals.values())
q11 = []
for disposition, b in sorted(disposition_totals.items(), key=lambda kv: (-kv[1]["n"], kv[0])):
    q11.append({
        "discharge_disposition": disposition,
        "inpatient_discharges": b["n"],
        "share_of_inpatient_discharges_pct": R(D(100) * D(b["n"]) / D(total_discharges), 2),
        "avg_length_of_stay_days": R(D(b["los"]) / D(b["n"]), 2),
        "eligible_index_discharges": b["eligible"],
        "readmissions_30d": b["readmit"],
        "readmission_rate_pct": R(D(100) * D(b["readmit"]) / D(b["eligible"]), 2),
    })
compare("Q11", q11)

# Q12 Patients and encounters by encounter-count band (all 5,000 enrollees).
encounter_counts = defaultdict(int)
for e in encounters:
    encounter_counts[e["patient_id"]] += 1
band_defs = [
    (1, "0", lambda n: n == 0),
    (2, "1", lambda n: n == 1),
    (3, "2", lambda n: n == 2),
    (4, "3-4", lambda n: 3 <= n <= 4),
    (5, "5-9", lambda n: 5 <= n <= 9),
    (6, "10-19", lambda n: 10 <= n <= 19),
    (7, "20+", lambda n: n >= 20),
]
q12 = []
for order, label, predicate in band_defs:
    ns = [encounter_counts[p["patient_id"]] for p in patients if predicate(encounter_counts[p["patient_id"]])]
    n_patients = len(ns)
    n_encounters = sum(ns)
    q12.append({
        "band_order": order,
        "encounter_band": label,
        "patients": n_patients,
        "pct_of_enrolled_patients": R(D(100) * D(n_patients) / D(len(patients)), 2),
        "encounters": n_encounters,
        "pct_of_encounters": R(D(100) * D(n_encounters) / D(len(encounters)), 2),
        "avg_encounters_per_patient": R(D(n_encounters) / D(n_patients), 2) if n_patients else None,
    })
compare("Q12", q12)

# Q13 Encounter concentration by patient utilization decile.
ordered_patients = sorted(
    ({"patient_id": p["patient_id"], "count": encounter_counts[p["patient_id"]]} for p in patients),
    key=lambda r: (-r["count"], r["patient_id"]),
)
deciles = defaultdict(lambda: {"n": 0, "enc": 0, "counts": []})
for i, p in enumerate(ordered_patients):
    decile = (i * 10 // len(ordered_patients)) + 1
    b = deciles[decile]
    b["n"] += 1
    b["enc"] += p["count"]
    b["counts"].append(p["count"])
q13 = []
for decile in sorted(deciles):
    b = deciles[decile]
    label = "Top 10%" if decile == 1 else "Bottom 10%" if decile == 10 else f"Decile {decile}"
    q13.append({
        "decile_rank": decile,
        "patient_decile": label,
        "patients": b["n"],
        "min_encounters": min(b["counts"]),
        "max_encounters": max(b["counts"]),
        "encounters": b["enc"],
        "pct_of_enrolled_patients": R(D(100) * D(b["n"]) / D(len(patients)), 2),
        "pct_of_encounters": R(D(100) * D(b["enc"]) / D(len(encounters)), 2),
    })
compare("Q13", q13)

# Q14 Provider specialty profile: providers, encounters, and patient reach.
spec = {}
for p in providers.values():
    b = spec.setdefault(p["specialty"], {"providers": 0, "enc": 0, "patients": set(), "active": set()})
    b["providers"] += 1
for e in encounters:
    specialty = providers[e["provider_id"]]["specialty"]
    b = spec[specialty]
    b["enc"] += 1
    b["patients"].add(e["patient_id"])
    b["active"].add(e["provider_id"])
q14 = []
for specialty, b in sorted(spec.items(), key=lambda kv: (-kv[1]["enc"], kv[0])):
    q14.append({
        "specialty": specialty,
        "providers": b["providers"],
        "active_providers": len(b["active"]),
        "encounters": b["enc"],
        "unique_patients": len(b["patients"]),
        "share_of_encounters_pct": R(D(100) * D(b["enc"]) / D(len(encounters)), 2),
        "avg_encounters_per_provider": R(D(b["enc"]) / D(b["providers"]), 1),
        "avg_encounters_per_patient": R(D(b["enc"]) / D(len(b["patients"])), 2),
    })
compare("Q14", q14)

print("ALL 14 FROZEN EXPORTS MATCH INDEPENDENT RAW-CSV RECOMPUTATION")
print("total_allowed_all_encounters=", total_allowed)
print("total_open_outstanding=", total_open)
print("total_denied_lines=", total_denied, "total_denied_billed=", total_denied_billed)
