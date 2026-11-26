---
applies_to: people/*/journal/*.md
filename: date-slug
fields:
  name: string
  reported_by?: string
  symptoms?: links
---
Documents the `people/*/journal/` directory, a health journal: the family's day-to-day account of how the person was doing, one file per day (or per notable event).

Files are named `YYYY-MM-DD-short-title.md` with the date the entry is about, such as `2026-11-17-migraine-at-work.md`. `name` is a one-line summary of the day. `reported_by` says who gave the account (`parent`, `Sam`). `symptoms` links the symptom files the entry is about, such as `[symptoms/headaches.md]`.

The body is the account itself, in the reporter's own words, as bullets or short paragraphs. Include times where known (`by 10:00 the headache had...`), what they were doing, what happened and how it ended, and what it stopped them doing (work, school, activities). Don't add interpretation: it is a record, and an agent's thoughts on a pattern go in `research/`.

Add to an entry later the same day if more happens; correct a mistake in place, but record anything learned afterwards as a `## History` bullet. When episodes become frequent enough to count, put the counts in a CSV under `data/` as well.

Journal entries appear in `timeline.md` and the five most recent in `summary.md`. When the journal shows a lasting change in a symptom (it is getting worse, a new kind of episode), also add a History bullet to that symptom's file.
