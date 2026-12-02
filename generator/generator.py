"""Generate validated aptitude question batches into the website JSON banks."""

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

from config import (
    MODEL, BATCH_SIZE, REQUEST_TIMEOUT_MS, MAX_RETRIES,
    OUTPUT_FILES, PROGRESS_FILE, REJECTED_DIR, PROMPTS_DIR,
    SCHEMAS_DIR, TARGETS, TEST_MODE, TEST_CATEGORY, TEST_BATCHES,
    DRY_RUN, ALLOW_ABSTRACT_GENERATION, BACKUP_DIR, DRY_RUN_DIR,
)
from safe_write import BackupError, backup_file, write_json_atomic
from website_contract import (
    ContractError,
    normalize_numerical_question,
    validate_website_question,
)

def load_local_env():
    """Load simple KEY=VALUE entries from this folder's .env without extra dependencies."""
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def normalize_question(value):
    return re.sub(r"\s+", " ", str(value).casefold()).strip()


def load_category_assets(category):
    prompt_path = PROMPTS_DIR / f"{category}.txt"
    schema_path = SCHEMAS_DIR / f"{category}.json"
    if not prompt_path.is_file():
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")
    if not schema_path.is_file():
        raise FileNotFoundError(f"Schema file not found: {schema_path}")
    return prompt_path.read_text(encoding="utf-8"), read_json(schema_path)


def validate_common(q, index, errors, category, seen_ids, seen_text):
    if not isinstance(q, dict):
        errors.append(f"Question {index}: item must be an object")
        return False

    required = ["id", "category", "topic", "difficulty", "question", "options",
                "correctIndex", "explanation", "hint", "tags", "estimatedTimeSeconds"]
    if category == "numerical":
        required += ["paperAllowed", "calculatorAllowed"]
    else:
        required += ["questionType", "visualData", "rule"]

    missing = [field for field in required if field not in q]
    if missing:
        errors.append(f"Question {index}: missing fields: {', '.join(missing)}")
        return False

    qid = q["id"]
    if not isinstance(qid, str) or not qid.strip():
        errors.append(f"Question {index}: id must be a non-empty string")
    elif qid in seen_ids:
        errors.append(f"{qid}: duplicate ID")
    else:
        seen_ids.add(qid)

    text = q["question"]
    if not isinstance(text, str) or not text.strip():
        errors.append(f"{qid}: question must be non-empty text")
    else:
        normalized = normalize_question(text)
        if normalized in seen_text:
            errors.append(f"{qid}: duplicate question text")
        seen_text.add(normalized)

    if q["category"] != category:
        errors.append(f"{qid}: category must be {category}")
    if q["difficulty"] not in ("easy", "medium", "hard"):
        errors.append(f"{qid}: invalid difficulty")
    if not isinstance(q["topic"], str) or not q["topic"].strip():
        errors.append(f"{qid}: topic must be non-empty text")

    options = q["options"]
    if not isinstance(options, list) or len(options) != 4:
        errors.append(f"{qid}: must contain exactly four options")
    elif category == "numerical" and not all(isinstance(x, str) and x.strip() for x in options):
        errors.append(f"{qid}: all numerical options must be non-empty strings")
    elif category == "abstract_reasoning" and not all(isinstance(x, dict) for x in options):
        errors.append(f"{qid}: all visual options must be objects")

    answer = q["correctIndex"]
    if isinstance(answer, bool) or not isinstance(answer, int) or answer not in range(4):
        errors.append(f"{qid}: correctIndex must be an integer from 0 to 3")

    for field in ("explanation", "hint"):
        if not isinstance(q[field], str) or not q[field].strip():
            errors.append(f"{qid}: {field} must be non-empty text")
    if category == "abstract_reasoning" and (not isinstance(q["rule"], str) or not q["rule"].strip()):
        errors.append(f"{qid}: rule must be non-empty text")

    if not isinstance(q["tags"], list) or not all(isinstance(tag, str) for tag in q["tags"]):
        errors.append(f"{qid}: tags must be an array of strings")
    if isinstance(q["estimatedTimeSeconds"], bool) or not isinstance(q["estimatedTimeSeconds"], int) or q["estimatedTimeSeconds"] <= 0:
        errors.append(f"{qid}: estimatedTimeSeconds must be a positive integer")

    return True


