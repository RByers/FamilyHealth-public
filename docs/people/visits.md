---
applies_to: people/*/visits/*.md
filename: date-slug
fields:
  name: string
  practitioner?: string
  clinic?: string
---
Documents the `people/*/visits/` directory, which holds notes from each appointment with a healthcare practitioner, one per file.

Files are named `YYYY-MM-DD-short-title.md` with the date of the visit, such as `2026-10-23-annual-physical.md`. `name` is a short title.

Suggested sections: `## Discussed`, `## Outcomes` (diagnoses, prescriptions, referrals, tests ordered) and `## Follow-ups`. When a visit changes a medication or condition, update that file too, with a History bullet.

An assessment or a report received afterwards gets a visit note too, named with the date of the assessment. Say at the top which document it comes from and link to the copy in `data/documents/` ([data/documents.md](data/documents.md)); its scores go in the matching data file.
