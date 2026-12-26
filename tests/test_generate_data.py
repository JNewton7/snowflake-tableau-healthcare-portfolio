"""Tests for the deterministic synthetic-data generator."""

from __future__ import annotations

import csv
import hashlib
import json
import locale
import shutil
import unittest
from collections import defaultdict
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from generator.generate_data import (
    AS_OF_DATE,
    OBSERVATION_END,
    OBSERVATION_START,
    TABLE_COLUMNS,
    GeneratorConfig,
    generate_dataset,
    write_dataset,
)


class GeneratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = GeneratorConfig(
            seed=8675309,
            patient_count=300,
            provider_count=36,
            encounter_count=900,
        )
        cls.dataset = generate_dataset(cls.config)

    def test_table_shapes_and_requested_counts(self) -> None:
        self.assertEqual(set(self.dataset), set(TABLE_COLUMNS))
        self.assertEqual(len(self.dataset["dim_patient"]), self.config.patient_count)
        self.assertEqual(len(self.dataset["dim_provider"]), self.config.provider_count)
        self.assertEqual(len(self.dataset["dim_payer"]), 4)
        self.assertEqual(len(self.dataset["dim_date"]), 731)
        self.assertEqual(len(self.dataset["fact_encounter"]), self.config.encounter_count)
        self.assertGreater(len(self.dataset["fact_claim"]), self.config.encounter_count)
        for table, columns in TABLE_COLUMNS.items():
            for row in self.dataset[table]:
                self.assertEqual(tuple(row.keys()), columns, table)

    def test_same_seed_is_identical_and_different_seed_changes_data(self) -> None:
        self.assertEqual(self.dataset, generate_dataset(self.config))
        other = generate_dataset(replace(self.config, seed=self.config.seed + 1))
        self.assertNotEqual(self.dataset["dim_patient"], other["dim_patient"])
        self.assertNotEqual(self.dataset["fact_claim"], other["fact_claim"])

    def test_primary_keys_are_unique(self) -> None:
        keys = {
            "dim_date": "date_key",
            "dim_payer": "payer_id",
            "dim_provider": "provider_id",
            "dim_patient": "patient_id",
            "fact_encounter": "encounter_id",
            "fact_claim": "claim_line_id",
        }
        for table, key in keys.items():
            values = [row[key] for row in self.dataset[table]]
            self.assertEqual(len(values), len(set(values)), table)

    def test_date_dimension_is_complete_and_consistent(self) -> None:
        rows = self.dataset["dim_date"]
        self.assertEqual(rows[0]["calendar_date"], OBSERVATION_START)
        self.assertEqual(rows[-1]["calendar_date"], OBSERVATION_END)
        for index, row in enumerate(rows):
            current = OBSERVATION_START.fromordinal(OBSERVATION_START.toordinal() + index)
            self.assertEqual(row["calendar_date"], current)
            self.assertEqual(row["date_key"], int(current.strftime("%Y%m%d")))
            self.assertEqual(len(row["month_abbr"]), 3)
            self.assertEqual(row["day_of_week_number"], current.isoweekday())
            self.assertEqual(row["is_weekend"], current.isoweekday() >= 6)
            self.assertEqual(row["quarter_number"], (current.month - 1) // 3 + 1)
            self.assertTrue(row["is_synthetic"])

    @staticmethod
    def _locale_available(name: str) -> bool:
        previous = locale.setlocale(locale.LC_TIME)
        try:
            locale.setlocale(locale.LC_TIME, name)
            return True
        except locale.Error:
            return False
        finally:
            locale.setlocale(locale.LC_TIME, previous)

    def test_date_labels_are_fixed_english_under_non_english_locale(self) -> None:
        original_locale = locale.setlocale(locale.LC_TIME)
        selected_locale = next(
            (
                candidate
                for candidate in ("French_France.1252", "fr_FR.UTF-8", "fr_FR")
                if self._locale_available(candidate)
            ),
            None,
        )
        if selected_locale is None:
            self.skipTest("No French locale is installed on this machine")
        try:
            locale.setlocale(locale.LC_TIME, selected_locale)
            rows = generate_dataset(self.config)["dim_date"]
        finally:
            locale.setlocale(locale.LC_TIME, original_locale)
        self.assertEqual(rows[0]["month_name"], "January")
        self.assertEqual(rows[0]["month_abbr"], "Jan")
        self.assertEqual(rows[0]["day_name"], "Monday")
        new_year = next(row for row in rows if row["calendar_date"] == date(2025, 1, 1))
        self.assertEqual(new_year["month_name"], "January")
        self.assertEqual(rows[-1]["month_name"], "December")
        self.assertTrue(all(row["month_name"].isascii() and row["day_name"].isascii() for row in rows))

    def test_tiny_encounter_targets_do_not_crash_after_readmission_injection(self) -> None:
        for encounter_count in range(1, 9):
            config = GeneratorConfig(
                seed=3,
                patient_count=2,
                provider_count=12,
                encounter_count=encounter_count,
            )
            dataset = generate_dataset(config)
            self.assertEqual(len(dataset["fact_encounter"]), encounter_count)
            self.assertEqual(
                [row["encounter_id"] for row in dataset["fact_encounter"]],
                [f"SYN-ENC-{index:08d}" for index in range(1, encounter_count + 1)],
            )

    def test_dimension_values_are_clearly_synthetic(self) -> None:
        for row in self.dataset["dim_patient"]:
            self.assertTrue(row["patient_id"].startswith("SYN-PAT-"))
            self.assertTrue(row["is_synthetic"])
            self.assertIn(row["sex_at_birth"], {"Female", "Male", "Unknown"})
        for row in self.dataset["dim_provider"]:
            self.assertTrue(row["provider_id"].startswith("SYN-PRV-"))
            self.assertTrue(row["practice_name"].startswith("Synthetic Care Network"))
            self.assertTrue(row["is_synthetic"])
        for row in self.dataset["dim_payer"]:
            self.assertTrue(row["payer_id"].startswith("SYN-PAY-"))
            self.assertTrue(row["payer_name"].startswith("Synthetic "))
            self.assertTrue(row["is_synthetic"])
        forbidden = {"first_name", "last_name", "patient_name", "address", "phone", "email", "ssn", "mrn"}
        all_columns = {column for columns in TABLE_COLUMNS.values() for column in columns}
        self.assertFalse(forbidden & all_columns)

    def test_encounter_relationships_dates_and_type_rules(self) -> None:
        patients = {row["patient_id"] for row in self.dataset["dim_patient"]}
        providers = {row["provider_id"] for row in self.dataset["dim_provider"]}
        payers = {row["payer_id"] for row in self.dataset["dim_payer"]}
        for row in self.dataset["fact_encounter"]:
            self.assertIn(row["patient_id"], patients)
            self.assertIn(row["provider_id"], providers)
            self.assertIn(row["payer_id"], payers)
            self.assertIn(
                row["encounter_type"],
                {"Outpatient", "Telehealth", "Emergency", "Observation", "Inpatient"},
            )
            start = row["encounter_start_date"]
            end = row["encounter_end_date"]
            self.assertIsInstance(start, date)
            self.assertIsInstance(end, date)
            self.assertGreaterEqual(start, OBSERVATION_START)
            self.assertLessEqual(end, OBSERVATION_END)
            self.assertGreaterEqual(end, start)
            self.assertEqual(row["length_of_stay_days"], (end - start).days)
            self.assertTrue(row["is_synthetic"])

            if row["encounter_type"] == "Inpatient":
                self.assertGreaterEqual(row["length_of_stay_days"], 1)
                self.assertIsNotNone(row["admission_source"])
                self.assertIsNotNone(row["discharge_disposition"])
            elif row["encounter_type"] == "Observation":
                self.assertIsNotNone(row["discharge_disposition"])
                self.assertIsNone(row["admission_source"])
            else:
                self.assertEqual(row["length_of_stay_days"], 0)
                self.assertIsNone(row["admission_source"])
                self.assertIsNone(row["discharge_disposition"])

    def test_no_overlapping_encounters_for_the_same_patient(self) -> None:
        by_patient: dict[str, list[tuple[date, date]]] = defaultdict(list)
        for row in self.dataset["fact_encounter"]:
            by_patient[row["patient_id"]].append((row["encounter_start_date"], row["encounter_end_date"]))
        for patient_id, intervals in by_patient.items():
            intervals.sort()
            for previous, current in zip(intervals, intervals[1:]):
                self.assertLess(previous[1], current[0], patient_id)

    def test_claim_line_foreign_keys_and_inherited_fields_match_encounter(self) -> None:
        encounters = {row["encounter_id"]: row for row in self.dataset["fact_encounter"]}
        valid_categories = {
            row["service_category"]
            for row in self.dataset["fact_claim"]
        }
        self.assertGreater(len(valid_categories), 5)
        for row in self.dataset["fact_claim"]:
            encounter = encounters[row["encounter_id"]]
            self.assertEqual(row["patient_id"], encounter["patient_id"])
            self.assertEqual(row["provider_id"], encounter["provider_id"])
            self.assertEqual(row["payer_id"], encounter["payer_id"])
            self.assertEqual(row["service_date"], encounter["encounter_end_date"])
            self.assertGreater(row["submitted_date"], row["service_date"])
            self.assertLessEqual(row["submitted_date"], AS_OF_DATE)
            self.assertTrue(row["procedure_code"].startswith("SYN-"))
            self.assertTrue(row["is_synthetic"])

    def test_claim_financial_and_status_invariants(self) -> None:
        zero = Decimal("0.00")
        valid_reasons = {
            "Medical necessity",
            "Missing prior authorization",
            "Eligibility or coverage",
            "Coding error",
            "Duplicate claim",
            "Timely filing",
            "Coordination of benefits",
        }
        for row in self.dataset["fact_claim"]:
            billed = row["billed_amount"]
            allowed = row["allowed_amount"]
            paid = row["paid_amount"]
            patient_responsibility = row["patient_responsibility"]
            outstanding = row["outstanding_amount"]
            for amount in (billed, allowed, paid, patient_responsibility, outstanding):
                self.assertIsInstance(amount, Decimal)
                self.assertGreaterEqual(amount, zero)
                self.assertEqual(amount, amount.quantize(Decimal("0.01")))
            self.assertGreater(billed, zero)
            status = row["claim_status"]
            self.assertIn(status, {"Paid", "Open", "Denied"})

            if status == "Denied":
                self.assertTrue(row["denial_flag"])
                self.assertIn(row["denial_reason"], valid_reasons)
                self.assertEqual((allowed, paid, patient_responsibility, outstanding), (zero, zero, zero, zero))
                self.assertIsNone(row["paid_date"])
                self.assertIsNone(row["aging_days"])
            else:
                self.assertFalse(row["denial_flag"])
                self.assertIsNone(row["denial_reason"])
                self.assertGreater(allowed, zero)
                self.assertLessEqual(allowed, billed)
                self.assertLessEqual(patient_responsibility, allowed)
                if status == "Open":
                    self.assertEqual(paid, zero)
                    self.assertEqual(outstanding, allowed)
                    self.assertIsNone(row["paid_date"])
                    self.assertEqual(row["aging_days"], (AS_OF_DATE - row["submitted_date"]).days)
                    self.assertGreaterEqual(row["aging_days"], 0)
                else:
                    self.assertEqual(paid, allowed)
                    self.assertEqual(outstanding, zero)
                    self.assertIsNone(row["aging_days"])
                    self.assertIsInstance(row["paid_date"], date)
                    self.assertGreaterEqual(row["paid_date"], row["submitted_date"])
                    self.assertLessEqual(row["paid_date"], AS_OF_DATE)

    def test_csv_output_manifest_hashes_and_determinism(self) -> None:
        # Keep test output inside the project workspace so Windows sandboxes that
        # deny writes to the system temp directory can still run the suite.
        output_root = Path(__file__).resolve().parent / "_test_output"
        first_dir = output_root / "first"
        second_dir = output_root / "second"
        if output_root.exists():
            shutil.rmtree(output_root)
        first_dir.mkdir(parents=True)
        second_dir.mkdir(parents=True)
        try:
            first_manifest = write_dataset(self.dataset, first_dir, self.config)
            second_manifest = write_dataset(self.dataset, second_dir, self.config)
            self.assertEqual(first_manifest, second_manifest)
            self.assertEqual(first_manifest, json.loads((Path(first_dir) / "manifest.json").read_text(encoding="utf-8")))
            self.assertTrue(first_manifest["synthetic_only"])
            self.assertEqual(first_manifest["parameters"], self.config.__dict__)

            for table, columns in TABLE_COLUMNS.items():
                path = Path(first_dir) / f"{table}.csv"
                details = first_manifest["tables"][table]
                raw = path.read_bytes()
                self.assertEqual(details["file"], f"{table}.csv")
                self.assertEqual(details["rows"], len(self.dataset[table]))
                self.assertEqual(details["sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(raw, (Path(second_dir) / f"{table}.csv").read_bytes())
                with path.open("r", encoding="utf-8", newline="") as handle:
                    reader = csv.DictReader(handle)
                    self.assertEqual(reader.fieldnames, list(columns))
                    csv_rows = list(reader)
                self.assertEqual(len(csv_rows), len(self.dataset[table]))
                self.assertTrue(all(row["is_synthetic"] == "TRUE" for row in csv_rows))
        finally:
            shutil.rmtree(output_root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
