---
applies_to: people/*/research/treatments/*.md
fields:
  name: string
  status: [open, supported, weakened, ruled-out, trying, promoted]
  kind?: [medication, supplement, physical, device, support, psychological, program, procedure, lifestyle]
  route?: [clinician, self-experiment, either]
  targets?: links
sections: [Evidence for, Evidence against, Fit and safety, Next steps]
---
Documents the `people/*/research/treatments/` directory, which holds one page per candidate treatment, intervention or experiment idea an agent is exploring for the person.

Candidate explanations for symptoms or test results (conditions, mechanisms, side effects, deficiencies) belong in `research/hypotheses/` ([hypotheses.md](hypotheses.md)). Each treatment page is the current synthesis, rewritten as evidence or the person's situation changes; the underlying searches and appraisals live in the `research/log/` entries it links to, and general drug or treatment reviews not specific to one person live in `knowledge/` ([../../knowledge.md](../../knowledge.md)).

- `status`: `open` (not yet assessed), `supported` (plausible benefit and acceptable fit, worth raising with a clinician or testing), `weakened` (mixed, weak or negative evidence, or notable cautions), `ruled-out` (keep the page and say why, so it isn't explored again), `trying` (currently under trial in `experiments/`, `medications/` or `therapies/`; link there), or `promoted` (adopted into `medications/` or `therapies/`; link there).
- `kind`: modality (`medication`, `supplement`, `physical`, `device`, `support`, `psychological`, `program`, `procedure` or `lifestyle`).
- `route`: `clinician` when starting or changing it requires a prescriber, referral or clinical procedure; `self-experiment` when the family can safely test it on their own (`experiments/`); `either` when accessible at home yet worth checking with a clinician or pharmacist.
- `targets`: links to the `symptoms/`, `conditions/` or mechanistic `research/hypotheses/` pages this option aims to address.
- `## Evidence for` and `## Evidence against`: what studies show for the target problem (or mechanistically matched conditions, noting indirectness), with GRADE certainty words and links to `research/log/` entries or `knowledge/`.
- `## Fit and safety`: how the option interacts with this person's current `medications/` and `therapies/`, pharmacogenomics, comorbidities, adherence limits, and local availability or cost.
- `## Next steps`: how to decide on or test it (questions to settle first, or an experiment design with outcome measure, baseline, duration and stopping rule).
- `## Questions for clinicians` (optional): copied into the generated summary, depending on `status` ([../summary.md](../summary.md)).

Nothing here is advice to start, stop or change a treatment: see the research protocol in [AGENTS.md](../../../AGENTS.md).
