---
applies_to: people/*/data/labs/*.csv
columns: [date, value, unit, ranges, lab, test, notes]
required_columns: [date, value, lab, test]
date_columns: [date]
---
Documents the `people/*/data/labs/` directory, which holds the person's laboratory test results (blood, urine, saliva and so on): one CSV file per marker, one result per row, whichever lab measured it. The generated [summary.md](labs-summary.md) beside them shows each marker's latest result against the lab's ranges.

**One file per marker**, named for the analyte in kebab case: `ferritin.csv`, `apolipoprotein-b.csv`, `tsh.csv`. Blood is the default sample: a test on any other sample starts with the sample type (`urine-albumin.csv`, `urine-glucose.csv`, `saliva-cortisol.csv`), because the same analyte in another sample is a different marker with different ranges. A result from a new lab goes in the existing file for the same analyte, whatever the lab calls it, so its history stays in one place; check the folder's file names before creating a new one. Ratios and values a lab calculates (`ldl-hdl-ratio.csv`, `egfr.csv`) are markers too when the lab reports them. Measurements that aren't lab tests on a sample (BMI, blood pressure, step counts) don't belong here.

Columns:

- `date`: when the sample was taken, `YYYY-MM-DD`
- `value`: the result as reported, without the unit. Usually a number; `<0.5` or `negative` are kept as printed
- `unit`: as reported, such as `mg/dL`. Empty for a ratio the lab gives without one
- `ranges`: the ranges the lab printed, best first, separated by `; `. Each is a lowercase label and a range: `label low-high`, `label <high` or `label >low`, bounds inclusive. A lab with tiers: `optimal 85-95; good 70-105; fair 70-105`. A lab with one reference range: `reference 3.5-5`. Empty when the lab printed none. The last range is the widest: a value outside it is out of range
- `lab`: the lab or service, spelled the same way every time (`SiPhox`, `LifeLabs`)
- `test`: the lab's own name for the test, exactly as printed (`Apolipoprotein B (APOB)`)
- `notes`: anything else, such as `non-fasting` or that the lab flagged the sample

Rows are sorted by date. A file may hold several rows for the same date and lab: repeat measurements of one sample (or a second panel run on the same day) are kept, because their spread shows how reliable the assay is. Say in `notes` what distinguishes them (`SiPhox panel: Metabolic Test`). `tools/fh.py check` verifies that `ranges` can be read.

Importing: the `labs-import` skill (`.agents/skills/labs-import/`) reads SiPhox CSV exports and says how to enter results from other labs. A report that comes as a document is also kept in [documents/](documents.md).
