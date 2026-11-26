---
applies_to: people/*/data/assessments.csv
columns: [date, instrument, measure, score, score_type, percentile, range, notes]
required_columns: [date, instrument, measure]
date_columns: [date]
---
Documents the `people/*/data/assessments.csv` file, which holds the person's scores on standardized psychological, cognitive and academic tests, one score per row.

- `date`: when the test was given, `YYYY-MM-DD`
- `instrument`: the test, by its usual abbreviation, spelled the same way every time (`MoCA`, `SF-36`, `6MWT`)
- `measure`: the index, composite or subtest, as the report names it. When the report describes a task without naming the subtest, use its description and don't guess the name
- `score`: the score as printed. Empty when the report gives only a percentile
- `score_type`: the kind of score, from the report's column heading: `composite`, `index` and `standard` scores are on a scale where 100 is the average, `scaled` subtest scores on one where 10 is
- `percentile`: the percentile rank as printed
- `range`: the report's own descriptive label (`Average`, `Low Average`), exactly as printed, even where it looks inconsistent with the percentile. Empty when the report gives none
- `notes`: anything else: a raw count, an observation the report attaches to the score, or that the row comes from the report's text and has no row in its score table

Append new rows at the end. Questionnaire results that a report gives without numbers (which scales were elevated, and by whose rating) go in the visit note, which also says who gave the tests and what was concluded from them ([../visits.md](../visits.md)).
