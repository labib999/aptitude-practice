"""Deterministic bridge from generator output to the website's numerical contract.

The frontend contract is defined in ``src/types.ts`` (Category, Difficulty and
Question).  This module is the single source of truth for the mapping used by
both generation and the explicit migration.  It never guesses a topic: only
the mappings listed below are accepted, and everything else is rejected with
an actionable error.

This module has no side effects: it reads no files, loads no environment and
makes no network calls.
"""

from __future__ import annotations

import re

CATEGORIES = (
    "Numerical",
    "Logical",
    "Verbal",
    "Data Interpretation",
    "Critical Thinking",
    "Business/Situational",
)

DIFFICULTIES = ("Easy", "Medium", "Hard")

# Title Case topics already present in the website's numerical questions.
NUMERICAL_TOPICS = (
    "Percentages",
    "Averages",
    "Speed & Distance",
    "Profit & Loss",
    "Ratios",
    "Number Series",
    "Interest & Investments",
)

CATEGORY_MAP = {
    "numerical": "Numerical",
    "Numerical": "Numerical",
}

DIFFICULTY_MAP = {
    "easy": "Easy",
    "medium": "Medium",
    "hard": "Hard",
    "Easy": "Easy",
    "Medium": "Medium",
    "Hard": "Hard",
}

# Explicit, reviewed equivalents of generator topic slugs.  Keys are
# normalised by topic_key (lowercase, non-alphanumeric runs -> underscore).
TOPIC_MAP = {
    "percentages": "Percentages",
    "percentage_change": "Percentages",
    "percentage_changes": "Percentages",
    "ratios": "Ratios",
    "ratios_and_proportions": "Ratios",
    "proportions": "Ratios",
    "averages": "Averages",
    "weighted_averages": "Averages",
    "averages_and_weighted_averages": "Averages",
    "speed_and_distance": "Speed & Distance",
    "speed_distance": "Speed & Distance",
    "speed_time_and_work": "Speed & Distance",
    "speed_time_work": "Speed & Distance",
    "work": "Speed & Distance",
    "profit_and_loss": "Profit & Loss",
    "profit_loss": "Profit & Loss",
    "profit_loss_and_discounts": "Profit & Loss",
    "profit_loss_discounts": "Profit & Loss",
    "discounts": "Profit & Loss",
    "number_sequences": "Number Series",
    "number_sequence": "Number Series",
    "sequences": "Number Series",
    "simple_and_compound_interest": "Interest & Investments",
}

# Slugs for which no reviewed website equivalent exists. These are never
# mapped implicitly; an owner must supply an explicit override.
UNMAPPED_TOPICS = {
    "interest": "Use the reviewed slug 'simple_and_compound_interest' for Interest & Investments.",
    "compound_interest": "Use the reviewed slug 'simple_and_compound_interest' for Interest & Investments.",
    "business_calculations": "No existing numerical topic covers general business calculations.",
    "business_data_calculations": "No existing numerical topic covers general business calculations.",
}

REQUIRED_FIELDS = (
    "id",
    "category",
    "topic",
    "difficulty",
    "question",
    "options",
    "correctIndex",
    "explanation",
    "hint",
    "tags",
    "estimatedTimeSeconds",
    "paperAllowed",
    "calculatorAllowed",
)


class ContractError(ValueError):
    """Raised when a generated question cannot be mapped to the website contract."""


def topic_key(value: str) -> str:
    """Normalise a topic label to a stable lowercase-underscore lookup key."""
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().casefold()).strip("_")


def _map_enum(value, mapping: dict[str, str], field: str) -> str:
    if not isinstance(value, str):
        raise ContractError(f"{field} must be a string, got {type(value).__name__}")
    key = value.strip()
    if key not in mapping:
        valid = ", ".join(sorted(mapping))
        raise ContractError(f"unsupported {field} {value!r}; expected one of: {valid}")
    return mapping[key]


