"""Generate the fictional healthcare claims and utilization dataset.

The generator uses only the Python standard library. Every identifier is
prefixed with ``SYN-``; no real people, providers, payers, or claims are used.
"""

from __future__ import annotations

import argparse
import calendar
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Sequence

GENERATOR_VERSION = "1.0.0"
SCHEMA_VERSION = "1.0.0"
DEFAULT_SEED = 20261226

OBSERVATION_START = date(2024, 1, 1)
OBSERVATION_END = date(2025, 12, 31)
AS_OF_DATE = date(2026, 1, 31)

CENT = Decimal("0.01")
ZERO = Decimal("0.00")

TABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    "dim_date": (
        "date_key",
        "calendar_date",
        "year_number",
        "quarter_number",
        "month_number",
        "month_name",
        "month_abbr",
        "day_of_week_number",
        "day_name",
        "is_weekend",
        "is_synthetic",
    ),
    "dim_payer": (
        "payer_id",
        "payer_name",
        "payer_type",
        "is_synthetic",
    ),
    "dim_provider": (
        "provider_id",
        "specialty",
        "practice_name",
        "is_synthetic",
    ),
    "dim_patient": (
        "patient_id",
        "birth_date",
        "sex_at_birth",
        "primary_payer_id",
        "is_synthetic",
    ),
    "fact_encounter": (
        "encounter_id",
        "patient_id",
        "provider_id",
        "payer_id",
        "encounter_type",
        "encounter_start_date",
        "encounter_end_date",
        "length_of_stay_days",
        "admission_source",
        "discharge_disposition",
        "is_synthetic",
    ),
    "fact_claim": (
        "claim_line_id",
        "encounter_id",
        "patient_id",
        "provider_id",
        "payer_id",
        "service_date",
        "submitted_date",
        "paid_date",
        "claim_status",
        "service_category",
        "procedure_code",
        "billed_amount",
        "allowed_amount",
        "paid_amount",
        "patient_responsibility",
        "outstanding_amount",
        "denial_flag",
        "denial_reason",
        "aging_days",
        "is_synthetic",
    ),
}


@dataclass(frozen=True)
class GeneratorConfig:
    """Inputs that fully determine the generated dataset."""

    seed: int = DEFAULT_SEED
    patient_count: int = 5000
    provider_count: int = 150
    encounter_count: int = 20000

    def __post_init__(self) -> None:
        if self.patient_count < 1:
            raise ValueError("patient_count must be at least 1")
        if self.encounter_count < 1:
            raise ValueError("encounter_count must be at least 1")
        if self.provider_count < len(SPECIALTIES):
            raise ValueError(
                f"provider_count must be at least {len(SPECIALTIES)} "
                "so every required specialty is represented"
            )


# Built-in payer, use, and payment patterns make the synthetic data useful for
# analytics. They are illustrative design choices, not real-world estimates.
PAYER_PROFILES: tuple[dict[str, object], ...] = (
    {
        "payer_id": "SYN-PAY-001",
        "payer_name": "Synthetic Harbor Commercial",
        "payer_type": "Commercial",
        "weight": 0.30,
        "denial_rate": 0.058,
        "allowed_range": (0.48, 0.74),
        "patient_share_range": (0.14, 0.30),
    },
    {
        "payer_id": "SYN-PAY-002",
        "payer_name": "Synthetic Summit Employer Plan",
        "payer_type": "Commercial",
        "weight": 0.22,
        "denial_rate": 0.074,
        "allowed_range": (0.44, 0.69),
        "patient_share_range": (0.12, 0.28),
    },
    {
        "payer_id": "SYN-PAY-003",
        "payer_name": "Synthetic Northwood Medicaid",
        "payer_type": "Medicaid",
        "weight": 0.22,
        "denial_rate": 0.112,
        "allowed_range": (0.28, 0.47),
        "patient_share_range": (0.00, 0.05),
    },
    {
        "payer_id": "SYN-PAY-004",
        "payer_name": "Synthetic Evergreen Medicare",
        "payer_type": "Medicare",
        "weight": 0.26,
        "denial_rate": 0.078,
        "allowed_range": (0.36, 0.58),
        "patient_share_range": (0.10, 0.24),
    },
)

