---
applies_to: people/*/data/surveys/*.csv
---
Documents the `people/*/data/surveys/` directory: the person's answers to the phone surveys defined in [surveys/](../surveys.md), one CSV file per survey (`pain.csv` for `surveys/pain.json`).

The phone app's server writes each answer as a row and commits it: columns `submitted` and `due` (ISO 8601 with UTC offset; `due` is the scheduled time answered, empty for an extra answer), then one column per question `id`, in the survey's order. The exact format: `~/projects/argusRemote/docs/surveys.md`, "The CSV". The columns depend on the survey, so the checker doesn't fix them. Never edit these files by hand.

The answers are the person's own reports, so they are records: quote them, don't reinterpret them, as for the journal.
