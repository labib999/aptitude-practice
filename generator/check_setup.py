"""Offline checks: no Gemini API call and no question-bank modifications."""
import json
from config import (
    BATCH_SIZE, OUTPUT_FILES, PROMPTS_DIR, SCHEMAS_DIR,
    TEST_MODE, TEST_CATEGORY, TEST_BATCHES,
    DRY_RUN, ALLOW_ABSTRACT_GENERATION,
)
from website_contract import needs_numerical_migration, structural_errors


def main():
    print("Checking generator files...")
    for category in OUTPUT_FILES:
        prompt = PROMPTS_DIR / f"{category}.txt"
        schema = SCHEMAS_DIR / f"{category}.json"
        assert prompt.is_file(), f"Missing prompt: {prompt}"
        assert schema.is_file(), f"Missing schema: {schema}"
        with schema.open("r", encoding="utf-8") as f:
            parsed = json.load(f)
        assert parsed.get("type") == "ARRAY", f"Schema must describe an array: {schema}"
        print(f"  OK: {category} prompt and schema")
        output = OUTPUT_FILES[category]
        if output.exists():
            with output.open("r", encoding="utf-8") as f:
                bank = json.load(f)
            assert isinstance(bank, list), f"Question bank must be a JSON array: {output}"
            print(f"  OK: {output.name} ({len(bank)} existing questions)")
            if category == "numerical":
                malformed = [q.get("id", "?") for q in bank if structural_errors(q)]
                needs_migration = [
                    q.get("id", "?") for q in bank if needs_numerical_migration(q)
                ]
                print(f"    malformed records: {len(malformed)}")
                print(f"    records needing website-contract migration: {len(needs_migration)}")
                if needs_migration:
                    print(f"    example IDs: {', '.join(map(str, needs_migration[:5]))}")
        else:
            print(f"  NOTE: bank not found yet (expected location: {output})")

    assert BATCH_SIZE == 15
    assert TEST_CATEGORY in OUTPUT_FILES
    assert TEST_BATCHES >= 1
    print(f"\nConfiguration OK. TEST_MODE={TEST_MODE}; category={TEST_CATEGORY}; batches={TEST_BATCHES}")
    print(f"DRY_RUN={DRY_RUN} (True = no website bank/progress writes)")
    print(f"ALLOW_ABSTRACT_GENERATION={ALLOW_ABSTRACT_GENERATION}")
    if ALLOW_ABSTRACT_GENERATION:
        print("WARNING: abstract generation is enabled but website rendering is not implemented.")
    print("No API request was made. No question bank was changed.")


if __name__ == "__main__":
    main()