SPECIALTIES: tuple[str, ...] = (
    "Internal Medicine",
    "Family Medicine",
    "Pediatrics",
    "Emergency Medicine",
    "Hospital Medicine",
    "Cardiology",
    "Pulmonology",
    "Oncology",
    "Surgery",
    "Orthopedics",
    "Psychiatry",
    "Neurology",
)

AGE_BANDS: tuple[tuple[int, int, float], ...] = (
    (1, 17, 0.16),
    (18, 34, 0.18),
    (35, 49, 0.20),
    (50, 64, 0.24),
    (65, 79, 0.17),
    (80, 92, 0.05),
)

MONTH_WEIGHTS: tuple[float, ...] = (
    1.10,
    1.03,
    1.00,
    0.96,
    0.94,
    0.90,
    0.90,
    0.94,
    0.98,
    1.00,
    1.04,
    1.11,
)
MONTH_NAMES: tuple[str, ...] = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
MONTH_ABBRS: tuple[str, ...] = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
DAY_NAMES: tuple[str, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

ENCOUNTER_TYPE_WEIGHTS: tuple[tuple[str, float], ...] = (
    ("Outpatient", 0.53),
    ("Telehealth", 0.10),
    ("Emergency", 0.16),
    ("Observation", 0.07),
    ("Inpatient", 0.14),
)

INPATIENT_LOS_VALUES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14)
INPATIENT_LOS_WEIGHTS = (0.12, 0.18, 0.20, 0.15, 0.11, 0.075, 0.055, 0.04, 0.025, 0.02, 0.015, 0.01)
OBSERVATION_LOS_VALUES = (0, 1, 2)
OBSERVATION_LOS_WEIGHTS = (0.28, 0.52, 0.20)

ADMISSION_SOURCES = ("Emergency department", "Physician referral", "Direct admission")
ADMISSION_SOURCE_WEIGHTS = (0.57, 0.28, 0.15)
INPATIENT_DISPOSITIONS = ("Home", "Home with home health", "Skilled nursing facility", "Inpatient rehabilitation")
INPATIENT_DISPOSITION_WEIGHTS = (0.64, 0.19, 0.12, 0.05)
OBSERVATION_DISPOSITIONS = ("Home", "Home with home health")
OBSERVATION_DISPOSITION_WEIGHTS = (0.82, 0.18)

OUTPATIENT_SPECIALTY_WEIGHTS: tuple[tuple[str, float], ...] = (
    ("Internal Medicine", 0.29),
    ("Family Medicine", 0.25),
    ("Pediatrics", 0.07),
    ("Cardiology", 0.08),
    ("Pulmonology", 0.05),
    ("Oncology", 0.04),
    ("Orthopedics", 0.05),
    ("Surgery", 0.04),
    ("Psychiatry", 0.08),
    ("Neurology", 0.05),
)
TELEHEALTH_SPECIALTY_WEIGHTS: tuple[tuple[str, float], ...] = (
    ("Internal Medicine", 0.39),
    ("Family Medicine", 0.31),
    ("Psychiatry", 0.20),
    ("Pediatrics", 0.10),
)
INPATIENT_SPECIALTY_WEIGHTS: tuple[tuple[str, float], ...] = (
    ("Hospital Medicine", 0.62),
    ("Cardiology", 0.10),
    ("Pulmonology", 0.08),
    ("Oncology", 0.06),
    ("Surgery", 0.08),
    ("Neurology", 0.06),
)

LINE_COUNTS: dict[str, tuple[tuple[int, ...], tuple[float, ...]]] = {
    "Outpatient": ((1, 2, 3, 4), (0.44, 0.38, 0.15, 0.03)),
    "Telehealth": ((1, 2), (0.88, 0.12)),
    "Emergency": ((1, 2, 3, 4), (0.22, 0.40, 0.29, 0.09)),
    "Observation": ((1, 2, 3, 4), (0.22, 0.40, 0.28, 0.10)),
    "Inpatient": ((2, 3, 4, 5, 6), (0.18, 0.35, 0.30, 0.14, 0.03)),
}


@dataclass(frozen=True)
class ServiceDef:
    category: str
    code: str
    weight: float
    low: int
    high: int
    per_diem: bool = False


