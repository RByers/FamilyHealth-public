---
applies_to: people/*/symptoms/*.md
fields:
  name: string
  status: [active, resolved]
  priority?: int
  conditions?: links
---
Documents the `people/*/symptoms/` directory, which tracks each of the person's symptoms under investigation, one per file.

`priority` is a number, 0 being the most urgent. `conditions` links conditions known to cause the symptom.

Notes follow as bullets: what it is like, how often, what makes it better or worse. Record changes over time (onset, frequency changes, resolution) in a `## History` section instead of overwriting the description. Frequent measurements, such as episodes per day, belong in a CSV under `data/`.
