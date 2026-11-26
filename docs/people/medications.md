---
applies_to: people/*/medications/*.md
fields:
  name: string
  status: [active, occasional, paused, stopped, unknown]
  otc?: bool
  purpose?: string
  dose?: string
  treats?: links
---
Documents the `people/*/medications/` directory, which tracks each of the person's medications and supplements, one per file, including ones no longer taken. Non-drug treatments, devices and programs belong in `therapies/` ([therapies.md](therapies.md)), and candidate medications an agent is evaluating belong in `research/treatments/` ([research/treatments.md](research/treatments.md)).

- `name`: product name and strength per unit.
- `status`: `unknown` marks a file that still needs its status filled in.
- `otc`: true if over-the-counter.
- `dose`: how much is currently taken and when.
- `treats`: links to the conditions or symptoms it is taken for.

Notes follow as bullets (effects, side effects, warnings). Record every start, stop, dose change and prescription (with its RX number) as a dated bullet in `## History`, and keep `dose` and `status` current.
