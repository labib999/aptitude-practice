APTITUDE QUESTION GENERATOR — PHASE 1 SAFE WORKFLOW

1. Copy these replacement files/folders into your existing generator folder:
   - generator.py
   - config.py
   - check_setup.py
   - website_contract.py   (new: deterministic website-contract normalisation)
   - safe_write.py         (new: timestamped backup + atomic JSON write)
   - migrate_numerical.py  (new: separate, explicitly invoked data migration)
   - tests/                (new: offline unit tests)
   - prompts/ and schemas/ (keep your existing prompt text and schemas)

2. Do NOT replace or delete your existing .env file. It contains your API key.
   Do NOT upload .env or .venv to GitHub. The API key is read only when a real
   client is built (generator.py -> build_client), never during offline checks.

3. Keep your existing Python virtual environment. It does not belong in this ZIP.

4. Run the offline check from PowerShell (no API call, no file changes):
   cd "L:\fun stuff\Aptitude\generator"
   .\.venv\Scripts\Activate.ps1
   python check_setup.py
   python -m unittest discover -s tests -v

5. PHASE 1 SAFETY SETTINGS (config.py)
   - MODEL: gemini-3.5-flash; BATCH_SIZE: 15; MAX_RETRIES: 4
   - DRY_RUN = True            <- DEFAULT. See "DRY RUN vs PRODUCTION" below.
   - ALLOW_ABSTRACT_GENERATION = False
   - TEST_MODE = True; TEST_CATEGORY = numerical; TEST_BATCHES = 1
   TEST_MODE only controls HOW MANY batches run. It never controls writes.
   DRY_RUN is the setting that controls writes.

DRY RUN vs PRODUCTION
- DRY_RUN = True (default and current setting): a generated batch is parsed,
  validated, normalised to the website contract, and saved to
  generator/dry_run/<category>-<timestamp>.json. Neither src/data/questions.json
  nor src/data/abstract-questions.json is modified, and generator/progress.json
  is not modified. The terminal prints a clear "MODE: DRY RUN" banner.
- DRY_RUN = False: an accepted batch is backed up first, then appended to the
  real bank with atomic replace, then progress.json is updated. The terminal
  prints "MODE: PRODUCTION (writes enabled)" and "PRODUCTION: accepted batches
  WILL be appended to the website bank." Set this explicitly and deliberately.
- Do not run generator.py until you have reviewed a dry-run output and decided
  the content is suitable.

ABSTRACT GENERATION IS DISABLED
The website has no abstract-questions importer and no visualData renderer, and
Question.options is string[] while the abstract schema emits objects. Calling
generate_batches("abstract_reasoning", ...) raises a RuntimeError before any
client is built or API call is made. ALLOW_ABSTRACT_GENERATION stays False until
that frontend support exists. Nothing was deleted: abstract-questions.json, its
schema and its prompt are all still present.

BACKUPS
Before every accepted production write, safe_write.backup_file() copies the
existing bank byte-for-byte to generator/backups/<stem>.<timestamp>.bak. The
timestamp includes microseconds and a collision loop uses exclusive creation,
so an existing backup is never overwritten. If backup creation fails, the
write is aborted and the bank is left untouched. Writes use the original
temp-file + atomic replace mechanism.

NORMALISATION
website_contract.py is the single source of truth. normalize_numerical_question()
changes ONLY category, difficulty and topic:
  numerical -> Numerical;  easy/medium/hard -> Easy/Medium/Hard
  reviewed topic slugs -> existing Title Case topics, e.g.
    percentages -> Percentages, ratios_and_proportions -> Ratios,
    weighted_averages -> Averages, number_sequences -> Number Series,
    speed_time_work -> Speed & Distance, profit_loss_discounts -> Profit & Loss,
    simple_and_compound_interest -> Interest & Investments
The seven supported Numerical topic labels are Percentages, Ratios, Number
Series, Averages, Profit & Loss, Speed & Distance and Interest & Investments.
Unknown slugs are never guessed. Slugs with no reviewed equivalent (business
calculations and business data calculations) are explicitly rejected with an
actionable error. Every normalised question is validated against the exact
frontend contract before it can be persisted.

EXPLICIT MIGRATION OF THE EXISTING 30 GENERATED RECORDS
The real bank currently mixes 30 Title Case records with 30 lowercase generated
records. Migration is NEVER run at startup or by generator.py. Run it only after
reviewing its report:

  # 1) Read-only report. No backup, no write. Review every before/after value.
  python migrate_numerical.py --report-only

  # 2) Apply. A timestamped backup is created automatically; a JSON report is
  #    written as well. Stop if any record is unresolved.
  python migrate_numerical.py --report backups/migration-report.json

  # 3) For an owner-approved whole-slug decision, use --topic-override. Every
  #    record with that slug is changed. The value below is only a syntax
  #    example — do not copy it as a mapping decision:
  python migrate_numerical.py --topic-override "business_calculations=Profit & Loss"

  # 4) For a decision that applies to only ONE question, use --question-override.
  #    It wins over --topic-override for that ID and lets two records sharing a
  #    slug receive different topics. Repeat the flag for each record:
  python migrate_numerical.py --question-override "NUM-BDC-008=Profit & Loss" --question-override "NUM-BDC-015=Percentages"

Notes on migration:
  - It preserves wording, options, answer index, explanation, hint, tags,
    timing and permissions; only category/difficulty/topic can change.
  - It checks duplicate IDs, duplicate question text and malformed records
    before doing anything, and stops on any unmapped topic.
  - It is idempotent: a second run detects a fully migrated bank and makes no
    changes, creates no backup and does not rewrite the file.
  - Overrides are validated: they must use 'ID=Topic' or 'slug=Topic', the topic
    must be one of the seven supported website topics, question IDs must exist
    in the bank, and conflicting duplicate IDs are rejected.
  - If unresolved records block the migration, the bank is not written and no
    backup is created, but an explicitly requested --report JSON is written
    with the full plan (changed, unresolved, blocked=true).
  - It can be pointed at a copy for rehearsal: --bank <path> --backup-dir <path>
  - Interest records using simple_and_compound_interest now map automatically to
    Interest & Investments. The four remaining business-calculation records in
    the real bank still need explicit owner decisions, so the migration will
    STOP until --question-override values are supplied. No production migration
    was executed during Phase 1 or Phase 2 implementation.

REMAINING LIMITATIONS
The validator checks structure, fields, difficulty balance, duplicate IDs and
normalized duplicate question text. It cannot prove mathematical correctness or
that a visual puzzle has exactly one valid answer. Review accepted questions
before relying on them in a recruitment practice site.