def validate_element(element, label, errors):
    if not isinstance(element, dict):
        errors.append(f"{label}: visual element must be an object")
        return
    shape = element.get("shape")
    supported = {"circle", "square", "rectangle", "triangle", "diamond", "polygon", "arrow", "line", "dot"}
    if shape not in supported:
        errors.append(f"{label}: unsupported or missing shape {shape!r}")
    for field in ("x", "y", "size", "rotation", "fill", "stroke"):
        if field not in element:
            errors.append(f"{label}: element missing {field}")
    for field in ("x", "y"):
        value = element.get(field)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100:
            errors.append(f"{label}: {field} must be between 0 and 100")
    if shape in {"line", "arrow"} and not all(k in element for k in ("start", "end")):
        errors.append(f"{label}: {shape} needs start and end coordinates")
    if shape == "polygon" and not isinstance(element.get("points"), list):
        errors.append(f"{label}: polygon needs a points array")


def validate_visual_data(q, errors):
    qid = q.get("id", "unknown")
    visual = q.get("visualData")
    if not isinstance(visual, dict):
        errors.append(f"{qid}: visualData must be an object")
        return
    qtype = q.get("questionType")
    if qtype == "matrix_reasoning":
        rows, cols, cells = visual.get("rows"), visual.get("columns"), visual.get("cells")
        if not isinstance(rows, int) or not isinstance(cols, int) or rows < 2 or cols < 2:
            errors.append(f"{qid}: matrix rows/columns must be integers >= 2")
        if not isinstance(cells, list) or (isinstance(rows, int) and isinstance(cols, int) and len(cells) != rows * cols):
            errors.append(f"{qid}: matrix cells must contain rows × columns entries")
        else:
            for ci, cell in enumerate(cells):
                if not isinstance(cell, dict) or not isinstance(cell.get("elements"), list):
                    errors.append(f"{qid}: matrix cell {ci} must contain an elements array")
                else:
                    for ei, element in enumerate(cell["elements"]):
                        validate_element(element, f"{qid} cell {ci} element {ei}", errors)
    else:
        figures = visual.get("figures")
        if not isinstance(figures, list) or not figures:
            errors.append(f"{qid}: visualData.figures must be a non-empty array")
        else:
            for fi, figure in enumerate(figures):
                if not isinstance(figure, dict) or not isinstance(figure.get("elements"), list):
                    errors.append(f"{qid}: figure {fi} must contain an elements array")
                else:
                    for ei, element in enumerate(figure["elements"]):
                        validate_element(element, f"{qid} figure {fi} element {ei}", errors)

    for oi, option in enumerate(q.get("options", [])):
        if not isinstance(option, dict) or not isinstance(option.get("elements"), list):
            errors.append(f"{qid}: option {oi} must contain an elements array")
        else:
            for ei, element in enumerate(option["elements"]):
                validate_element(element, f"{qid} option {oi} element {ei}", errors)


def validate_batch(batch, category, existing_questions):
    errors = []
    if not isinstance(batch, list):
        return ["Gemini response must be a JSON array"]
    if len(batch) != BATCH_SIZE:
        errors.append(f"Expected exactly {BATCH_SIZE} questions; received {len(batch)}")

    seen_ids = {q.get("id") for q in existing_questions if isinstance(q, dict)}
    seen_text = {normalize_question(q.get("question", "")) for q in existing_questions if isinstance(q, dict)}
    counts = {"easy": 0, "medium": 0, "hard": 0}

    for index, q in enumerate(batch, start=1):
        valid_object = validate_common(q, index, errors, category, seen_ids, seen_text)
        if not valid_object:
            continue
        if q.get("difficulty") in counts:
            counts[q["difficulty"]] += 1

        if category == "numerical":
            for field in ("paperAllowed", "calculatorAllowed"):
                if not isinstance(q.get(field), bool):
                    errors.append(f"{q.get('id')}: {field} must be boolean")
        else:
            allowed_types = {"visual_sequence", "matrix_reasoning", "odd_one_out", "shape_transformation", "symbol_patterns", "diagrammatic_rules"}
            if q.get("questionType") not in allowed_types:
                errors.append(f"{q.get('id')}: invalid questionType")
            validate_visual_data(q, errors)

    expected = {"easy": 3, "medium": 8, "hard": 4}
    if counts != expected:
        errors.append(f"Difficulty distribution must be {expected}; got {counts}")
    return errors


