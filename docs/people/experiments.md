---
applies_to: people/*/experiments/*.md
fields:
  name: string
  status: [planned, running, completed, abandoned]
  start?: date
  end?: date
  tests?: links
sections: [Design, Result]
---
Documents the `people/*/experiments/` directory, which tracks each casual experiment the person has tried, one per file.

`tests` links what the experiment is about: a hypothesis (`research/hypotheses/`), candidate treatment (`research/treatments/`), condition, symptom, medication or therapy.

- `## Design`: the single thing being changed, the baseline it is compared against, the outcome being measured and where it is recorded (usually a CSV under `data/`), and the planned duration. Change one thing at a time, and note anything else that changed during the experiment.
- `## Result`: what happened, or `Pending`.