# Procedure codes are synthetic labels, not real CPT, HCPCS, DRG, or revenue codes.
SERVICE_CATALOG: dict[str, tuple[ServiceDef, ...]] = {
    "Outpatient": (
        ServiceDef("Evaluation & Management", "SYN-EM-001", 0.42, 95, 380),
        ServiceDef("Laboratory", "SYN-LAB-001", 0.16, 18, 180),
        ServiceDef("Imaging", "SYN-IMG-001", 0.11, 110, 850),
        ServiceDef("Procedure", "SYN-PROC-001", 0.11, 120, 950),
        ServiceDef("Behavioral Health", "SYN-BH-001", 0.09, 95, 240),
        ServiceDef("Pharmacy", "SYN-RX-001", 0.11, 12, 240),
    ),
    "Telehealth": (
        ServiceDef("Telehealth Evaluation & Management", "SYN-TH-001", 0.79, 55, 180),
        ServiceDef("Behavioral Health", "SYN-BH-001", 0.21, 85, 220),
    ),
    "Emergency": (
        ServiceDef("Emergency Department", "SYN-ED-001", 0.55, 450, 2400),
        ServiceDef("Imaging", "SYN-IMG-001", 0.18, 180, 1600),
        ServiceDef("Laboratory", "SYN-LAB-001", 0.15, 35, 260),
        ServiceDef("Procedure", "SYN-PROC-001", 0.07, 220, 2400),
        ServiceDef("Pharmacy", "SYN-RX-001", 0.05, 20, 260),
    ),
    "Observation": (
        ServiceDef("Observation Facility", "SYN-OBS-001", 0.55, 600, 2200),
        ServiceDef("Laboratory", "SYN-LAB-001", 0.16, 35, 240),
        ServiceDef("Imaging", "SYN-IMG-001", 0.14, 150, 1300),
        ServiceDef("Pharmacy", "SYN-RX-001", 0.08, 20, 260),
        ServiceDef("Procedure", "SYN-PROC-001", 0.07, 150, 1500),
    ),
    "Inpatient": (
        ServiceDef("Inpatient Room & Board", "SYN-FAC-001", 0.45, 1750, 4200, True),
        ServiceDef("Inpatient Professional", "SYN-IP-001", 0.20, 280, 1900),
        ServiceDef("Surgery", "SYN-SUR-001", 0.11, 1400, 13000),
        ServiceDef("Imaging", "SYN-IMG-001", 0.08, 180, 1800),
        ServiceDef("Laboratory", "SYN-LAB-001", 0.07, 30, 300),
        ServiceDef("Pharmacy", "SYN-RX-001", 0.09, 40, 1200),
    ),
}

DENIAL_REASONS: tuple[tuple[str, float], ...] = (
    ("Medical necessity", 0.23),
    ("Missing prior authorization", 0.20),
    ("Eligibility or coverage", 0.14),
    ("Coding error", 0.15),
    ("Duplicate claim", 0.10),
    ("Timely filing", 0.08),
    ("Coordination of benefits", 0.10),
)


def _weighted_choice(rng: random.Random, pairs: Sequence[tuple[object, float]]) -> object:
    values = [pair[0] for pair in pairs]
    weights = [pair[1] for pair in pairs]
    return rng.choices(values, weights=weights, k=1)[0]


def _money_from_cents(cents: int) -> Decimal:
    return (Decimal(cents) / Decimal(100)).quantize(CENT)


def _draw_charge(rng: random.Random, service: ServiceDef, length_of_stay_days: int) -> Decimal:
    multiplier = max(1, length_of_stay_days) if service.per_diem else 1
    cents = rng.randint(service.low * 100, service.high * 100) * multiplier
    return _money_from_cents(cents)


def _apply_ratio(amount: Decimal, ratio: float) -> Decimal:
    return (amount * Decimal(str(ratio))).quantize(CENT, rounding=ROUND_HALF_UP)


def _generate_payers() -> list[dict[str, object]]:
    return [
        {
            "payer_id": profile["payer_id"],
            "payer_name": profile["payer_name"],
            "payer_type": profile["payer_type"],
            "is_synthetic": True,
        }
        for profile in PAYER_PROFILES
    ]


