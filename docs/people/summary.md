---
applies_to: people/*/summary.md
generated: true
---
Documents the `people/*/summary.md` file, a generated one-page summary for quick lookup, such as during a doctor visit.

Written by `python3 tools/fh.py build`; never edit it. It lists basic information, goals, conditions by status, current medications with doses, non-drug therapies and supports, symptoms by priority, running and planned experiments, the lab markers whose latest result is outside the lab's ranges, the illnesses whose cause was identified (`data/infections.csv`), the last five visits, the last five journal entries, and the `## Questions for clinicians` sections found in the person's conditions, symptoms, medications, therapies, experiments, research hypotheses and candidate treatments. Questions are copied in full except on files whose `status` is `weakened`, which get a single line linking them, or `ruled-out`, `resolved`, `stopped` or `abandoned`, which are left out.
