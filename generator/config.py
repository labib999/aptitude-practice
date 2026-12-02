from pathlib import Path

# Resolve paths from this file, not the terminal's current directory.
GENERATOR_DIR = Path(__file__).resolve().parent
PROJECT_DIR = GENERATOR_DIR.parent
DATA_DIR = PROJECT_DIR / "src" / "data"
PROMPTS_DIR = GENERATOR_DIR / "prompts"
SCHEMAS_DIR = GENERATOR_DIR / "schemas"

# Gemini API
MODEL = "gemini-3.5-flash"
BATCH_SIZE = 15
REQUEST_TIMEOUT_MS = 120_000
MAX_RETRIES = 4

# Desired total bank sizes. Generation uses whole batches and never overshoots.
TARGETS = {
    "numerical": 100,
    "abstract_reasoning": 100,
}

OUTPUT_FILES = {
    "numerical": DATA_DIR / "questions.json",
    "abstract_reasoning": DATA_DIR / "abstract-questions.json",
}

PROGRESS_FILE = GENERATOR_DIR / "progress.json"
REJECTED_DIR = GENERATOR_DIR / "rejected"
LOG_DIR = GENERATOR_DIR / "logs"
BACKUP_DIR = GENERATOR_DIR / "backups"
DRY_RUN_DIR = GENERATOR_DIR / "dry_run"

# PHASE 1 SAFETY SETTINGS
# DRY_RUN = True means generation is validated and reported, but neither website
# bank nor production progress is modified. Set it to False explicitly when you
# intend to append accepted batches to the real question bank.
DRY_RUN = True

# The website has no abstract-reasoning importer/renderer. Keep this False until
# that frontend support exists; the generator refuses to generate that category.
ALLOW_ABSTRACT_GENERATION = False

# Safe initial run: one numerical batch only. TEST_MODE selects the batch count;
# it does NOT control whether files are written. DRY_RUN does.
TEST_MODE = True
TEST_CATEGORY = "numerical"
TEST_BATCHES = 1