def assert_generation_allowed(category):
    """Refuse categories the website cannot consume."""
    if category == "abstract_reasoning" and not ALLOW_ABSTRACT_GENERATION:
        raise RuntimeError(
            "Abstract-reasoning generation is disabled: the website has no "
            "abstract-questions importer and no visualData renderer. Do not enable "
            "ALLOW_ABSTRACT_GENERATION until that frontend support exists."
        )


def normalise_batch_for_website(batch, category, topic_overrides=None):
    """Map generated metadata to the website contract and validate the result.

    Returns ``(normalised_batch, errors)``.  This function never writes files.
    """
    if category != "numerical":
        return list(batch), []

    normalised, errors = [], []
    for question in batch:
        qid = question.get("id", "unknown") if isinstance(question, dict) else "unknown"
        try:
            converted = normalize_numerical_question(question, topic_overrides=topic_overrides)
        except ContractError as exc:
            errors.append(f"{qid}: normalisation failed: {exc}")
            continue
        for error in validate_website_question(converted):
            errors.append(f"{qid}: website contract: {error}")
        normalised.append(converted)
    return normalised, errors


def build_client():
    # Loaded here, not at import time, so offline checks/tests have no env side effects.
    load_local_env()
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY not found. Add it to generator/.env")
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise RuntimeError("Gemini SDK missing. Activate the generator virtual environment and install google-genai.") from exc
    return genai.Client(api_key=key, http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS))


def generate_batch(client, category, existing_questions):
    from google.genai import types
    prompt, schema = load_category_assets(category)
    existing_ids = [q.get("id") for q in existing_questions if isinstance(q, dict) and q.get("id")]
    prompt += "\n\nEXISTING QUESTION IDS — DO NOT REUSE:\n" + json.dumps(existing_ids, ensure_ascii=False)
    prompt += f"\n\nGenerate exactly {BATCH_SIZE} new questions. Return JSON only."

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            print(f"Calling {MODEL} (attempt {attempt}/{MAX_RETRIES})...")
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=0.7,
                ),
            )
            if not response.text:
                raise ValueError("Gemini returned an empty response")
            return json.loads(response.text)
        except Exception as exc:
            print(f"Request/JSON error: {type(exc).__name__}: {exc}")
            if attempt == MAX_RETRIES:
                raise
            wait = min(10 * (2 ** (attempt - 1)), 60)
            print(f"Retrying in {wait}s...")
            time.sleep(wait)


def save_rejected(category, batch, errors):
    REJECTED_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = REJECTED_DIR / f"{category}-{stamp}.json"
    write_json_atomic(path, {"category": category, "errors": errors, "questions": batch})
    print(f"Rejected batch saved: {path}")


