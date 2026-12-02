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

## Adding questions

Numerical questions live in [`src/data/questions.json`](src/data/questions.json). Abstract and other non-numerical questions live in [`src/data/abstract-questions.json`](src/data/abstract-questions.json). Both files use the same object shape; append a new object to the relevant array:

```json
{
  "id": "num-percent-02",
  "category": "Numerical",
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
- `options` must contain exactly four strings.
- `correctIndex` is zero-based (`0` is the first option).
- `category` must be one of: `Numerical`, `Logical`, `Verbal`, `Data Interpretation`, `Critical Thinking`, `Business/Situational`.
- For `Numerical` questions, `topic` uses one of: `Percentages`, `Ratios`, `Number Series`, `Averages`, `Profit & Loss`, `Speed & Distance`, `Interest & Investments`.
- `difficulty` must be `Easy`, `Medium`, or `Hard`.
- `paperAllowed` and `calculatorAllowed` are booleans.
- `estimatedTimeSeconds` is shown as a rough target, not enforced.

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

Filters (category, topic, difficulty, paper, calculator, incorrect-only) are applied first. The weighting lives in `weightFor` in [`src/lib/questions.ts`](src/lib/questions.ts) if you want to tune it.

## Saved data

- `apt.stats.v1` - per-question attempts, accuracy, streak, and last result.
- `apt.session.v1` - the in-progress session, so a refresh does not lose your place.
- `apt.history.v1` - the last 20 completed sessions.

Clearing site data for the app resets all progress.
