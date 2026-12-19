# Aptitude Practice

A personal, local-first aptitude trainer. Short practice sets with instant feedback, explanations, hints, and simple adaptive question selection.

No backend, accounts, or external services. Progress is stored in the browser's `localStorage`.

## Run

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # type-check and production build
npm run preview  # preview the production build
```

## Practice areas

The bank is organised into six areas:

| Area | Focus |
| --- | --- |
| Numerical Reasoning | Arithmetic, business maths, algebra, geometry, probability, and data interpretation |
| Abstract / Non-verbal Reasoning | Matrices, rotations, reflections, shape sequences, and spatial patterns |
| Language & Verbal Ability | Grammar, vocabulary, analogies, and reading comprehension |
| Critical Reasoning | Argument analysis, assumptions, strengthening/weakening, and parallel reasoning |
| Analytical Logic & Puzzles | Seating, grid puzzles, syllogisms, ciphers, and series |
| Psychometric Practice | Situational judgement and behavioural preferences for self-awareness |

Quick practice draws only from the five aptitude areas. Psychometric practice is kept separate because preference questions are not scored.

## Adding questions

Question banks live in `src/data/`:

| File | Contents |
| --- | --- |
| `questions.json` | Original numerical bank |
| `abstract-questions.json` | Original abstract and non-verbal bank |
| `quant-questions.json` | Additional numerical reasoning bank |
| `verbal-questions.json` | Language and verbal ability bank |
| `critical-questions.json` | Critical reasoning bank |
| `logic-questions.json` | Analytical logic and puzzles bank |
| `psychometric-questions.json` | Situational judgement and preference exercises |

All banks use the same object shape. Append a new object to the relevant array:

```json
{
  "id": "num-percent-02",
  "category": "Numerical Reasoning",
  "topic": "Percentages",
  "difficulty": "Medium",
  "question": "A price rises from $40 to $46. What is the percentage increase?",
  "options": ["12%", "13%", "15%", "18%"],
  "correctIndex": 2,
  "explanation": "The increase is $6. 6 / 40 = 0.15, or 15%.",
  "hint": "Divide the change by the original price.",
  "tags": ["percentages"],
  "estimatedTimeSeconds": 45,
  "paperAllowed": true,
  "calculatorAllowed": false
}
```

Rules:

- `id` must be unique. It is the key used for saved progress, so never change an existing id.
- `category` must be one of: `Numerical Reasoning`, `Abstract / Non-verbal Reasoning`, `Language & Verbal Ability`, `Critical Reasoning`, `Analytical Logic & Puzzles`, `Psychometric Practice`.
- `difficulty` must be `Easy`, `Medium`, or `Hard`.
- `paperAllowed` and `calculatorAllowed` are booleans.
- `estimatedTimeSeconds` is shown as a rough target, not enforced.
- Reading-comprehension questions may add a `passage` string. Keep the same passage on each question that refers to it.
- Ordinary questions have exactly four unique options and a `correctIndex` from `0` to `3`.

### Psychometric questions

Psychometric items add a `kind` field and must follow one of two shapes:

- `"kind": "sj"` — situational judgement. Four unique options, a valid `correctIndex`, and four `optionFeedback` strings, one per option. The answer is the most effective response, not a personality verdict.
- `"kind": "preference"` — behavioural preference. Exactly the five-point scale `["Strongly disagree", "Disagree", "Neutral", "Agree", "Strongly agree"]`, `"correctIndex": -1`, and five `optionFeedback` strings. Preference answers are reflections and are excluded from scoring and per-question stats.

Psychometric content is self-awareness practice only. It is not a diagnosis and does not reproduce or score OPQ32 or any proprietary assessment.

The JSON is bundled at build time. The dev server reloads when it changes.

## Adaptive practice

Selection is weighted random sampling without replacement, so a question never repeats within one session:

| Situation | Weight |
| --- | --- |
| Never attempted | 4 |
| Last answer was wrong | 3 |
| Last answer was right | 1.5 |
| Three or more correct in a row | 0.5 |
| Not seen for 30+ days | weight x 1.5 |

Filters (category, topic, difficulty, paper, calculator, show mode: all / unseen only / got wrong) are applied first. The weighting lives in `weightFor` in [`src/lib/questions.ts`](src/lib/questions.ts) if you want to tune it.

### Unseen-only practice

Quick practice draws only from **unseen core questions** - questions that have never been attempted, excluding Psychometric Practice. Custom practice defaults to **Show: Unseen only** when unseen questions are available and can be switched to **All** or **Got wrong** to review. Behavioural-preference items are unscored and appear under **All**.

Once every core question has been attempted, the Quick practice card reports **All done** instead of drawing repeats. Home and the category cards count unseen questions, and the count drops as questions are answered.

## Saved data

- `apt.stats.v1` - per-question attempts, accuracy, streak, and last result. Preference questions are not recorded here.
- `apt.session.v1` - the in-progress session, so a refresh does not lose your place.
- `apt.history.v1` - the last 20 completed sessions, including reflection counts for psychometric sessions.

Existing ids and storage keys are unchanged, so progress saved before the syllabus update continues to work. Clearing site data for the app resets all progress.