def _generate_providers(count: int) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for index in range(1, count + 1):
        specialty = SPECIALTIES[(index - 1) % len(SPECIALTIES)]
        rows.append(
            {
                "provider_id": f"SYN-PRV-{index:03d}",
                "specialty": specialty,
                "practice_name": f"Synthetic Care Network - {specialty} Clinic",
                "is_synthetic": True,
            }
        )
    return rows


def _generate_patients(rng: random.Random, count: int) -> list[dict[str, object]]:
    band_values = [(low, high) for low, high, _ in AGE_BANDS]
    band_weights = [weight for _, _, weight in AGE_BANDS]
    payer_ids = [profile["payer_id"] for profile in PAYER_PROFILES]
    payer_weights = [profile["weight"] for profile in PAYER_PROFILES]
    rows: list[dict[str, object]] = []
    for index in range(1, count + 1):
        low, high = rng.choices(band_values, weights=band_weights, k=1)[0]
        age_at_start = rng.randint(low, high)
        birth_year = OBSERVATION_START.year - age_at_start
        birth_date = date(birth_year, rng.randint(1, 12), rng.randint(1, 28))
        rows.append(
            {
                "patient_id": f"SYN-PAT-{index:06d}",
                "birth_date": birth_date,
                "sex_at_birth": rng.choices(("Female", "Male", "Unknown"), weights=(0.50, 0.48, 0.02), k=1)[0],
                "primary_payer_id": rng.choices(payer_ids, weights=payer_weights, k=1)[0],
                "is_synthetic": True,
            }
        )
    return rows


def _generate_date_dimension() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    current = OBSERVATION_START
    while current <= OBSERVATION_END:
        iso_weekday = current.isoweekday()
        rows.append(
            {
                "date_key": current.year * 10000 + current.month * 100 + current.day,
                "calendar_date": current,
                "year_number": current.year,
                "quarter_number": (current.month - 1) // 3 + 1,
                "month_number": current.month,
                "month_name": MONTH_NAMES[current.month - 1],
                "month_abbr": MONTH_ABBRS[current.month - 1],
                "day_of_week_number": iso_weekday,
                "day_name": DAY_NAMES[current.weekday()],
                "is_weekend": iso_weekday >= 6,
                "is_synthetic": True,
            }
        )
        current += timedelta(days=1)
    return rows


