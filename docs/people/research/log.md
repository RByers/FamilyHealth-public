---
applies_to: people/*/research/log/*.md
filename: date-slug
fields:
  question: string
  about?: links
sections: [Findings, Sources]
---
Documents the `people/*/research/log/` directory, which holds one file per investigation.

Files are named `YYYY-MM-DD-short-title.md` with the date of the investigation. They are a permanent record: never edit an entry after it is committed. If later work corrects it, say so in the new entry and link back.

- `question`: what was investigated.
- `about`: links to the symptoms, conditions, medications, therapies, hypotheses or treatments involved.
- `## Method` (optional): what was searched or analysed, including searches that found nothing.
- `## Findings`: what was learned, each claim with its source. Include dead ends and what was ruled out.
- `## Sources`: links, with a note on quality (guideline, review, single study, forum post).
- `## Follow-ups` (optional): new questions, also added to the queue.
