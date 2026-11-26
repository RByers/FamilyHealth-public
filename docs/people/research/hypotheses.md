---
applies_to: people/*/research/hypotheses/*.md
fields:
  name: string
  status: [open, supported, weakened, ruled-out, promoted]
  explains?: links
sections: [Evidence for, Evidence against, Next steps]
---
Documents the `people/*/research/hypotheses/` directory, which holds one page per candidate explanation an agent is exploring.

A hypothesis can be a possible condition, an underlying mechanism, a medication side effect, an interaction, a deficiency, or anything else that might explain a symptom or test result. Candidate treatments and experiment ideas belong in `research/treatments/` ([treatments.md](treatments.md)), which link back to the hypotheses they target. Each page is the current synthesis, rewritten as evidence changes; the evidence itself is in the log entries it links to.

- `status`: `open` (not yet assessed), `supported` or `weakened` (by the evidence so far), `ruled-out` (keep the page and say why, so it isn't explored again), or `promoted` (the family added it to `conditions/`; link there).
- `explains`: links to the symptoms it would account for.
- `## Evidence for` and `## Evidence against`: each point links a log entry, a record file or a source. Note the symptoms it fails to explain.
- `## Next steps`: what would confirm or exclude it: tests, questions, experiments.
- `## Questions for clinicians` (optional): copied into the generated summary, depending on `status` ([../summary.md](../summary.md)).

These pages are for exploration and may be speculative. Conditions the family takes seriously are in `conditions/`.
