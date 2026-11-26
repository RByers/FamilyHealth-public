---
name: treatment-discovery
description: Explore, generate, filter and prioritise candidate treatments and N-of-1 self-experiments for a family member's symptoms or conditions, as preparation for clinician discussions or structured trials. Decomposes broad symptoms into specific mechanistic sub-problems and relief clues, searches across drug and non-drug modalities (bridging to mechanistically matched conditions when direct studies are absent), checks every candidate against the person's medications, pharmacogenomics, comorbidities and adherence limits, runs an adversarial safety and evidence critique, and writes synthesis pages in research/treatments/. Use when asked for treatment or experiment ideas, what else could help a symptom, or to run a broad treatment exploration.
---

The output is a ranked set of candidate interventions (self-experiment designs for
the family to consider, and specific questions to take to clinicians), with the
reasoning, evidence limits and person-specific safety checks visible. It is never
an instruction to start, stop or change a prescribed medicine or dose.

## 1. Start from the whole record

Read what `AGENTS.md` ("Research protocol") lists (`summary.md`, `goals.md`,
`research/queue.md`, `research/watchlist.md`, `research/hypotheses/`,
`research/treatments/`, and earlier `research/log/` and `knowledge/` notes), then
the underlying records: `conditions/`, `symptoms/`, `medications/`, `therapies/`,
`experiments/`, `visits/`, recent `journal/` entries, and relevant `data/` files.

Before searching for **new** things to add:

- **Audit potential offending or confounding factors already present**: side
  effects, drug-drug interactions (`drug-info` skill), withdrawal or rebound,
  sleep disruption, nutritional deficiencies in `data/labs/`, or habits that
  aggravate the symptom. Asking a prescriber whether an existing drug contributes
  often beats adding another.
- **Map what was already tried and why it stopped**: past `medications/` and
  `therapies/` show both response clues (what gave even brief relief) and
  adherence barriers (why something wasn't sustainable).

## 2. Decompose into tractable sub-problems

Broad labels ("chronic pain", "fatigue", "insomnia") hide distinct
mechanisms that respond to different interventions, and searching the broad label
returns vague results. Break the symptom picture into concrete sub-loops using
the person's own words and data:

- **Time-of-day and trigger loops**: e.g. night-time vs. daytime symptoms,
  activity, workload, meals, weather.
- **Distinct tissue or neural mechanisms**: e.g. inflammation, muscle tension,
  nerve compression, neuropathic pain, central sensitisation.
- **Empirical relief clues**: anything that reliably shifts the symptom, even for
  five minutes (rest, a change of routine, a
  missed dose) narrows the mechanism and suggests longer-acting analogues.

Link each sub-problem to a causal page in `research/hypotheses/` (creating or
updating those pages with `health-hypotheses` if needed).

## 3. Divergent search with controlled adjacent-indication bridging

Standard PICO searches evaluate a single named intervention; discovery has to
cast a wider net first without letting clinic marketing pass as science.

- **Sweep across modalities**, not pills alone: `program`, `physical`,
  `support`, `device`, `psychological`, `lifestyle`, `supplement`, `medication`, and `procedure`.
- **Bridge to mechanistically matched populations when direct trials are absent.**
  Rare or overlapping presentations, and under-studied groups, often have no
  direct RCTs. Don't stop
  at "no trials exist", and don't cite uncontrolled series as proof: search
  guidelines, systematic reviews and RCTs in the closest **mechanistically
  matched** condition (a related condition with the same mechanism), and
  explicitly downgrade GRADE certainty for **indirectness**.
- **Read full texts and trial records**, using the `health-research` skill:
  - Run `lit.py fulltext PMC...|PMID` whenever open access exists (use
    `--section results` or `--section methods` on long papers) to check responder
    subgroups, exact protocols/doses, eligibility exclusions, and adverse-event
    tables that abstracts omit.
  - Run `lit.py trials` with `--age`, `--status`, `--phase`, `--country` and
    `--has-results`, and `lit.py trial NCT...` to check registered outcomes and
    trials the person could join.
  - Verify every citation with `lit.py verify`. Never cite from memory.

## 4. Filter every candidate for fit and safety

Score every candidate against this person's specific profile (written up under
`## Fit and safety` on each `research/treatments/` page):

- **Medication and supplement interactions** (`drug.py`): label contraindications,
  CYP inhibition/induction, additive effects, organ toxicity,
  or blocking a drug the person may need in an emergency.
- **Pharmacogenomics and phenoconversion** (`pgx.py` + `medications/`): both
  germline metaboliser variants and enzyme blockade caused by current drugs (for
  example strong CYP2D6 or CYP2C19 inhibition turning a normal/intermediate
  metaboliser into a functional poor metaboliser).
- **Comorbidities and physiology**: other conditions a candidate could worsen, allergies, gastrointestinal tolerance, and baseline labs.
- **Practical fit**: daily adherence burden, the family's values, cost, local
  availability and eligibility for programs and referrals.

## 5. Multi-agent adversarial workflow (for deep explorations)

On open-ended explorations, split generation from critique so one agent doesn't
fall in love with its own idea. Follow `SECURITY.md` rule 8: pass subagents only
a de-identified clinical profile (never names, dates of birth or identifying
combinations), forbid executing downloaded code, and re-verify key citations and
genotype calls in the coordinator.

1. **Mechanism scouts** (parallel, one per sub-problem or modality group): propose
   candidates with verified PMIDs/NCTs, mechanism link, and full-text notes.
2. **Safety & pharmacology challenger**: runs `drug.py` and `pgx.py` against the
   person's full `medications/` and `therapies/` list, checks comorbidities and
   labs, and flags hidden risks or polypharmacy traps.
3. **Methodology & evidence skeptic**: checks sample sizes, blinding, regression
   to the mean, conflicts of interest, registered vs. published outcomes
   (`lit.py trial`), and forward critiques/replications (`lit.py cited-by`).
   Holds popular off-label or social-media treatments to the same standard as
   mundane ones.
4. **Coordinator / experiment designer**: merges surviving options, records
   rejected ones as `ruled-out` so future sessions don't repeat the work, and
   designs concrete next steps.

## 6. Design self-experiments vs. clinician questions

Separate candidates by `route`:

- **`self-experiment` (or `either` after a safety check)**: design it as the
  `health-hypotheses` skill's "Self-experiments" section says (safety first, one
  change at a time, baseline and outcome chosen in advance, result recorded either
  way). For an intervention that acts and washes out within hours or days
  (something used some days and not others), prefer a short on-off-on (ABAB) design over a single before-and-after.
  Propose the design in `research/inbox.md`; create the `experiments/*.md` file
  once the family decides to run it.
- **`clinician`**: write specific questions under `## Questions for clinicians`
  (expected benefit for this presentation, interaction and monitoring plan,
  referral eligibility, stopping criteria).

## 7. Record the outputs

Follow `AGENTS.md`:

1. Write a permanent `research/log/YYYY-MM-DD-short-title.md` entry covering the
   sub-problem map, queries run (including null searches), candidates weighed,
   and rejected leads.
2. Create or update one page per candidate in `people/<Name>/research/treatments/`
   (`docs/people/research/treatments.md`), setting `targets` to the symptoms,
   conditions and `research/hypotheses/` pages it addresses, and marking
   unsupported or unsafe candidates `ruled-out` rather than deleting them.
3. Put person-independent treatment or drug reviews in `knowledge/`.
4. Move trials or criteria awaiting future publication to `research/watchlist.md`,
   update `research/queue.md`, and summarise the top actionable options and
   questions in `research/inbox.md`.
