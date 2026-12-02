"""Explicit, one-off migration of legacy numerical metadata.

This script is NEVER run by generator.py, check_setup.py or application startup.
Invoke it deliberately only after reviewing its report.  It changes only
``category``, ``difficulty`` and ``topic`` on records that do not already match
the website contract, keeps a byte-for-byte backup, writes atomically, and is
safe to rerun (a second run makes no changes).

Two override forms are supported, both requiring an owner decision:
  --topic-override SLUG=TOPIC          applies to every record with that slug
  --question-override ID=TOPIC         applies to one record only, and wins
                                       over a slug override for that record

Examples (no files changed without the explicit command)::

    python migrate_numerical.py --report-only
    python migrate_numerical.py --report backups/migration-report.json
    python migrate_numerical.py --topic-override "percentages=Percentages"
    python migrate_numerical.py --question-override "NUM-BDC-008=Profit & Loss"
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path

from config import BACKUP_DIR, OUTPUT_FILES
from safe_write import BackupError, backup_file, write_json_atomic
from website_contract import (
    ContractError,
    NUMERICAL_TOPICS,
    needs_numerical_migration,
    normalize_numerical_question,
    structural_errors,
    topic_key,
    validate_website_question,
)

CHANGED_FIELDS = ("category", "difficulty", "topic")


class MigrationError(RuntimeError):
    """Raised when migration cannot safely proceed; no writes have been made."""


@dataclass
class MigrationResult:
    bank_path: Path
    changed: list[dict]
    new_bank: list[dict] | None
    unresolved: list[dict]
    backup: Path | None = None
    applied: bool = False
    already_complete: bool = False

    @property
    def ok(self) -> bool:
        return not self.unresolved and self.new_bank is not None


def _normalised_text(value) -> str:
    return re.sub(r"\s+", " ", str(value).casefold()).strip()


def collect_bank_issues(questions) -> tuple[list[str], list[str], list[str]]:
    """Return (duplicate IDs, duplicate texts, malformed record IDs)."""
    seen_ids: dict[str, int] = {}
    seen_texts: dict[str, int] = {}
    duplicate_ids: list[str] = []
    duplicate_texts: list[str] = []
    malformed: list[str] = []

    for index, question in enumerate(questions, start=1):
        label = question.get("id", f"record-{index}") if isinstance(question, dict) else f"record-{index}"
        if structural_errors(question):
            malformed.append(str(label))
            continue
        qid = question["id"]
        if qid in seen_ids:
            duplicate_ids.append(str(qid))
        seen_ids[qid] = index
        text = _normalised_text(question["question"])
        if text in seen_texts:
            duplicate_texts.append(str(qid))
        seen_texts[text] = index
    return duplicate_ids, duplicate_texts, malformed


def validate_question_overrides(question_overrides, questions):
    """Fail closed on bad IDs/topics before any planning or writing."""
    if not question_overrides:
        return
    bank_ids = {q.get("id") for q in questions if isinstance(q, dict)}
    for qid, topic in question_overrides.items():
        if not isinstance(qid, str) or not qid.strip():
            raise MigrationError("Question override ID must be a non-empty string")
        if topic not in NUMERICAL_TOPICS:
            raise MigrationError(
                f"Invalid question override topic {topic!r} for {qid!r}; expected one of: "
                f"{', '.join(NUMERICAL_TOPICS)}"
            )
        if qid not in bank_ids:
            raise MigrationError(
                f"Question override ID {qid!r} is not present in the bank; no files were changed"
            )


def normalize_for_migration(question, topic_overrides=None, question_overrides=None):
    """Normalise one record, applying any ID-specific topic decision first.

    The per-question topic is validated by the caller and is an existing Title
    Case website topic, so the shared normaliser returns it unchanged. This is
    deliberately migration-local: no generator or website_contract behaviour
    is altered, and only this record receives the per-question decision.
    """
    working = dict(question)
    if question_overrides:
        qid = question.get("id") if isinstance(question, dict) else None
        topic = question_overrides.get(qid)
        if topic is not None:
            working["topic"] = topic

    overrides = {topic_key(key): value for key, value in (topic_overrides or {}).items()}
    return normalize_numerical_question(working, topic_overrides=overrides or None)


def build_migration_plan(questions, topic_overrides=None, question_overrides=None):
    """Return (new_bank, changed_records, unresolved) without writing anything."""
    new_bank = []
    changed_records = []
    unresolved = []

    for question in questions:
        label = question.get("id", "unknown") if isinstance(question, dict) else "unknown"
        if not needs_numerical_migration(question):
            new_bank.append(question)
            continue
        try:
            converted = normalize_for_migration(question, topic_overrides, question_overrides)
        except ContractError as exc:
            unresolved.append({"id": label, "reason": str(exc)})
            continue
        errors = validate_website_question(converted)
        if errors:
            unresolved.append({"id": label, "reason": "; ".join(errors)})
            continue

        changes = [
            {"field": field, "before": question[field], "after": converted[field]}
            for field in CHANGED_FIELDS
            if question[field] != converted[field]
        ]
        if changes:
            changed_records.append({"id": converted["id"], "changes": changes})
        new_bank.append(converted)
    return new_bank, changed_records, unresolved


def format_report(result: MigrationResult, questions) -> str:
    lines = [
        "NUMERICAL MIGRATION REPORT",
        f"Bank: {result.bank_path}",
        f"Records in bank: {len(questions)}",
        f"Records requiring changes: {len(result.changed)}",
        f"Unresolved records: {len(result.unresolved)}",
        "",
    ]
    if result.changed:
        lines.append("CHANGED RECORDS (before -> after)")
        for record in result.changed:
            lines.append(f"  {record['id']}")
            for change in record["changes"]:
                lines.append(
                    f"    {change['field']}: {change['before']!r} -> {change['after']!r}"
                )
    else:
        lines.append("No records require migration.")
    if result.unresolved:
        lines.append("")
        lines.append("UNRESOLVED — migration stopped, no bank changes made:")
        for entry in result.unresolved:
            lines.append(f"  {entry['id']}: {entry['reason']}")
    if result.backup:
        lines.append("")
        lines.append(f"Backup: {result.backup}")
    lines.append(f"Applied: {result.applied}")
    return "\n".join(lines)


def _write_report(report_path, path, changed, unresolved, applied, blocked=False):
    """Persist the complete plan, including when unresolved records block it."""
    write_json_atomic(
        Path(report_path),
        {
            "bank": str(path),
            "changed": changed,
            "unresolved": unresolved,
            "applied": applied,
            "blocked": blocked,
        },
    )


def migrate(
    bank_path: Path,
    *,
    backup_dir: Path | None = None,
    report_path: Path | None = None,
    topic_overrides: dict[str, str] | None = None,
    question_overrides: dict[str, str] | None = None,
    apply: bool = True,
) -> MigrationResult:
    """Validate, plan and optionally apply the migration.

    ``apply=False`` performs all checks and prints a report but writes nothing
    to the bank. Unresolved records always stop the migration before any bank
    write or backup, but an explicitly requested report is still written.
    """
    path = Path(bank_path)
    with path.open("r", encoding="utf-8") as handle:
        questions = json.load(handle)
    if not isinstance(questions, list):
        raise MigrationError(f"Question bank must be a JSON array: {path}")

    duplicate_ids, duplicate_texts, malformed = collect_bank_issues(questions)
    if duplicate_ids or duplicate_texts or malformed:
        raise MigrationError(
            "Bank failed pre-migration integrity checks; nothing was changed. "
            f"duplicate_ids={duplicate_ids}, duplicate_texts={duplicate_texts}, "
            f"malformed={malformed}"
        )

    validate_question_overrides(question_overrides, questions)
    new_bank, changed, unresolved = build_migration_plan(
        questions, topic_overrides, question_overrides
    )
    result = MigrationResult(
        bank_path=path,
        changed=changed,
        new_bank=new_bank,
        unresolved=unresolved,
    )

    report = format_report(result, questions)
    print(report)

    if unresolved:
        if report_path is not None:
            _write_report(report_path, path, changed, unresolved, False, blocked=True)
            print(f"Blocked migration report saved: {report_path}")
        raise MigrationError(
            f"{len(unresolved)} record(s) have no verified mapping; the bank was NOT changed "
            "and no backup was created. Use --topic-override or --question-override "
            "for an owner-approved decision."
        )

    if not changed:
        result.already_complete = True
        print("Migration already complete: no records changed, no backup or write performed.")
        if report_path is not None:
            _write_report(report_path, path, changed, unresolved, False)
        return result

    if report_path is not None:
        _write_report(report_path, path, changed, unresolved, apply)

    if not apply:
        print("REPORT ONLY: no backup created, bank not modified.")
        return result

    try:
        backup = backup_file(path, backup_dir)
    except BackupError as exc:
        raise MigrationError(f"Backup failed; bank was NOT modified: {exc}") from exc
    result.backup = backup
    write_json_atomic(path, new_bank)
    result.applied = True

    with path.open("r", encoding="utf-8") as handle:
        written = json.load(handle)
    if len(written) != len(questions) or [q.get("id") for q in written] != [q.get("id") for q in questions]:
        raise MigrationError(
            f"Post-write verification failed; restore from backup: {backup}"
        )
    for question in written:
        errors = structural_errors(question)
        if errors:
            raise MigrationError(
                f"Post-write structure verification failed for {question.get('id')}: "
                f"{'; '.join(errors)}; restore from backup: {backup}"
            )
        if needs_numerical_migration(question):
            raise MigrationError(
                f"Post-write contract verification failed for {question.get('id')}: "
                f"record still violates the numerical website contract; "
                f"restore from backup: {backup}"
            )
    print(f"Migration applied. Backup: {backup}")
    return result


def _parse_overrides(values: list[str] | None) -> dict[str, str]:
    overrides = {}
    for value in values or []:
        if "=" not in value:
            raise MigrationError(f"Invalid --topic-override {value!r}; expected 'slug=Existing Topic'")
        slug, topic = value.split("=", 1)
        slug, topic = slug.strip(), topic.strip()
        if not slug or not topic:
            raise MigrationError(f"Invalid --topic-override {value!r}; slug and topic must be non-empty")
        if topic not in NUMERICAL_TOPICS:
            raise MigrationError(
                f"Invalid --topic-override topic {topic!r}; expected one of: "
                f"{', '.join(NUMERICAL_TOPICS)}"
            )
        overrides[topic_key(slug)] = topic
    return overrides


def _parse_question_overrides(values: list[str] | None) -> dict[str, str]:
    overrides = {}
    for value in values or []:
        if "=" not in value:
            raise MigrationError(
                f"Invalid --question-override {value!r}; expected 'ID=Existing Topic'"
            )
        qid, topic = value.split("=", 1)
        qid, topic = qid.strip(), topic.strip()
        if not qid or not topic:
            raise MigrationError(
                f"Invalid --question-override {value!r}; ID and topic must be non-empty"
            )
        if topic not in NUMERICAL_TOPICS:
            raise MigrationError(
                f"Invalid --question-override topic {topic!r} for {qid!r}; expected one of: "
                f"{', '.join(NUMERICAL_TOPICS)}"
            )
        if qid in overrides and overrides[qid] != topic:
            raise MigrationError(
                f"Conflicting --question-override values for {qid!r}: "
                f"{overrides[qid]!r} and {topic!r}"
            )
        overrides[qid] = topic
    return overrides


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bank", type=Path, default=OUTPUT_FILES["numerical"])
    parser.add_argument("--backup-dir", type=Path, default=BACKUP_DIR)
    parser.add_argument("--report", type=Path, help="Optional JSON report path")
    parser.add_argument(
        "--topic-override",
        action="append",
        metavar="SLUG=TOPIC",
        help="Explicit owner-approved mapping applied to every record with that slug",
    )
    parser.add_argument(
        "--question-override",
        action="append",
        metavar="ID=TOPIC",
        help="Explicit owner-approved mapping for one question ID (wins over a slug override)",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Validate and report without creating a backup or changing the bank",
    )
    args = parser.parse_args(argv)

    try:
        result = migrate(
            args.bank,
            backup_dir=args.backup_dir,
            report_path=args.report,
            topic_overrides=_parse_overrides(args.topic_override),
            question_overrides=_parse_question_overrides(args.question_override),
            apply=not args.report_only,
        )
    except (MigrationError, BackupError, OSError, json.JSONDecodeError) as exc:
        print(f"MIGRATION STOPPED: {type(exc).__name__}: {exc}")
        return 1
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
