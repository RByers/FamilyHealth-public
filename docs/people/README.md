Documents the structure of each `people/<Name>/` folder, named with the person's first name.

Each file here documents the matching file or folder in every person's folder, and its frontmatter is the schema `tools/fh.py check` enforces (see [../README.md](../README.md)). All folders are optional: one appears when its first file does.

```
people/<Name>/                                             documented in
  info.md            basic information                     info.md
  goals.md           healthcare goals                      goals.md
  summary.md         generated one-page summary            summary.md
  timeline.md        generated list of all dated entries   timeline.md
  conditions/        diagnosed and suspected conditions    conditions.md
  symptoms/          symptoms under investigation          symptoms.md
  medications/       medications and supplements           medications.md
  therapies/         non-drug therapies and supports       therapies.md
  experiments/       treatment experiments                 experiments.md
  visits/            appointment notes                     visits.md
  journal/           day-to-day health journal             journal.md
  surveys/           questionnaires the phone asks         surveys.md
  data/              measurements and raw data             data/README.md
  research/          agent research: the working memory    research/README.md
```

Records (everything except `research/`, `summary.md` and `timeline.md`) hold what the family or a clinician has reported or measured. Agents don't add their own conclusions to them: see the research protocol in [AGENTS.md](../../AGENTS.md).
