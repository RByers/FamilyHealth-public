---
applies_to: people/*/data/documents/*
filename: any
---
Documents the `people/*/data/documents/` directory, the archive of original documents about the person as they were received: lab and imaging reports, clinicians' letters, assessment reports, discharge summaries, the family's own notes.

Nothing is looked up here first. [`data/documents.csv`](documents-index.md) lists what the archive holds, and the record files hold what the documents say. Open an original to confirm a quotation or a number, or to look for something the records left out. Importing: the `records-import` skill (`.agents/skills/records-import/`).

- **A file of 5 MB or less is committed to git** as received, identifying details and all: the repository is private and GitHub is its offsite backup (SECURITY.md, rule 15). **A larger file goes on the protected drive**, as a symlink here with its checksum in `SHA256SUMS` ([DATA.md](../../../DATA.md)).
- **Name a file `YYYY-MM-DD-short-title.ext`**, with the date printed on the document. A bundle of several records (a chart copy) is kept whole as one file, dated when it was issued.
- **Never change an original**: no cropping, re-compression, splitting or renaming after it is indexed.
- **A transcript is `<file name>.txt` beside the original** (`2025-07-14-specialist-letter.pdf.txt`), always committed to git. A transcript is a reading aid, never a source: cite the original.
  - **Every file on the protected drive has one, covering all its pages**: it is the only copy of the content that GitHub holds. `tools/fh.py check` requires it, except for a file indexed only as `image`.
  - A file in git has one when it is a scan or photo with narrative text and no usable text layer, so that searches reach it. A PDF with a text layer gives the same with `pdftotext`.
  - First line: who or what made it, when, and from what (`Transcribed by <model> from the page images, 2026-11-24`, or `Text layer extracted with pdftotext -layout, 2026-11-24`).
  - An audio or video recording's transcript is its speech transcript, with no page markers; its first line says what made it (a machine transcript, a person) and how reliable its speaker labels are. Cite it as the transcript, without page numbers.
  - `--- page N ---` before each page. Text as printed, tables as aligned columns. `[illegible]` for what can't be read, `[?word]` for an uncertain reading, `[handwritten: ...]` around handwriting, `[not transcribed: fax cover]` for a page with nothing worth reading.
- **A document is never the only place its content lives.** What matters in it is written into the records, each fact citing the document and page:
  - a note in `visits/` for the appointment, procedure, study or assessment it reports, linking to the document ([../visits.md](../visits.md)). A report that is only a table of results needs none: its numbers and its index row are enough
  - its numbers in the matching data file, such as [labs/](labs.md), [assessments.csv](assessments.md) or [immunizations.csv](immunizations.md). A row there doesn't link to its document: the index row with the same date does
  - a dated `## History` bullet in each condition, symptom and medication it says something new about, ending with a link to the document and its page
- **What isn't worth a record is still archived**, with one index row saying so (`records` empty). What to extract and what to leave: the skill's `importer.md`.
- These are records: relay what the document says, in its wording, and say who said it (the clinician, a test, the person, a parent). What it doesn't settle, or where it differs from the records, goes in the person's `research/inbox.md`.
