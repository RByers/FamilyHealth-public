---
applies_to: people/*/data/immunizations.csv
columns: [date, vaccine, protects_against, notes]
required_columns: [date, vaccine, protects_against]
date_columns: [date]
---
Documents the `people/*/data/immunizations.csv` file, which lists the vaccine doses the person has had, one dose per row, oldest first. A dose reported by more than one source (a clinic's record and the person's own notes) is one row, with both sources in `notes`.

- `date`: when the dose was given, `YYYY-MM-DD`
- `vaccine`: the vaccine as the source names it, in its wording: a brand (`Boostrix`), an abbreviation (`dTaP`) or a description (`pneumococcal conjugate vaccine`). Search on `protects_against`, not this.
- `protects_against`: the diseases the vaccine is authorized to prevent, separated by `; `, in the words of the list below, so that every dose against one disease can be found however the source named the vaccine. If the source doesn't say which product it was and its name doesn't settle the diseases (`Tetanus` could have been Td or Tdap), give only what the name says.
- `notes`: where the dose came from, in parentheses as elsewhere (`(Dr. Smith's record, 2026-11-17)`), and anything else the source says: the product, the clinic, a reaction

Disease names: `diphtheria`, `tetanus`, `pertussis`, `polio`, `Hib` (Haemophilus influenzae type b), `hepatitis A`, `hepatitis B`, `measles`, `mumps`, `rubella`, `varicella`, `rotavirus`, `pneumococcal disease`, `meningococcal A`, `meningococcal C`, `meningococcal W`, `meningococcal Y`, `meningococcal B`, `HPV`, `influenza`, `COVID-19`, `shingles`, `RSV`. Add a name here when a new vaccine needs one.
