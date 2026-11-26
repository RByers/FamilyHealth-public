---
name: health-hypotheses
description: Generate and weigh candidate explanations for a family member's symptoms or test results, and plan how to tell them apart, as preparation for a conversation with their doctor. Works from the person's recorded symptoms, conditions, medications and data to a ranked differential with the evidence for and against each, the test or observation that would discriminate, and questions to ask; also covers designing a small self-experiment. Use when asked what could be causing something, whether a suspected condition fits, what to raise at an appointment, to write or review a person's research/hypotheses pages, or to plan a trial of a treatment or lifestyle change.
---

The product is a short list of possibilities a clinician can act on, with the
reasoning visible. It is never a diagnosis. The doctor has the examination, the
history-taking skill and the tests that this process lacks; the aim is to make
the appointment more productive.

## Start from the record

Read what the research protocol in `AGENTS.md` lists (the person's `summary.md`,
`goals.md`, `research/queue.md`, the `research/hypotheses/` and
`research/treatments/` pages, and earlier `research/log/` entries on the topic),
then the records themselves: symptoms with priorities, conditions with their
status and confidence, current and past medications and non-drug therapies with
dates, visits, experiments, and any data (`docs/people/README.md` explains each
part). Write down the observations to be explained as plain facts with dates,
separate from anyone's interpretation of them ("headache on waking three times in March,
each after a late night", not "migraine attacks").

List what the record lacks and a clinician would want (onset and time course,
triggers and relievers, what was tried, family history, what changed around the
time it started) as questions for the family in `research/inbox.md`, or ask
directly if someone is there.

## Build the differential before researching it

Write three to six candidate explanations **before** searching, then research
each. Searching first produces a list anchored on whatever the first results
mentioned. Draw candidates from different kinds of cause, and always include:

- the common, mundane explanations (sleep, nutrition and hydration, iron, thyroid,
  infection, deconditioning, stress);
- **medication and supplement effects**: side effects, interactions, withdrawal,
  and timing against dose changes. With several medicines this is often the most
  likely and most fixable explanation. Check each drug's label for the symptom
  (`drug-info` skill);
- a known diagnosis presenting in a new way, or two known conditions interacting;
- the specific condition the person or family suspects;
- the serious possibilities that must not be missed even if unlikely.

One explanation for everything is attractive and often wrong: several ordinary
causes together are more common than one rare unifying one. Note both options.

## Weigh each candidate

For each, using the `health-research` skill for the evidence:

- **For**: which observations it explains, and how specifically. A feature that
  most conditions on the list would also produce is weak support.
- **Against**: what it predicts that is absent, and what it fails to explain. Look
  for this as hard as for support.
- **Base rate**: how common it is in someone of this age and sex. Rare things are
  rare; say roughly how rare.
- **Formal criteria**, where they exist (for example the ICHD-3 criteria for
  migraine, or DSM-5 for psychiatric conditions): which
  items are met, not met, or unknown from the record. Don't score criteria that
  need an examination.
- **What would distinguish it**: the test, measurement, examination finding or
  observation whose result differs between this candidate and its rivals. A test
  that would come back the same either way is not worth asking for.
- **If true, what changes?** Treatment, monitoring, things to avoid. A hypothesis
  that would change nothing is low priority however interesting.

Then rank, with rough words (likely, plausible, unlikely but important to
exclude) rather than invented percentages.

## Challenge it

Before writing up, argue the other side deliberately:

- What is the strongest case that the top candidate is wrong?
- What single observation would overturn the ranking, and has anyone looked?
- Has the family's preferred hypothesis been held to the same standard as the
  others? State plainly when the evidence for it is weak. Agreeing with a
  hypothesis because the person holds it is the failure this skill exists to
  prevent.
- Recall the established facts about a claim first, then judge the claim against
  them, rather than reasoning forward from how it was phrased.
- Is anything here outside what can responsibly be assessed from records? Say so.

**Urgency overrides the process.** Symptoms that may need prompt care (chest
pain, collapse, new neurological deficits,
thoughts of self-harm, signs of a serious drug reaction) are flagged at the top with "raise this with a doctor now", not
ranked in a list.

## Genetics

Use `genome-disease-screen` and `snp-lookup` only where a candidate has an
established genetic cause, and read their limits: consumer genotype data can
supply a lead to confirm, never a negative. Family history is usually stronger
evidence than an array.

## Record it

One page per candidate cause or mechanism in `people/<Name>/research/hypotheses/`
(format and required sections in `docs/people/research/hypotheses.md`): status,
the symptoms it would explain, evidence for and against with links to log entries
and sources, next steps (what would distinguish it), and questions for
clinicians. Candidate treatments and experiment ideas get their own pages in
`people/<Name>/research/treatments/` (`docs/people/research/treatments.md`),
linking via `targets` to the hypotheses or symptoms they address and checking fit
and safety for this person. Update the existing page rather than adding a second;
mark a candidate `ruled-out` and say why instead of deleting it, so it is not
explored again. The investigation itself goes in a `research/log/` entry, and a
suggestion to add or change a condition goes in `research/inbox.md`: conditions
are records, and only the family changes them.

For the appointment, offer a one-page summary: the main concerns in the person's
own priority order, the timeline, current medicines, the two or three leading
possibilities with the reason for each, and specific questions ("would a blood
test help distinguish X from Y?"). Questions get better answers than conclusions.

## Self-experiments

For trying a change (a supplement, sleep timing, a diet change, an activity
plan). Experiments are records of what the family actually does
(`docs/people/experiments.md`), so propose a design in `research/inbox.md` and
write the experiment file when they decide to run it:

- **Check safety first**: interactions with current medicines (`drug-info`), and
  whether it touches anything prescribed. Changing, pausing or adding to a
  prescribed medicine is the prescriber's decision, not an experiment.
- One change at a time, decided in advance: what is changed, the dose and
  timing, for how long, and when it stops.
- Choose the outcome measure and how it is recorded **before** starting (a daily
  0-10 rating, a count of episodes, a home measurement), and record a baseline
  period first.
- Expect regression to the mean: people start things when symptoms are at their
  worst, and symptoms then improve on their own. Fluctuating conditions and
  placebo effects make a single before-and-after comparison weak. Stopping and
  restarting, to see whether the effect goes and returns, is much stronger.
- Write down the result either way, including "no clear effect".
