---
applies_to: people/*/conditions/*.md
fields:
  name: string
  status: [diagnosed, suspected, resolved, ruled-out]
  confidence?: [low, medium, high]
  diagnosed_by?: string
  symptoms?: links
---
Documents the `people/*/conditions/` directory, which tracks each condition the person has or may have, one per file.

`status` says who stands behind it, and `confidence` how sure we are that the person really has it:

- `diagnosed`: a clinician has made the diagnosis. Give `diagnosed_by` when known. A hesitant diagnosis is still `diagnosed`, with `confidence: medium` or `low`.
- `suspected`: the family or a clinician considers it a serious possibility, but no clinician has diagnosed it.
- `resolved`: was diagnosed and no longer applies.
- `ruled-out`: was considered and excluded. Keep the file and say why, so it isn't explored again.

Only the family decides what is listed here and with what status and confidence. Candidates an agent comes up with go in `research/hypotheses/` ([research/hypotheses.md](research/hypotheses.md)) and move here only when the family agrees they are worth tracking.

`symptoms` links the symptoms this condition would explain, such as `symptoms/fatigue.md`. Notes follow as bullets, then optional `## Questions for clinicians` and `## History` sections (record the diagnosis date in History).
