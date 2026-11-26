---
applies_to: people/*/therapies/*.md
fields:
  name: string
  status: [active, occasional, planned, paused, stopped, unknown]
  kind?: [physical, device, support, psychological, program, procedure, lifestyle]
  schedule?: string
  purpose?: string
  practitioner?: string
  treats?: links
---
Documents the `people/*/therapies/` directory, which tracks each non-drug treatment, device or support, rehabilitation or clinic program, procedure or self-care practice the person uses or has tried, one per file, including ones no longer used.

Medicines, supplements and injected biologics belong in `medications/` ([medications.md](medications.md)). Structured trials with a baseline and a pre-chosen outcome measure belong in `experiments/` ([experiments.md](experiments.md)), and candidate treatments an agent is exploring belong in `research/treatments/` ([research/treatments.md](research/treatments.md)).

- `name`: clear one-line name of the therapy, device, support or program.
- `status`: `planned` marks a program or therapy the person is enrolled in or on a waitlist for; `unknown` marks a file whose current status still needs to be filled in.
- `kind`: broad category (`physical`, `device`, `support`, `psychological`, `program`, `procedure` or `lifestyle`).
- `schedule`: how often or when it is used.
- `purpose`: why it is used, in a few words.
- `practitioner`: clinician, therapist or clinic delivering or overseeing it, when applicable.
- `treats`: links to the conditions or symptoms it is used for.

Notes follow as bullets (what is done, what helps or makes things worse, practical limits), then optional `## Questions for clinicians` and `## History` sections. Record starts, stops and changes as dated bullets in `## History`, and keep `status` and `schedule` current.