def _random_service_date(rng: random.Random) -> date:
    year = rng.choice((2024, 2025))
    month = rng.choices(range(1, 13), weights=MONTH_WEIGHTS, k=1)[0]
    day = rng.randint(1, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _overlaps(start: date, end: date, intervals: Sequence[tuple[date, date]]) -> bool:
    return any(start <= existing_end and end >= existing_start for existing_start, existing_end in intervals)


def _draw_length_of_stay(rng: random.Random, encounter_type: str) -> int:
    if encounter_type == "Inpatient":
        return rng.choices(INPATIENT_LOS_VALUES, weights=INPATIENT_LOS_WEIGHTS, k=1)[0]
    if encounter_type == "Observation":
        return rng.choices(OBSERVATION_LOS_VALUES, weights=OBSERVATION_LOS_WEIGHTS, k=1)[0]
    return 0


def _pick_provider(
    rng: random.Random,
    encounter_type: str,
    providers_by_specialty: dict[str, list[str]],
) -> str:
    if encounter_type == "Emergency":
        specialty = "Emergency Medicine"
    elif encounter_type == "Observation":
        specialty = "Hospital Medicine"
    elif encounter_type == "Inpatient":
        specialty = str(_weighted_choice(rng, INPATIENT_SPECIALTY_WEIGHTS))
    elif encounter_type == "Telehealth":
        specialty = str(_weighted_choice(rng, TELEHEALTH_SPECIALTY_WEIGHTS))
    else:
        specialty = str(_weighted_choice(rng, OUTPATIENT_SPECIALTY_WEIGHTS))
    candidates = providers_by_specialty.get(specialty, [])
    if not candidates:
        raise RuntimeError(f"no provider available for specialty {specialty}")
    return rng.choice(candidates)


def _make_encounter(
    rng: random.Random,
    patient_id: str,
    payer_id: str,
    encounter_type: str,
    start: date,
    providers_by_specialty: dict[str, list[str]],
) -> dict[str, object]:
    los = _draw_length_of_stay(rng, encounter_type)
    end = start + timedelta(days=los)
    provider_id = _pick_provider(rng, encounter_type, providers_by_specialty)

    admission_source = None
    discharge_disposition = None
    if encounter_type == "Inpatient":
        admission_source = rng.choices(ADMISSION_SOURCES, weights=ADMISSION_SOURCE_WEIGHTS, k=1)[0]
        discharge_disposition = rng.choices(INPATIENT_DISPOSITIONS, weights=INPATIENT_DISPOSITION_WEIGHTS, k=1)[0]
    elif encounter_type == "Observation":
        discharge_disposition = rng.choices(OBSERVATION_DISPOSITIONS, weights=OBSERVATION_DISPOSITION_WEIGHTS, k=1)[0]

    return {
        "patient_id": patient_id,
        "provider_id": provider_id,
        "payer_id": payer_id,
        "encounter_type": encounter_type,
        "encounter_start_date": start,
        "encounter_end_date": end,
        "length_of_stay_days": los,
        "admission_source": admission_source,
        "discharge_disposition": discharge_disposition,
        "is_synthetic": True,
    }


def _generate_baseline_encounters(
    rng: random.Random,
    config: GeneratorConfig,
    patients: Sequence[dict[str, object]],
    providers_by_specialty: dict[str, list[str]],
) -> list[dict[str, object]]:
    patient_ids = [str(patient["patient_id"]) for patient in patients]
    payer_by_patient = {str(patient["patient_id"]): str(patient["primary_payer_id"]) for patient in patients}
    # A gamma-distributed propensity creates a small high-utilization tail.
    propensities = [rng.gammavariate(1.25, 1.0) + 0.08 for _ in patients]
    counts = Counter(rng.choices(patient_ids, weights=propensities, k=config.encounter_count))

    raw: list[dict[str, object]] = []
    for patient_id in patient_ids:
        intervals: list[tuple[date, date]] = []
        for _ in range(counts.get(patient_id, 0)):
            for _attempt in range(1000):
                start = _random_service_date(rng)
                encounter_type = str(_weighted_choice(rng, ENCOUNTER_TYPE_WEIGHTS))
                record = _make_encounter(
                    rng,
                    patient_id,
                    payer_by_patient[patient_id],
                    encounter_type,
                    start,
                    providers_by_specialty,
                )
                end = record["encounter_end_date"]
                assert isinstance(end, date)
                if end <= OBSERVATION_END and not _overlaps(start, end, intervals):
                    raw.append(record)
                    intervals.append((start, end))
                    break
            else:
                raise RuntimeError(f"could not place an encounter for {patient_id}")
    return raw


def _inject_readmissions(
    rng: random.Random,
    raw: list[dict[str, object]],
    providers_by_specialty: dict[str, list[str]],
    max_injections: int,
) -> None:
    """Add a follow-up inpatient stay after some inpatient discharges.

    This creates genuine date-ordered readmission opportunities for the SQL.
    It is a synthetic pattern, not a calibrated clinical estimate.
    """
    by_patient: dict[str, list[dict[str, object]]] = defaultdict(list)
    for record in raw:
        by_patient[str(record["patient_id"])].append(record)

    original = list(raw)
    injections = 0
    for index_record in original:
        if injections >= max_injections:
            break
        if index_record["encounter_type"] != "Inpatient":
            continue
        discharge = index_record["encounter_end_date"]
        assert isinstance(discharge, date)
        if discharge >= OBSERVATION_END:
            continue
        if rng.random() >= 0.16:
            continue

        patient_id = str(index_record["patient_id"])
        patient_records = by_patient[patient_id]
        already_followed = False
        for other in patient_records:
            if other is index_record or other["encounter_type"] != "Inpatient":
                continue
            other_start = other["encounter_start_date"]
            assert isinstance(other_start, date)
            if 1 <= (other_start - discharge).days <= 30:
                already_followed = True
                break
        if already_followed:
            continue

        intervals = [
            (record["encounter_start_date"], record["encounter_end_date"])
            for record in patient_records
        ]
        offsets = list(range(1, 31))
        rng.shuffle(offsets)
        for offset in offsets:
            start = discharge + timedelta(days=offset)
            if start > OBSERVATION_END:
                continue
            candidate = _make_encounter(
                rng,
                patient_id,
                str(index_record["payer_id"]),
                "Inpatient",
                start,
                providers_by_specialty,
            )
            end = candidate["encounter_end_date"]
            assert isinstance(end, date)
            if end > OBSERVATION_END or _overlaps(start, end, intervals):
                continue
            candidate["_injected_readmission"] = True
            index_record["_protected_index"] = True
            raw.append(candidate)
            patient_records.append(candidate)
            injections += 1
            break


def _trim_to_target(rng: random.Random, raw: list[dict[str, object]], target: int) -> list[dict[str, object]]:
    removals = len(raw) - target
    if removals <= 0:
        return raw
    removable = [
        index
        for index, record in enumerate(raw)
        if not record.get("_injected_readmission") and not record.get("_protected_index")
    ]
    if removals > len(removable):
        raise RuntimeError("not enough baseline encounters to trim to target")
    remove_indices = set(rng.sample(removable, removals))
    return [record for index, record in enumerate(raw) if index not in remove_indices]


def _generate_encounters(
    rng: random.Random,
    config: GeneratorConfig,
    patients: Sequence[dict[str, object]],
    providers: Sequence[dict[str, object]],
) -> list[dict[str, object]]:
    providers_by_specialty: dict[str, list[str]] = defaultdict(list)
    for provider in providers:
        providers_by_specialty[str(provider["specialty"])].append(str(provider["provider_id"]))

    raw = _generate_baseline_encounters(rng, config, patients, providers_by_specialty)
    # Every injected stay protects both rows of its readmission pair from
    # trimming. Allow at most one injection per two target rows so enough
    # unprotected baseline rows always remain for an exact final count.
    _inject_readmissions(rng, raw, providers_by_specialty, config.encounter_count // 2)
    raw = _trim_to_target(rng, raw, config.encounter_count)
    raw.sort(
        key=lambda record: (
            record["encounter_start_date"],
            record["patient_id"],
            record["provider_id"],
            record["encounter_type"],
            record["encounter_end_date"],
        )
    )

    rows: list[dict[str, object]] = []
    for index, record in enumerate(raw, start=1):
        row = {"encounter_id": f"SYN-ENC-{index:08d}"}
        row.update({column: record[column] for column in TABLE_COLUMNS["fact_encounter"] if column != "encounter_id"})
        rows.append(row)
    return rows


def _open_probability(claim_age_days: int) -> float:
    if claim_age_days < 7:
        return 1.0
    if claim_age_days <= 30:
        return 0.65
    if claim_age_days <= 60:
        return 0.40
    if claim_age_days <= 90:
        return 0.22
    if claim_age_days <= 180:
        return 0.09
    return 0.015


def _generate_claims(
    rng: random.Random,
    encounters: Sequence[dict[str, object]],
) -> list[dict[str, object]]:
    payer_profiles = {str(profile["payer_id"]): profile for profile in PAYER_PROFILES}
    rows: list[dict[str, object]] = []
    sequence = 0

    for encounter in encounters:
        encounter_type = str(encounter["encounter_type"])
        count_values, count_weights = LINE_COUNTS[encounter_type]
        line_count = rng.choices(count_values, weights=count_weights, k=1)[0]
        pool = list(SERVICE_CATALOG[encounter_type])
        profile = payer_profiles[str(encounter["payer_id"])]

        for _ in range(line_count):
            selected_index = rng.choices(
                range(len(pool)),
                weights=[service.weight for service in pool],
                k=1,
            )[0]
            service = pool.pop(selected_index)
            sequence += 1

            service_date = encounter["encounter_end_date"]
            assert isinstance(service_date, date)
            submitted_date = service_date + timedelta(days=rng.randint(1, 14))
            billed = _draw_charge(rng, service, int(encounter["length_of_stay_days"]))
            denied = rng.random() < float(profile["denial_rate"])

            paid_date: date | None = None
            aging_days: int | None = None
            denial_reason: str | None = None

            if denied:
                status = "Denied"
                allowed = ZERO
                paid = ZERO
                patient_responsibility = ZERO
                outstanding = ZERO
                denial_reason = str(
                    rng.choices(
                        [reason for reason, _ in DENIAL_REASONS],
                        weights=[weight for _, weight in DENIAL_REASONS],
                        k=1,
                    )[0]
                )
            else:
                allowed = _apply_ratio(billed, rng.uniform(*profile["allowed_range"]))
                patient_responsibility = _apply_ratio(
                    allowed,
                    rng.uniform(*profile["patient_share_range"]),
                )
                claim_age_days = (AS_OF_DATE - submitted_date).days
                if rng.random() < _open_probability(claim_age_days):
                    status = "Open"
                    paid = ZERO
                    outstanding = allowed
                    aging_days = claim_age_days
                else:
                    status = "Paid"
                    paid = allowed
                    outstanding = ZERO
                    payment_lag = rng.randint(7, 60)
                    paid_date = min(submitted_date + timedelta(days=payment_lag), AS_OF_DATE)

            rows.append(
                {
                    "claim_line_id": f"SYN-CLM-{sequence:08d}",
                    "encounter_id": encounter["encounter_id"],
                    "patient_id": encounter["patient_id"],
                    "provider_id": encounter["provider_id"],
                    "payer_id": encounter["payer_id"],
                    "service_date": service_date,
                    "submitted_date": submitted_date,
                    "paid_date": paid_date,
                    "claim_status": status,
                    "service_category": service.category,
                    "procedure_code": service.code,
                    "billed_amount": billed,
                    "allowed_amount": allowed,
                    "paid_amount": paid,
                    "patient_responsibility": patient_responsibility,
                    "outstanding_amount": outstanding,
                    "denial_flag": denied,
                    "denial_reason": denial_reason,
                    "aging_days": aging_days,
                    "is_synthetic": True,
                }
            )
    return rows


def generate_dataset(config: GeneratorConfig | None = None) -> dict[str, list[dict[str, object]]]:
    """Generate all six tables in memory."""
    config = config or GeneratorConfig()
    rng = random.Random(config.seed)
    providers = _generate_providers(config.provider_count)
    patients = _generate_patients(rng, config.patient_count)
    encounters = _generate_encounters(rng, config, patients, providers)
    claims = _generate_claims(rng, encounters)
    return {
        "dim_date": _generate_date_dimension(),
        "dim_payer": _generate_payers(),
        "dim_provider": providers,
        "dim_patient": patients,
        "fact_encounter": encounters,
        "fact_claim": claims,
    }


def _format_csv_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    return str(value)


def _write_csv(path: Path, columns: Sequence[str], rows: Sequence[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            writer.writerow([_format_csv_value(row[column]) for column in columns])


def write_dataset(
    dataset: dict[str, list[dict[str, object]]],
    output_dir: str | Path,
    config: GeneratorConfig | None = None,
) -> dict[str, object]:
    """Write CSV files plus a deterministic manifest and return the manifest."""
    config = config or GeneratorConfig()
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    files: dict[str, dict[str, object]] = {}

    for table, columns in TABLE_COLUMNS.items():
        rows = dataset[table]
        path = destination / f"{table}.csv"
        _write_csv(path, columns, rows)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        files[table] = {"file": path.name, "rows": len(rows), "sha256": digest}

    manifest: dict[str, object] = {
        "generator_version": GENERATOR_VERSION,
        "schema_version": SCHEMA_VERSION,
        "synthetic_only": True,
        "observation_start": OBSERVATION_START.isoformat(),
        "observation_end": OBSERVATION_END.isoformat(),
        "as_of_date": AS_OF_DATE.isoformat(),
        "parameters": asdict(config),
        "tables": files,
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--patients", type=int, default=GeneratorConfig.patient_count)
    parser.add_argument("--providers", type=int, default=GeneratorConfig.provider_count)
    parser.add_argument("--encounters", type=int, default=GeneratorConfig.encounter_count)
    args = parser.parse_args(argv)

    config = GeneratorConfig(
        seed=args.seed,
        patient_count=args.patients,
        provider_count=args.providers,
        encounter_count=args.encounters,
    )
    dataset = generate_dataset(config)
    manifest = write_dataset(dataset, args.output_dir, config)
    for table, details in manifest["tables"].items():
        print(f"{table}.csv: {details['rows']:,} rows")
    print(f"Manifest: {args.output_dir / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
