Aptitude Generator --- Audit Instructions
Purpose: Inspect the current question-generation pipeline and
produce a reliable, evidence-based audit before any code is changed.

Project root: L:\fun stuff\Aptitude\generator
Website question banks: -
L:\fun stuff\Aptitude\src\data\questions.json --- numerical
reasoning - L:\fun stuff\Aptitude\src\data\abstract-questions.json ---
abstract reasoning
Instructions to OpenCode
Act as a senior Python engineer reviewing a small production-style
content-generation pipeline.

This is an inspection-only task. Do not edit, create, delete, rename,
format, or overwrite any project files. Do not run the generator or make
API calls. Do not modify either question bank. You may run safe,
read-only checks and tests that do not write to project files. If a
check could change files or call an external service, do not run it;
explain why.

Inspect the complete relevant project, not just generator.py. Follow
the actual imports and call flow. Read the configuration, prompts,
schemas, validators, setup checks, persistence logic, and
README/documentation. Also inspect the website's question-bank shape and
the code that consumes those JSON files if it is available in the
repository.

Do not assume that this document's description of the project is
perfectly current. Verify every claim against the files currently
present. If the project differs from this description, report the
difference.
Known project context (verify against current files)
- Python generator calls the Gemini API using the google-genai
  package and loads its API key from .env.
- The configured model was gemini-3.5-flash.
- Intended batch size: 15 questions.
- Intended generation targets: 100 numerical and 100
  abstract-reasoning questions.
- The generator has separate numerical and abstract-reasoning
  prompts/schemas/validation paths.
- Expected output files are the two website JSON banks listed above.
- A test/safe mode was previously configured for one numerical batch.
  Verify the current configuration; do not change it.
- The numerical bank previously contained 60 questions after one
  generated batch was appended to an original set of 45. The abstract
  bank was initialized as valid empty JSON ([]). These counts may
  have changed; inspect current files read-only if available.
- A generated numerical batch was previously reviewed. One issue was
  found in NUM-AVG-101: an option contained the stray word Lisboa
  ("$125,000 Lisboa"). The user corrected this manually. Check
  whether the defect remains, but do not modify it.
Audit objectives
1. Architecture and execution flow
Trace the full execution path, from startup to final save:
1. Environment/config loading.
2. Prompt and schema loading.
3. Existing question-bank loading.
4. API request construction and response parsing.
5. JSON extraction/normalization, if any.
6. Structural and semantic validation.
7. Duplicate detection against both the existing bank and the current
   batch.
8. Retry and failure handling.
9. Progress tracking and resume behavior.
10. Atomic persistence and backup/recovery behavior.
11. Test-mode behavior and safeguards.
For each stage, identify the responsible file and function. Explain the
actual order of operations and where exceptions are handled.
2. Correctness and data integrity
Check for: - Invalid or inconsistent JSON structures. - Missing required
fields, wrong types, empty strings, invalid option counts, and malformed
values. - Invalid correctIndex / answer-key references and
out-of-range indexes. - Duplicate IDs and duplicate question text,
including duplicates against the existing bank. - IDs that collide
across categories or batches. - Incorrect or inconsistent category,
topic, difficulty, question type, or metadata. - Unsafe append/overwrite
behavior. - Risk of losing existing questions if an API call,
validation, or save fails. - Non-atomic writes, partial writes, and
unsafe recovery behavior. - Resume logic that could skip, duplicate, or
overwrite questions. - Progress state that can become inconsistent with
the actual bank.

Do not claim a question's answer is mathematically correct unless you
independently recompute it from the question and options. Clearly
distinguish checks that are automated from checks that require human
judgment.
3. Quality-control gap analysis
Evaluate what the current code actually checks and what it does not
check.

Assess whether the pipeline can reliably detect these problems before
appending a batch:
- Stray or accidental text in options (like the previous Lisboa
  defect).
- Duplicate or near-duplicate questions.
- Ambiguous wording or missing assumptions.
- Multiple correct options or no correct option.
- Incorrect numerical calculations or incorrect answer keys.
- Explanations that do not support the marked answer.
- Implausible units, values, dates, percentages, or arithmetic.
- Difficulty labels that do not match the reasoning required.
- Topic distribution drift or repeated templates.
- Abstract-reasoning visual data that is incomplete, contradictory, or
  not renderable by the website.
- Questions that pass JSON validation but are unsuitable for the
  actual website UI.
For each issue, classify the current detection capability as: -
Automated and reliable - Partially checked - Not checked -
Requires human review

