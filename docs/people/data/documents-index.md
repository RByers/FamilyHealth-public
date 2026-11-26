---
applies_to: people/*/data/documents.csv
columns: [date, file, pages, kind, source, summary, records, notes]
required_columns: [date, file, kind, summary]
date_columns: [date]
column_values:
  kind: [lab, imaging, pathology, procedure, consult, clinic-note, discharge, assessment, prescription, immunization, family-notes, recording, image, admin, other]
---
Documents the `people/*/data/documents.csv` file, the index of the originals in [documents/](documents.md): one row per record, saying what it is, what it found and where its content was written.

Use it to find a document (`grep imaging`, `grep 2025-11`, `grep -i ferritin`), to see whether one is already imported, and to get from a data row to its source: a lab result's document is the `lab` row with the same date.

- `date`: the date the record is about, `YYYY-MM-DD`: when the sample was taken, the study done or the patient seen. Failing that, the date printed on it
- `file`: the file's name in `data/documents/`
- `pages`: the record's pages in the file, `3` or `3-5`. Empty when the file is one record. A bundle has one row per record worth indexing; its cover sheets, forms and repeated copies get no row
- `kind`: one of
  - `lab`: results of tests on a sample
  - `imaging`: a radiologist's report (X-ray, ultrasound, CT, MRI)
  - `pathology`: a biopsy, cytology or tissue report
  - `procedure`: an operative, endoscopy or other procedure report
  - `consult`: a specialist's letter or consultation note
  - `clinic-note`: a note or chart entry from a visit
  - `discharge`: a hospital or emergency discharge summary
  - `assessment`: a formal assessment or functional test (psychological, hearing, vision, sleep study, cardiac monitor)
  - `prescription`: a prescription or pharmacy record
  - `immunization`: a vaccine record
  - `family-notes`: the family's own written notes
  - `recording`: an audio or video recording of an appointment, made by the family
  - `image`: a picture with no report in it (an X-ray image, a photo)
  - `admin`: referrals, requisitions, forms, receipts
  - `other`
- `source`: who issued it, the same way every time: `LifeLabs`, or `Dr. Jane Smith, Example Imaging Clinic`
- `summary`: one line: what it is and its main result, in the document's words where they are short (`Chest X-ray: lungs clear`). Name the tests or the body part, so a search finds it
- `records`: where its content was written, as paths from the person's folder separated by `; ` (`visits/2026-02-05-chest-xray.md; data/labs/`). A folder stands for many files in it. Empty when the document is archived only
- `notes`: anything else, briefly: `archived only: appointment reminder`, `scan, transcript beside it`, `better copy of <file>`, `amends <file>`, `name not printed; Alex confirmed it is theirs`

Rows are sorted by date, then file and page. `tools/fh.py check` verifies that every file in `data/documents/` (transcripts aside) has a row, and that each row's `file` and `records` exist.
