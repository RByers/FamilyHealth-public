---
applies_to: people/*/data/weight.csv
columns: [time, kg, app, method]
required_columns: [time, kg, app]
---
Documents the `people/*/data/weight.csv` file, the person's body weight readings from Health Connect (smart scale app, Fitbit and any other app that writes weight), one row per reading, oldest first.

It is generated from the raw Health Connect exports in [`data/health-connect/`](health-connect.md) by the `health-connect-import` skill (`.agents/skills/health-connect-import/`), which rewrites the whole file each time. Don't edit it by hand; a correction goes in a new export.

Every reading is kept, and readings from different apps are never combined or deduplicated: two apps can record the same weighing (a scale app syncing into Fitbit), or a manual entry can sit beside a scale reading, and which to trust is a judgment for research, not the record.

Columns:

- `time`: when the reading was taken, local time with its UTC offset (`2026-10-22T07:55:24-04:00`)
- `kg`: the weight in kilograms, rounded to 0.01
- `app`: the Android app that wrote the reading to Health Connect (`com.fitbit.FitbitMobile`), which says which scale or service it came from
- `method`: how Health Connect says it was recorded: `manual` (typed in), `automatic`, `active` or `unknown` (the app didn't say)

What the readings mean (trends, links to symptoms or medications) is research, not record: it goes in the person's `research/` folder.