def generate_batches(category, batches_to_generate, client=None, dry_run=None):
    assert_generation_allowed(category)
    if category not in OUTPUT_FILES:
        raise ValueError(f"Unknown category: {category}")
    if batches_to_generate < 1:
        raise ValueError("batches_to_generate must be at least 1")

    active_dry_run = DRY_RUN if dry_run is None else bool(dry_run)
    mode = "DRY RUN (no website bank or progress changes)" if active_dry_run else "PRODUCTION (writes enabled)"
    print("=" * 56)
    print(f"MODE: {mode}")
    print("=" * 56)

    output_path = OUTPUT_FILES[category]
    questions = read_json(output_path, [])
    if not isinstance(questions, list):
        raise ValueError(f"Question bank must be a JSON array: {output_path}")

    # Check existing bank IDs before generating anything.
    ids = [q.get("id") for q in questions if isinstance(q, dict) and q.get("id")]
    if len(ids) != len(set(ids)):
        raise ValueError(f"Existing bank contains duplicate IDs: {output_path}")

    client = client or build_client()
    print(f"\nCategory: {category}")
    print(f"Existing questions: {len(questions)}")
    print(f"Planned batches: {batches_to_generate} × {BATCH_SIZE}")

    completed_this_run = 0
    for batch_number in range(1, batches_to_generate + 1):
        print(f"\nBatch {batch_number}/{batches_to_generate}")
        batch = generate_batch(client, category, questions)
        errors = validate_batch(batch, category, questions)
        if not errors:
            batch, errors = normalise_batch_for_website(batch, category)
        if errors:
            for error in errors:
                print(f"VALIDATION: {error}")
            save_rejected(category, batch, errors)
            print("Stopped. The website question bank was not modified by this batch.")
            break

        # All checks passed on the normalised batch. The in-memory list is used
        # for duplicate checks; the real bank is only touched in production mode.
        questions.extend(batch)
        if active_dry_run:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            dry_path = DRY_RUN_DIR / f"{category}-{stamp}.json"
            write_json_atomic(dry_path, {
                "mode": "DRY_RUN",
                "category": category,
                "source_bank": str(output_path),
                "questions": batch,
                "bank_would_contain": len(questions),
            })
            print(f"DRY RUN output saved: {dry_path}")
            print(f"DRY RUN: website bank and progress.json were NOT changed.")
        else:
            try:
                backup = backup_file(output_path, BACKUP_DIR)
            except BackupError as exc:
                raise RuntimeError(
                    f"Backup failed; production bank was NOT written: {exc}"
                ) from exc
            print(f"Backup created: {backup}")
            write_json_atomic(output_path, questions)

            progress = read_json(PROGRESS_FILE, {}) or {}
            progress[category] = {
                "total_saved": len(questions),
                "batches_completed_this_run": completed_this_run + 1,
                "last_batch_size": len(batch),
                "updated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            }
            write_json_atomic(PROGRESS_FILE, progress)
            print(f"Saved batch. {len(questions)} total questions in {output_path.name}.")
        completed_this_run += 1

    print(f"Run complete: {completed_this_run}/{batches_to_generate} batches accepted ({mode}).")
    return completed_this_run


def main():
    print("=" * 56)
    print("APTITUDE QUESTION GENERATOR")
    print(f"Model: {MODEL} | Batch size: {BATCH_SIZE}")
    if DRY_RUN:
        print("DRY RUN: no website bank or production progress will be changed.")
    else:
        print("PRODUCTION: accepted batches WILL be appended to the website bank.")
    print("=" * 56)
    if TEST_MODE:
        print(f"TEST MODE: {TEST_BATCHES} batch(es), category={TEST_CATEGORY}")
        generate_batches(TEST_CATEGORY, TEST_BATCHES)
    else:
        for category, target in TARGETS.items():
            if category == "abstract_reasoning" and not ALLOW_ABSTRACT_GENERATION:
                print(
                    "abstract_reasoning: skipped — frontend importer/renderer is not "
                    "implemented (ALLOW_ABSTRACT_GENERATION = False)."
                )
                continue
            current = read_json(OUTPUT_FILES[category], [])
            remaining = max(0, target - len(current))
            # Keep batches whole; never exceed the configured target.
            batches = remaining // BATCH_SIZE
            if remaining % BATCH_SIZE:
                print(f"{category}: {remaining % BATCH_SIZE} questions short of a full batch; stopping at whole batches to avoid overshooting target {target}.")
            if batches:
                generate_batches(category, batches)
            else:
                print(f"{category}: target already reached or fewer than {BATCH_SIZE} slots remain.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped by user. Previously saved batches remain intact.")
    except Exception as exc:
        print(f"\nGeneration stopped: {type(exc).__name__}: {exc}")
        raise
