"""Phase 1 offline tests.

No Gemini API call, no generator.py execution, no .env access and no write to
either real question bank. All write-related tests use temporary directories
and synthetic fixtures; a fake client replaces the Gemini client.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from datetime import datetime as real_datetime
from pathlib import Path
from unittest import mock

GENERATOR_DIR = Path(__file__).resolve().parents[1]
if str(GENERATOR_DIR) not in sys.path:
    sys.path.insert(0, str(GENERATOR_DIR))

import generator as generator_module
import migrate_numerical as migration_module
import safe_write as safe_write_module
from safe_write import BackupError, backup_file, write_json_atomic
from website_contract import (
    ContractError,
    NUMERICAL_TOPICS,
    needs_numerical_migration,
    normalize_numerical_question,
    validate_website_question,
)

PROJECT_DIR = GENERATOR_DIR.parent
REAL_QUESTIONS = PROJECT_DIR / "src" / "data" / "questions.json"
REAL_ABSTRACT = PROJECT_DIR / "src" / "data" / "abstract-questions.json"
REAL_PROGRESS = GENERATOR_DIR / "progress.json"

BASELINE_HASHES = {
    REAL_QUESTIONS: "21223148cfa058d111e0019aa4f1a7825d33f4791fa98471056c15637916146e",
    REAL_ABSTRACT: "a5338d955b09046ec0b16f3a9625b7955c763aae07dc722e474e6078745f932f",
    REAL_PROGRESS: "fb34c417fa6e5fcb675ddc55488713dc707cc671283df32d1ff166ad832f8778",
}

KNOWN_TOPICS = (
    "percentages",
    "ratios_and_proportions",
    "number_sequences",
    "averages",
    "weighted_averages",
    "profit_loss_discounts",
    "speed_time_work",
    "speed_time_and_work",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_question(index, *, category="numerical", difficulty="medium", topic=None) -> dict:
    """A structurally valid numerical question using generator-style casing."""
    return {
        "id": f"TST-{index:03d}",
        "category": category,
        "topic": topic or KNOWN_TOPICS[index % len(KNOWN_TOPICS)],
        "difficulty": difficulty,
        "question": f"Question {index}: what is {index} plus {index}?",
        "options": [str(index), str(index + 1), str(index + 2), str(index + 3)],
        "correctIndex": 0,
        "explanation": f"Because {index} + {index} = {2 * index}.",
        "hint": "Add the two numbers.",
        "tags": ["offline-test"],
        "estimatedTimeSeconds": 30,
        "paperAllowed": True,
        "calculatorAllowed": False,
    }


def make_batch() -> list[dict]:
    """15 questions with the exact difficulty distribution the validator requires."""
    difficulties = ["easy"] * 3 + ["medium"] * 8 + ["hard"] * 4
    return [make_question(i + 1, difficulty=d) for i, d in enumerate(difficulties)]


class TempDirCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="aptitude-phase1-")
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)


class NormalisationTests(unittest.TestCase):
    def test_01_lowercase_category_normalises(self):
        result = normalize_numerical_question(make_question(1))
        self.assertEqual(result["category"], "Numerical")

    def test_02_lowercase_difficulties_normalise(self):
        mapping = {"easy": "Easy", "medium": "Medium", "hard": "Hard"}
        for source, expected in mapping.items():
            with self.subTest(difficulty=source):
                result = normalize_numerical_question(make_question(1, difficulty=source))
                self.assertEqual(result["difficulty"], expected)

    def test_03_known_topic_mappings(self):
        expected = {
            "percentages": "Percentages",
            "ratios_and_proportions": "Ratios",
            "averages": "Averages",
            "weighted_averages": "Averages",
            "number_sequences": "Number Series",
            "speed_time_work": "Speed & Distance",
            "profit_loss_discounts": "Profit & Loss",
        }
        for source, target in expected.items():
            with self.subTest(topic=source):
                result = normalize_numerical_question(make_question(1, topic=source))
                self.assertEqual(result["topic"], target)

    def test_03b_interest_slug_maps_to_new_topic(self):
        normalised = normalize_numerical_question(
            make_question(1, topic="simple_and_compound_interest")
        )
        self.assertEqual(normalised["topic"], "Interest & Investments")
        self.assertEqual(validate_website_question(normalised), [])

    def test_03c_all_exact_topics_validate(self):
        self.assertIn("Interest & Investments", NUMERICAL_TOPICS)
        for topic in NUMERICAL_TOPICS:
            with self.subTest(topic=topic):
                good = normalize_numerical_question(make_question(1))
                good["topic"] = topic
                self.assertEqual(validate_website_question(good), [])

    def test_04_unknown_topics_rejected(self):
        for topic in ("interest", "compound_interest", "business_calculations", "brand_new_topic"):
            with self.subTest(topic=topic):
                with self.assertRaises(ContractError):
                    normalize_numerical_question(make_question(1, topic=topic))

    def test_05_valid_normalised_question_passes_contract(self):
        normalised = normalize_numerical_question(make_question(1))
        self.assertEqual(validate_website_question(normalised), [])

    def test_06_invalid_question_rejected(self):
        good = normalize_numerical_question(make_question(1))
        bad_difficulty = dict(good, difficulty="Easyish")
        self.assertTrue(validate_website_question(bad_difficulty))
        bad_options = dict(good, options=["one", "two", "three"])
        self.assertTrue(validate_website_question(bad_options))
        self.assertTrue(validate_website_question({"id": "broken"}))

    def test_06b_normalisation_preserves_content(self):
        original = make_question(1)
        normalised = normalize_numerical_question(original)
        for field in original:
            if field not in ("category", "difficulty", "topic"):
                self.assertEqual(normalised[field], original[field])


class AbstractGuardTests(unittest.TestCase):
    def test_07_abstract_generation_blocked_before_client(self):
        with self.assertRaises(RuntimeError) as caught:
            generator_module.generate_batches("abstract_reasoning", 1, client=object())
        message = str(caught.exception)
        self.assertIn("disabled", message)
        self.assertIn("no abstract-questions importer", message)
        self.assertIn("no visualData renderer", message)


class SafeWriteTests(TempDirCase):
    def test_08_dry_run_leaves_bank_and_progress_unchanged(self):
        bank = self.tmp / "questions.json"
        progress = self.tmp / "progress.json"
        write_json_atomic(bank, [])
        write_json_atomic(progress, {"numerical": {"total_saved": 0}})
        bank_before, progress_before = bank.read_bytes(), progress.read_bytes()
        real_before = {path: sha256(path) for path in BASELINE_HASHES}
        batch = make_batch()

        with mock.patch.object(generator_module, "OUTPUT_FILES", {"numerical": bank}), \
             mock.patch.object(generator_module, "PROGRESS_FILE", progress), \
             mock.patch.object(generator_module, "DRY_RUN_DIR", self.tmp / "dry_run"), \
             mock.patch.object(generator_module, "REJECTED_DIR", self.tmp / "rejected"), \
             mock.patch.object(generator_module, "BACKUP_DIR", self.tmp / "backups"), \
             mock.patch.object(generator_module, "generate_batch",
                               side_effect=lambda *a, **k: copy.deepcopy(batch)):
            accepted = generator_module.generate_batches(
                "numerical", 1, client=object(), dry_run=True
            )

        self.assertEqual(accepted, 1)
        self.assertEqual(bank.read_bytes(), bank_before)
        self.assertEqual(progress.read_bytes(), progress_before)
        outputs = list((self.tmp / "dry_run").glob("numerical-*.json"))
        self.assertEqual(len(outputs), 1)
        payload = json.loads(outputs[0].read_text(encoding="utf-8"))
        self.assertEqual(payload["mode"], "DRY_RUN")
        self.assertEqual(len(payload["questions"]), 15)
        self.assertEqual(payload["questions"][0]["category"], "Numerical")
        self.assertEqual(payload["questions"][0]["difficulty"], "Easy")
        for path, digest in real_before.items():
            self.assertEqual(sha256(path), digest, f"real file changed: {path}")

    def test_09_backup_works_and_never_overwrites(self):
        source = self.tmp / "questions.json"
        original = b'[\n  {"id": "keep-me"}\n]\n'
        source.write_bytes(original)
        backup_dir = self.tmp / "backups"

        class FixedDateTime:
            @staticmethod
            def now():
                return real_datetime(2026, 11, 29, 12, 0, 0, 123456)

        with mock.patch.object(safe_write_module, "datetime", FixedDateTime):
            first = backup_file(source, backup_dir)
            second = backup_file(source, backup_dir)

        self.assertNotEqual(first, second)
        self.assertTrue(first.is_file())
        self.assertTrue(second.is_file())
        self.assertEqual(first.read_bytes(), original)
        self.assertEqual(second.read_bytes(), original)
        self.assertEqual(source.read_bytes(), original)
        self.assertIn(".bak", first.name)

    def test_10_failed_backup_prevents_production_write(self):
        bank = self.tmp / "questions.json"
        progress = self.tmp / "progress.json"
        write_json_atomic(bank, [])
        write_json_atomic(progress, {"numerical": {"total_saved": 0}})
        bank_before, progress_before = bank.read_bytes(), progress.read_bytes()
        batch = make_batch()

        with mock.patch.object(generator_module, "OUTPUT_FILES", {"numerical": bank}), \
             mock.patch.object(generator_module, "PROGRESS_FILE", progress), \
             mock.patch.object(generator_module, "DRY_RUN_DIR", self.tmp / "dry_run"), \
             mock.patch.object(generator_module, "REJECTED_DIR", self.tmp / "rejected"), \
             mock.patch.object(generator_module, "backup_file",
                               side_effect=BackupError("simulated backup failure")), \
             mock.patch.object(generator_module, "generate_batch",
                               side_effect=lambda *a, **k: copy.deepcopy(batch)):
            with self.assertRaises(RuntimeError) as caught:
                generator_module.generate_batches(
                    "numerical", 1, client=object(), dry_run=False
                )

        self.assertIn("Backup failed", str(caught.exception))
        self.assertIn("NOT written", str(caught.exception))
        self.assertEqual(bank.read_bytes(), bank_before)
        self.assertEqual(progress.read_bytes(), progress_before)
        self.assertFalse((self.tmp / "dry_run").exists())


class MigrationTests(TempDirCase):
    def setUp(self):
        super().setUp()
        self.bank = self.tmp / "questions.json"
        self.backup_dir = self.tmp / "backups"
        self.report = self.tmp / "report.json"
        self.originals = [
            make_question(1, category="Numerical", difficulty="Easy", topic="Percentages"),
            make_question(2, category="Logical", difficulty="Hard", topic="Classification"),
        ]
        self.generated = [
            make_question(3, category="numerical", difficulty="medium", topic="percentages"),
            make_question(4, category="numerical", difficulty="hard", topic="number_sequences"),
        ]
        self.input_bank = self.originals + self.generated
        write_json_atomic(self.bank, self.input_bank)

    def test_11_migration_preserves_every_other_field(self):
        before_bytes = self.bank.read_bytes()
        result = migration_module.migrate(
            self.bank, backup_dir=self.backup_dir, report_path=self.report, apply=True
        )
        self.assertTrue(result.ok)
        self.assertEqual(len(result.changed), 2)

        written = json.loads(self.bank.read_text(encoding="utf-8"))
        self.assertEqual(len(written), len(self.input_bank))
        self.assertEqual([q["id"] for q in written], [q["id"] for q in self.input_bank])

        for index, (old, new) in enumerate(zip(self.input_bank, written)):
            for field in old:
                if field not in ("category", "difficulty", "topic"):
                    self.assertEqual(new[field], old[field], f"record {index} field {field}")
        for old, new in zip(self.originals, written[:2]):
            self.assertEqual(new, old, "already-compliant records must not change")
        self.assertEqual(written[2]["category"], "Numerical")
        self.assertEqual(written[2]["difficulty"], "Medium")
        self.assertEqual(written[2]["topic"], "Percentages")
        self.assertEqual(written[3]["difficulty"], "Hard")
        self.assertEqual(written[3]["topic"], "Number Series")

        report = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertEqual(len(report["changed"]), 2)
        fields = {change["field"] for entry in report["changed"] for change in entry["changes"]}
        self.assertEqual(fields, {"category", "difficulty", "topic"})
        self.assertTrue(report["changed"][0]["changes"][0]["before"])

        backups = list(self.backup_dir.glob("*.bak"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), before_bytes)

    def test_12_second_migration_is_a_no_op(self):
        first = migration_module.migrate(
            self.bank, backup_dir=self.backup_dir, apply=True
        )
        self.assertEqual(len(first.changed), 2)
        after_first = self.bank.read_bytes()
        backups_after_first = list(self.backup_dir.glob("*.bak"))

        second = migration_module.migrate(
            self.bank, backup_dir=self.backup_dir, report_path=self.tmp / "report2.json", apply=True
        )
        self.assertTrue(second.already_complete)
        self.assertEqual(len(second.changed), 0)
        self.assertEqual(self.bank.read_bytes(), after_first)
        self.assertEqual(list(self.backup_dir.glob("*.bak")), backups_after_first)

    def test_12b_unknown_mapping_stops_migration_without_writes(self):
        unmapped = make_question(5, topic="business_calculations")
        write_json_atomic(self.bank, self.input_bank + [unmapped])
        before = self.bank.read_bytes()
        with self.assertRaises(migration_module.MigrationError) as caught:
            migration_module.migrate(self.bank, backup_dir=self.backup_dir, apply=True)
        self.assertIn("no verified mapping", str(caught.exception))
        self.assertEqual(self.bank.read_bytes(), before)
        self.assertFalse(self.backup_dir.exists())

    def test_12c_real_bank_copy_is_already_migrated(self):
        """Rehearse on a temp copy; the real bank is only ever read here."""
        real_bytes = REAL_QUESTIONS.read_bytes()
        rehearsal = self.tmp / "rehearsal.json"
        rehearsal.write_bytes(real_bytes)
        result = migration_module.migrate(
            rehearsal, backup_dir=self.backup_dir, apply=True
        )
        self.assertTrue(result.ok)
        self.assertTrue(result.already_complete)
        self.assertEqual(result.changed, [])
        self.assertEqual(result.unresolved, [])
        self.assertEqual(rehearsal.read_bytes(), real_bytes)
        self.assertFalse(self.backup_dir.exists())


class PerQuestionOverrideTests(TempDirCase):
    def setUp(self):
        super().setUp()
        self.bank = self.tmp / "questions.json"
        self.backup_dir = self.tmp / "backups"
        self.report = self.tmp / "report.json"
        self.original = make_question(
            1, category="Numerical", difficulty="Easy", topic="Percentages"
        )
        self.bdc = [
            make_question(3, difficulty="medium", topic="business_data_calculations"),
            make_question(4, difficulty="hard", topic="business_data_calculations"),
        ]
        self.bus = [
            make_question(5, difficulty="medium", topic="business_calculations"),
            make_question(6, difficulty="hard", topic="business_calculations"),
        ]

    def _write_bank(self, records):
        write_json_atomic(self.bank, records)
        return self.bank.read_bytes()

    def _written(self):
        return json.loads(self.bank.read_text(encoding="utf-8"))

    def test_14_divergent_business_data_calculations_overrides(self):
        before = self._write_bank([self.original] + self.bdc)
        result = migration_module.migrate(
            self.bank,
            backup_dir=self.backup_dir,
            report_path=self.report,
            question_overrides={"TST-003": "Profit & Loss", "TST-004": "Percentages"},
            apply=True,
        )
        self.assertTrue(result.ok)
        self.assertEqual(len(result.changed), 2)
        written = self._written()
        self.assertEqual(written[0], self.original)
        self.assertEqual(written[1]["topic"], "Profit & Loss")
        self.assertEqual(written[2]["topic"], "Percentages")
        for old, new in zip(self.bdc, written[1:]):
            for field in old:
                if field not in ("category", "difficulty", "topic"):
                    self.assertEqual(new[field], old[field], f"field {field}")
            self.assertEqual(new["tags"], old["tags"])
        self.assertNotEqual(self.bank.read_bytes(), before)

    def test_14b_divergent_business_calculations_overrides(self):
        self._write_bank(self.bus)
        result = migration_module.migrate(
            self.bank,
            backup_dir=self.backup_dir,
            question_overrides={"TST-005": "Profit & Loss", "TST-006": "Percentages"},
            apply=True,
        )
        self.assertTrue(result.ok)
        written = self._written()
        self.assertEqual([q["topic"] for q in written], ["Profit & Loss", "Percentages"])
        self.assertEqual([q["id"] for q in written], ["TST-005", "TST-006"])

    def test_14c_question_override_beats_slug_override(self):
        self._write_bank(self.bdc)
        result = migration_module.migrate(
            self.bank,
            backup_dir=self.backup_dir,
            topic_overrides={"business_data_calculations": "Averages"},
            question_overrides={"TST-003": "Profit & Loss"},
            apply=True,
        )
        self.assertTrue(result.ok)
        written = self._written()
        self.assertEqual(written[0]["topic"], "Profit & Loss")
        self.assertEqual(written[1]["topic"], "Averages")

    def test_14d_unknown_question_id_rejected(self):
        before = self._write_bank(self.bdc)
        with self.assertRaises(migration_module.MigrationError) as caught:
            migration_module.migrate(
                self.bank,
                backup_dir=self.backup_dir,
                question_overrides={"TST-999": "Percentages"},
                apply=True,
            )
        self.assertIn("not present in the bank", str(caught.exception))
        self.assertEqual(self.bank.read_bytes(), before)
        self.assertFalse(self.backup_dir.exists())

    def test_14e_invalid_topic_rejected(self):
        with self.assertRaises(migration_module.MigrationError):
            migration_module._parse_question_overrides(["TST-003=Interest"])
        with self.assertRaises(migration_module.MigrationError):
            migration_module._parse_overrides(["business_calculations=Not A Topic"])
        before = self._write_bank(self.bdc)
        with self.assertRaises(migration_module.MigrationError):
            migration_module.migrate(
                self.bank,
                backup_dir=self.backup_dir,
                question_overrides={"TST-003": "Interest"},
                apply=True,
            )
        self.assertEqual(self.bank.read_bytes(), before)
        self.assertFalse(self.backup_dir.exists())

    def test_14f_malformed_and_conflicting_overrides_rejected(self):
        for raw in ("TST-003", "=Percentages", "TST-003="):
            with self.subTest(raw=raw):
                with self.assertRaises(migration_module.MigrationError):
                    migration_module._parse_question_overrides([raw])
        with self.assertRaises(migration_module.MigrationError) as caught:
            migration_module._parse_question_overrides(
                ["TST-003=Percentages", "TST-003=Profit & Loss"]
            )
        self.assertIn("Conflicting", str(caught.exception))
        self.assertEqual(
            migration_module._parse_question_overrides(
                ["TST-003=Percentages", "TST-003=Percentages"]
            ),
            {"TST-003": "Percentages"},
        )

    def test_14g_idempotence_with_question_overrides(self):
        overrides = {"TST-003": "Profit & Loss", "TST-004": "Percentages"}
        self._write_bank(self.bdc)
        first = migration_module.migrate(
            self.bank, backup_dir=self.backup_dir, question_overrides=overrides, apply=True
        )
        self.assertEqual(len(first.changed), 2)
        after_first = self.bank.read_bytes()
        backups_after_first = list(self.backup_dir.glob("*.bak"))

        second = migration_module.migrate(
            self.bank,
            backup_dir=self.backup_dir,
            question_overrides=overrides,
            apply=True,
        )
        self.assertTrue(second.already_complete)
        self.assertEqual(len(second.changed), 0)
        self.assertEqual(self.bank.read_bytes(), after_first)
        self.assertEqual(list(self.backup_dir.glob("*.bak")), backups_after_first)

    def test_14h_unresolved_business_calc_blocks_and_writes_report(self):
        unmapped = make_question(7, topic="business_calculations")
        before = self._write_bank(self.bdc[:1] + self.bus[:1] + [unmapped])
        with self.assertRaises(migration_module.MigrationError) as caught:
            migration_module.migrate(
                self.bank,
                backup_dir=self.backup_dir,
                report_path=self.report,
                question_overrides={
                    "TST-003": "Profit & Loss",
                    "TST-005": "Percentages",
                },
                apply=True,
            )
        self.assertIn("no verified mapping", str(caught.exception))
        self.assertEqual(self.bank.read_bytes(), before)
        self.assertFalse(self.backup_dir.exists())
        report = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertTrue(report["blocked"])
        self.assertFalse(report["applied"])
        self.assertEqual(len(report["changed"]), 2)
        self.assertEqual([entry["id"] for entry in report["unresolved"]], ["TST-007"])

    def test_14i_report_only_cli_never_modifies_bank(self):
        before = self._write_bank(self.bdc)
        real_before = {path: sha256(path) for path in BASELINE_HASHES}
        code = migration_module.main([
            "--bank", str(self.bank),
            "--backup-dir", str(self.backup_dir),
            "--report", str(self.report),
            "--report-only",
            "--question-override", "TST-003=Profit & Loss",
            "--question-override", "TST-004=Percentages",
        ])
        self.assertEqual(code, 0)
        self.assertEqual(self.bank.read_bytes(), before)
        self.assertFalse(self.backup_dir.exists())
        report = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertFalse(report["blocked"])
        self.assertFalse(report["applied"])
        self.assertEqual(len(report["changed"]), 2)
        for path, digest in real_before.items():
            self.assertEqual(sha256(path), digest, f"real file changed: {path}")

    def test_14j_cli_blocked_returns_error_and_writes_report(self):
        unmapped = make_question(7, topic="business_calculations")
        before = self._write_bank(self.bdc[:1] + [unmapped])
        code = migration_module.main([
            "--bank", str(self.bank),
            "--backup-dir", str(self.backup_dir),
            "--report", str(self.report),
            "--report-only",
            "--question-override", "TST-003=Profit & Loss",
        ])
        self.assertEqual(code, 1)
        self.assertEqual(self.bank.read_bytes(), before)
        self.assertFalse(self.backup_dir.exists())
        report = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertTrue(report["blocked"])
        self.assertEqual([entry["id"] for entry in report["unresolved"]], ["TST-007"])

    def test_14k_real_bank_copy_is_idempotent_with_approved_overrides(self):
        """Temp copy only: the real bank is read, never written."""
        real_bytes = REAL_QUESTIONS.read_bytes()
        rehearsal = self.tmp / "rehearsal.json"
        rehearsal.write_bytes(real_bytes)
        approved = {
            "NUM-BDC-008": "Profit & Loss",
            "NUM-BDC-015": "Percentages",
            "NUM-BUS-101": "Profit & Loss",
            "NUM-BUS-102": "Percentages",
        }
        result = migration_module.migrate(
            rehearsal,
            backup_dir=self.backup_dir,
            report_path=self.report,
            question_overrides=approved,
            apply=False,
        )
        self.assertTrue(result.ok)
        self.assertTrue(result.already_complete)
        self.assertEqual(result.changed, [])
        self.assertEqual(result.unresolved, [])

        report = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertEqual(report["changed"], [])
        self.assertEqual(report["unresolved"], [])
        self.assertFalse(report["blocked"])
        self.assertFalse(report["applied"])
        self.assertEqual(rehearsal.read_bytes(), real_bytes)
        self.assertFalse(self.backup_dir.exists())

        bank = json.loads(real_bytes)
        self.assertEqual(len(bank), 60)
        duplicate_ids, duplicate_texts, malformed = migration_module.collect_bank_issues(bank)
        self.assertEqual(duplicate_ids, [])
        self.assertEqual(duplicate_texts, [])
        self.assertEqual(malformed, [])

        by_id = {q["id"]: q for q in bank}
        numerical = [q for q in bank if q["category"] == "Numerical"]
        self.assertEqual(len(numerical), 35)
        for question in numerical:
            self.assertEqual(validate_website_question(question), [])
            self.assertIn(question["topic"], NUMERICAL_TOPICS)

        for qid, topic in approved.items():
            self.assertEqual(by_id[qid]["topic"], topic)
        interest_ids = {"NUM-SCI-006", "NUM-SCI-012", "NUM-INT-101", "NUM-INT-102"}
        for qid in interest_ids:
            self.assertEqual(by_id[qid]["topic"], "Interest & Investments")

    def test_14l_question_override_accepts_new_topic(self):
        self.assertEqual(
            migration_module._parse_question_overrides(
                ["TST-007=Interest & Investments"]
            ),
            {"TST-007": "Interest & Investments"},
        )
        self.assertEqual(
            migration_module._parse_overrides(
                ["business_calculations=Interest & Investments"]
            ),
            {"business_calculations": "Interest & Investments"},
        )
        unmapped = make_question(7, topic="business_calculations")
        self._write_bank([unmapped])
        result = migration_module.migrate(
            self.bank,
            backup_dir=self.backup_dir,
            question_overrides={"TST-007": "Interest & Investments"},
            apply=True,
        )
        self.assertTrue(result.ok)
        self.assertEqual(self._written()[0]["topic"], "Interest & Investments")


class PromptAndSchemaTests(unittest.TestCase):
    def test_15_prompt_and_schema_name_new_topic(self):
        prompt = (GENERATOR_DIR / "prompts" / "numerical.txt").read_text(encoding="utf-8")
        schema = (GENERATOR_DIR / "schemas" / "numerical.json").read_text(encoding="utf-8")
        for label in ("simple_and_compound_interest", "Interest & Investments"):
            self.assertIn(label, prompt)
            self.assertIn(label, schema)


class RealBankUntouchedTests(unittest.TestCase):
    def test_13_post_migration_bank_state_unchanged(self):
        for path, expected in BASELINE_HASHES.items():
            with self.subTest(path=path.name):
                self.assertEqual(sha256(path), expected)
        bank = json.loads(REAL_QUESTIONS.read_text(encoding="utf-8"))
        self.assertEqual(len(bank), 60)
        self.assertEqual(json.loads(REAL_ABSTRACT.read_text(encoding="utf-8")), [])
        numerical = [q for q in bank if q["category"] == "Numerical"]
        self.assertEqual(len(numerical), 35)
        self.assertTrue(all(validate_website_question(q) == [] for q in numerical))
        self.assertTrue(all(q["topic"] in NUMERICAL_TOPICS for q in numerical))
        by_id = {q["id"]: q for q in bank}
        for qid in ("NUM-SCI-006", "NUM-SCI-012", "NUM-INT-101", "NUM-INT-102"):
            self.assertEqual(by_id[qid]["topic"], "Interest & Investments")


if __name__ == "__main__":
    unittest.main()