def _map_topic(value, overrides: dict[str, str] | None) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractError("topic must be a non-empty string")
    topic = value.strip()
    if topic in NUMERICAL_TOPICS:
        return topic

    key = topic_key(topic)
    if overrides and key in overrides:
        override = overrides[key]
        if override not in NUMERICAL_TOPICS:
            raise ContractError(
                f"explicit topic override {topic!r} -> {override!r} is not an existing "
                f"website topic; expected one of: {', '.join(NUMERICAL_TOPICS)}"
            )
        return override
    if key in TOPIC_MAP:
        return TOPIC_MAP[key]
    if key in UNMAPPED_TOPICS:
        raise ContractError(
            f"topic {topic!r} has no verified website equivalent: {UNMAPPED_TOPICS[key]} "
            "Supply an explicit --topic-override if an owner has decided the mapping."
        )
    raise ContractError(
        f"unknown topic {topic!r}; no verified website mapping. "
        "Add an explicit entry to TOPIC_MAP or supply --topic-override."
    )


def normalize_numerical_question(question: dict, *, topic_overrides: dict[str, str] | None = None) -> dict:
    """Return a copy of *question* using the website's exact metadata values.

    Only ``category``, ``difficulty`` and ``topic`` are changed.  All question
    content, options, answer index, explanation, hint, tags, timing and
    permissions are copied unchanged.  The operation is deterministic.
    """
    if not isinstance(question, dict):
        raise ContractError("question must be an object")

    normalised = dict(question)
    normalised["category"] = _map_enum(question.get("category"), CATEGORY_MAP, "category")
    normalised["difficulty"] = _map_enum(question.get("difficulty"), DIFFICULTY_MAP, "difficulty")
    normalised["topic"] = _map_topic(question.get("topic"), topic_overrides)
    return normalised


def structural_errors(question) -> list[str]:
    """Field/type checks that do not depend on enum casing (legacy bank safe)."""
    if not isinstance(question, dict):
        return ["item must be an object"]

    errors = []
    missing = [field for field in REQUIRED_FIELDS if field not in question]
    if missing:
        errors.append(f"missing fields: {', '.join(missing)}")
        return errors

    for field in ("id", "category", "topic", "difficulty", "question", "explanation", "hint"):
        if not isinstance(question[field], str) or not question[field].strip():
            errors.append(f"{field} must be a non-empty string")

    options = question["options"]
    if not isinstance(options, list) or len(options) != 4:
        errors.append("options must be a list of exactly four strings")
    elif not all(isinstance(option, str) and option.strip() for option in options):
        errors.append("all options must be non-empty strings")

    answer = question["correctIndex"]
    if isinstance(answer, bool) or not isinstance(answer, int) or answer not in range(4):
        errors.append("correctIndex must be an integer from 0 to 3")

    tags = question["tags"]
    if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
        errors.append("tags must be an array of strings")

    seconds = question["estimatedTimeSeconds"]
    if isinstance(seconds, bool) or not isinstance(seconds, int) or seconds <= 0:
        errors.append("estimatedTimeSeconds must be a positive integer")

    for field in ("paperAllowed", "calculatorAllowed"):
        if not isinstance(question[field], bool):
            errors.append(f"{field} must be a boolean")
    return errors


def validate_website_question(question) -> list[str]:
    """Validate a numerical question against the exact frontend contract."""
    errors = structural_errors(question)
    if errors:
        return errors
    if question["category"] != "Numerical":
        errors.append(f"category must be 'Numerical', got {question['category']!r}")
    if question["difficulty"] not in DIFFICULTIES:
        errors.append(f"difficulty must be one of {DIFFICULTIES}, got {question['difficulty']!r}")
    if question["topic"] not in NUMERICAL_TOPICS:
        errors.append(
            f"topic must be an existing website topic {NUMERICAL_TOPICS}, got {question['topic']!r}"
        )
    return errors


def needs_numerical_migration(question) -> bool:
    """True only for numerical records that still violate the website contract.

    The shared numerical bank also contains original Logical/Verbal/... records
    in other categories.  Those are valid website questions and must never be
    touched by a numerical migration, so they are excluded here.
    """
    if not isinstance(question, dict):
        return False
    category = question.get("category")
    if not isinstance(category, str) or category.strip().casefold() != "numerical":
        return False
    return bool(validate_website_question(question))