Do not imply that an LLM self-check proves mathematical correctness. If
proposing an LLM-based reviewer, describe it as an additional
probabilistic filter, not a source of truth.
4. Website compatibility
Inspect the frontend code that reads and renders both question banks, if
present.

Verify: - Exact expected JSON shape and field names. - Required versus
optional fields. - How options and correct answers are indexed. - How
hints and explanations are displayed. - How numerical and abstract
question types are selected. - How abstract visual data is interpreted
and rendered. - Whether generated values can break rendering or cause
runtime errors.

Identify mismatches between the generator's schemas and the website's
actual expectations.
5. Reliability, API use, and operational safeguards
Inspect: - Timeout and retry configuration. - Retry handling for rate
limits, transient server errors, malformed responses, and permanent
errors. - Whether retries can accidentally append the same batch
twice. - Token/output limits and truncation handling. - API key handling
and accidental secret logging. - Whether request failures leave the
question bank untouched. - Whether rejected batches are retained for
diagnosis without being mistaken for approved questions. - Whether the
generator can resume safely after interruption.

Do not reveal the contents of .env or any API key. It is sufficient to
report whether the key is loaded safely and whether it could be exposed
by logging or error handling.
Required output
Create the audit report in your response (do not create or edit a
project file) using this exact structure:
Aptitude Generator Audit Report
1. Executive Summary
- Overall assessment: Good / Needs improvement / Unsafe to run
- Most important findings (maximum 5)
- Is it safe to run another generation batch right now? Explain.
2. Project Inventory
A table with: - File path - Responsibility - Inspected? (Yes/No) - Notes

Include all relevant Python files, prompts, schemas, configuration,
progress/state files, output banks, and relevant frontend consumer
files.
3. Actual Generation Flow
Describe the verified execution sequence and cite file names and
function names.
4. Existing Safeguards
List each safeguard, where it is implemented, and whether it works as
intended.
5. Findings
For every finding include: - ID (e.g. F-01) - Severity: Critical /
High / Medium / Low / Informational - Area - Exact file and
function/line reference - Evidence from the code or data - Why it
matters - Recommended fix

Do not invent line numbers. If exact line numbers are unavailable, cite
the function or section.
6. QC Coverage Matrix
Use a table with columns: - Quality issue - Current coverage -
Evidence - Recommended control - Can it be fully automated?

Include all the quality issues listed in the audit objectives.
7. Website Compatibility
Report confirmed compatibility, mismatches, and anything you could not
verify.
8. Data-Bank Integrity
Report current counts, duplicate checks, malformed records, and any
suspicious records. Do not modify anything.
9. Recommended QC Design
Propose a staged validation pipeline in this order: 1. Parse and schema
validation. 2. Required-field and range validation. 3. Duplicate and
near-duplicate detection. 4. Deterministic checks for
calculations/answer indexes wherever feasible. 5. Abstract visual-data
consistency and renderability checks. 6. Heuristic text/content checks.
7. Optional independent LLM review for ambiguity and explanation
consistency. 8. Human review for uncertain or high-impact cases. 9.
Commit only fully accepted batches using safe atomic persistence.

For each stage, state: - What it checks. - Whether it should reject,
warn, or send for review. - Whether it is deterministic or
probabilistic. - False-positive/false-negative risks.

Adapt this design to the actual codebase. Do not recommend a large
rewrite if small, safe additions are sufficient.
10. Prioritized Implementation Plan
Separate into: - Must fix before the next generation run. - Should fix
soon. - Optional improvements.

Order by risk reduction and implementation effort. Keep the current
project architecture where reasonable.
11. Safe Test Plan
Give commands or test cases that can verify the proposed improvements
without making API calls or changing the real question banks. Clearly
mark any command that writes files. Prefer temporary test fixtures and
isolated output paths.
12. Questions / Unknowns
List anything you could not verify and the exact file or information
needed.
Audit standards
- Be specific and evidence-based. Avoid generic advice.
- Never assume a feature exists because a README claims it exists;
  verify the implementation.
- Never mark a control as working merely because a function has a
  promising name.
- Separate observed facts, inferred risks, and recommendations.
- Report failed checks honestly. Do not hide uncertainty.
- Do not edit code during this audit.
- Do not run generator.py, call Gemini, or otherwise consume API
  quota.
- Do not print, copy, or expose secrets.
- Finish with a clear verdict: Can the user safely run the next
  15-question batch? Yes / No / Only after specified fixes.