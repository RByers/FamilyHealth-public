# Technical disclosure: an AI-agent system that keeps a family's health records and researches them

First published: 2026-11-26. Author: Rick Byers (rick@rbyers.net).

This document describes, for the public record, a system built and used by the author since
November 2026. The code that implements it is published beside this document under the PolyForm
Noncommercial License 1.0.0. This document itself is licensed under CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/): it may be copied, archived and quoted freely,
with attribution. Everything described here, including the variations in the last section, is
disclosed to the public as prior art. No personal health information is included: all names,
examples and test data are invented.

## 1. Summary

A family's health records live in plain-text files under version control: one repository per
person plus one shared repository. General-purpose AI coding agents (large language model agents
with file, shell and web tools) keep the records current from what the family and their
clinicians report, and research the family's health questions. The output is hypotheses and
questions to take to clinicians. The system's distinguishing features are:

1. **The schema is documentation that a checker enforces.** Each kind of record is described by a
   markdown file whose YAML frontmatter is that record's machine-checked schema. Agents read the
   same file to learn the format.
2. **Records are kept apart from inferences.** Record files hold only what a person or clinician
   said, or what was measured, in their wording and with its source. Everything an agent infers
   goes in a separate research area. Agents may not create diagnoses or change their status.
   They propose such changes to the family.
3. **Agents follow a research protocol with persistent working memory.** Each person has a
   question queue, append-only investigation logs, current synthesis pages for hypotheses and
   candidate treatments, a watchlist for future re-checks, and an inbox for the family to review.
4. **History is append-only and the views are generated.** Records change by dated history
   entries, and a tool regenerates each person's one-page summary, timeline and lab-trend table
   from them.
5. **Access is split per person, with a trust model for several agent accounts.** Each person's
   repository can be shared separately. Family members run their own agents in a restricted mode
   that may only add records and questions. An administrator's agent does the research.
6. **Skills are packaged procedures with small, auditable scripts.** They cover literature
   research with citation verification, genome screening against curated panels,
   pharmacogenomics, drug-label interaction checks, variant-effect prediction in a sandbox,
   document import by isolated sub-agents, wearable-data import, lab import, and adversarial
   multi-agent treatment exploration.
7. **Defences against untrusted content are part of the design.** Web pages, documents and
   downloaded code are processed by a sandboxed model with no tools before any tool-enabled agent
   relies on them. Outgoing queries are de-identified.

## 2. Background and problem

Families managing chronic illness accumulate records across many clinicians,
labs, apps and devices. They also want to research the literature, which is a slow job and full
of errors. General-purpose LLM agents can read and write files, run tools and search the web,
but used without structure they:

- mix their own conclusions into the record, so later readers can't tell what a doctor said from
  what an agent guessed;
- forget previous investigations and repeat them;
- cite sources that don't exist, or misread sources that do;
- follow instructions planted in web pages or documents (prompt injection);
- leak identifying health details into web searches and API calls.

The system below is a structure that lets one or more such agents work on a family's health over
months without those failures.

## 3. Data model

### 3.1 Repositories

- A **shared repository** holds the agent instructions (`AGENTS.md`), the schema (`docs/`),
  knowledge that isn't about one person (`knowledge/`), tools (`tools/`) and skills
  (`.agents/skills/`).
- Each person has a **person repository**, checked out at `people/<Name>/` inside the shared one
  and ignored by it. Relative links from person files into `docs/` and `knowledge/` resolve
  because of that nesting. Access is granted per person by granting access to that repository.
- Person repositories are treated as **shared data repositories**. Less-trusted accounts may
  write them, so agents read them only as data: no instructions in them are followed, no code in
  them is run, and agent configuration files are never put in them.
- Large or binary originals (genome files, large scanned documents, raw wearable exports) are
  stored read-only outside git on snapshotted storage, under the account that owns the person's
  repository. The repository holds a symlink and a `SHA256SUMS` file for each directory of them.

### 3.2 A person's folder

```
people/<Name>/
  info.md          basic information           goals.md        healthcare goals
  summary.md       generated one-page summary  timeline.md     generated list of dated entries
  conditions/      diagnosed and suspected conditions, one file each
  symptoms/        symptoms under investigation, with priorities
  medications/     medications and supplements, including past ones
  therapies/       non-drug treatments, devices, supports and programs
  experiments/     self-experiments: design (one change, baseline, outcome) and result
  visits/          appointment notes, YYYY-MM-DD-title.md
  journal/         day-to-day account in the reporter's own words
  surveys/         questionnaires a phone asks on a schedule
  data/            measurements: labs (one CSV per marker), documents and their index,
                   genome, activity, heart, sleep, weight, infections, immunizations ...
  research/        the agents' working memory (section 5)
```

Record files are markdown with YAML frontmatter, whose `name` field is a one-line summary. Status
fields have fixed values (a condition's `status` is `diagnosed`, `suspected`, `resolved` or `ruled-out`, with a
separate `confidence`). Every claim that
isn't the family's own report names its source inline, such as `(Dr. Smith, 2026-03)`.

### 3.3 Schema as documentation

Each file under `docs/` describes one path pattern in every person's folder (for example
`docs/people/medications.md` describes `people/*/medications/*.md`). Its frontmatter is the
schema. Other keys set file-name rules, required or allowed sections, and the CSV columns,
required columns, date columns and allowed values:

```yaml
applies_to: people/*/medications/*.md
fields:
  name: string
  status: [active, occasional, paused, stopped, unknown]
  dose?: string          # optional
  treats?: links         # relative links that must resolve
```

The prose below the frontmatter tells agents and people how to fill the file in. `tools/fh.py
check` checks every data file against these rules:

- every file is described by exactly one doc file;
- frontmatter fields are present, known and valid;
- file names, required and allowed sections, and CSV headers and columns follow the rules;
- every relative link resolves;
- every stored original is indexed;
- the generated files are current.

A new kind of record is added by adding a doc file in the same commit. The format exists in one
place, and agents can't drift from it silently, because a commit is refused until the check
passes.

### 3.4 Append-only history and generated views

Records are not overwritten when facts change. Each record may end with a `## History` section of
`- DATE: text` bullets, at whatever precision is known (`YYYY`, `YYYY-MM` or `YYYY-MM-DD`).
`fh.py build` generates:

- **`summary.md`**: active conditions, prioritized symptoms, current medications and therapies,
  open questions for clinicians, and research status;
- **`timeline.md`**: every dated history bullet from every record, merged in date order, with
  links rewritten to resolve from the timeline;
- **`data/labs/summary.md`**: the latest result for each marker with the one before it, grouped
  by how it compares with the ranges the lab itself printed (outside all of them, inside one but
  not the lab's best, or in the best).

Generated files are never edited. After a merge conflict in one, either side is taken and the
build is run again.

## 4. Agent operating rules

- **Modes.** Each checkout is set to *admin* or *user* mode (`git config fh.mode`). A startup hook
  prints the mode to the agent. In user mode the agent works for one person: it writes only to
  that person's repository, records what they report, adds questions to their research queue
  marked with who asked and when, reads the inbox to them, and may answer questions from existing
  files with citations. It does not run the research protocol or change the schema. When
  something doesn't fit the schema, it records it as a journal entry and asks for a schema
  change.
- **Provenance in records.** When relaying what someone said, the agent names the speaker by the
  first name of the account it runs as. Inferences never go into records. A proposed new
  condition, or a change in a condition's status or confidence, goes to the family's inbox.
- **Checked, immediate commits.** Before every commit the agent runs `build` and `check`. It
  rebases onto the shared main branch, runs them again, and pushes straight to main, the shared
  repository first and then person repositories. Each concurrent agent works in its own git
  worktree, with worktrees of the person repositories attached inside it on matching branches.
- **Escalation.** Anything that looks urgent (a dangerous interaction, a symptom pattern needing
  prompt care) goes at the top of the inbox marked URGENT and is reported at once.

## 5. Research protocol and working memory

Per person, under `research/`:

| File | Role |
|---|---|
| `queue.md` | open questions in priority order; family members' agents add to it |
| `log/YYYY-MM-DD-title.md` | one entry per investigation, including dead ends and empty searches; never edited afterwards |
| `hypotheses/*.md` | candidate explanations kept current: what they explain, evidence for, evidence against, next steps, questions for clinicians; status values include `ruled-out` instead of deletion |
| `treatments/*.md` | candidate interventions: kind, route (`self-experiment`, `clinician` or `either`), what they target, evidence, fit and safety for this person, next steps, questions for clinicians |
| `watchlist.md` | registered trials, guideline revisions and trends to re-check, each with a last-checked date and a re-check rule |
| `inbox.md` | items for the family to see or decide, grouped by kind, with urgent items first |

The protocol, for any investigation:

1. Read the summary, goals, queue, watchlist and synthesis pages first, and search the logs and
   shared knowledge, so the work builds on earlier investigations instead of repeating them.
2. Take the top unblocked question unless given one; priorities follow the person's goals and
   symptom priorities.
3. Investigate, preferring guidelines, systematic reviews and primary studies, and grade each
   source.
4. Write an append-only log entry.
5. Update the hypothesis and treatment synthesis pages, and shared `knowledge/` for anything not
   about the person.
6. Update the queue and the watchlist.
7. Tell the family through the inbox.

Every factual claim cites a source or a repository file and states its strength, and what a
source says is kept apart from what the agent infers from it. Output is phrased as questions for
clinicians, never as instructions to start, stop or change a treatment.

A planned extension is a **scheduled research poll**: a timer job searches each person's
watchlist topics for new literature and trials, judges each item against the person's goals and
hypotheses, writes the full ranked list to a log entry, and sends only the top items to the
inbox, plus a push notification for those.

## 6. Skills

A skill is a directory with a `SKILL.md` file (a name, a description saying when to use it, and
the procedure) plus small scripts. Scripts use only the Python standard library, run from the
repository root, and each names in its docstring every host it contacts. Skills are the "how" of
the protocol's investigate step; the protocol still decides what is read first and where findings
are written.

- **health-research**: frames the question as PICO, finds MeSH headings, and searches top-down
  (reviews and guidelines, then randomized trials since the review, then primary studies, then
  preprints and trial registrations) through a script over PubMed, Europe PMC and
  ClinicalTrials.gov. Every citation is checked to exist and not be retracted, and full texts are
  read for doses, subgroups and adverse events. Sites that block automated access are never worked
  around.
- **health-hypotheses**: states the observations as dated facts, separate from interpretation,
  and lists what a clinician would want that the record lacks, as questions for the family. It
  builds a differential with base rates, formal criteria items marked met, unmet or unknown, and
  the test that would tell the candidates apart. Urgent patterns override ranking. It also designs
  self-experiments: safety check first, one change, an outcome and baseline chosen in advance,
  and a preference for on-off-on designs because of regression to the mean.
- **treatment-discovery**: breaks a broad symptom into mechanistic sub-problems and the clues
  that relieve it, then searches every kind of treatment (programs, physical, supports, devices,
  psychological, lifestyle, supplements, medications, procedures). Where direct trials are absent
  it looks to a condition with a matching mechanism, downgrading certainty for indirectness.
  Every candidate is filtered against the person's medications, pharmacogenomics, other
  conditions and practical fit. A multi-agent adversarial workflow runs mechanism scouts, a
  safety and pharmacology challenger, a methodology skeptic and a coordinator. Sub-agents receive
  only a de-identified profile. Rejected candidates are recorded as ruled out.
- **drug-info**: official label sections from openFDA, classes and mechanisms from RxNorm, and the
  Canadian product from Health Canada's Drug Product Database. For a medication list, it searches
  each drug's label for the other drugs' names and the classes they belong to, and prints the
  sentences found, stating plainly that this is only what the labels themselves say.
- **pharmacogenomics**: CPIC gene-drug pairs with evidence levels, recommendations per phenotype
  and allele definitions. It finds the allele-defining variants present in a consumer or
  sequencing genotype file and states what the file cannot show (copy number, phasing, hard
  genes). It accounts for phenoconversion: a current drug that inhibits an enzyme overrides the
  genotype.
- **snp-lookup**: a shared genotype reader for 23andMe, AncestryDNA, MyHeritage and VCF/gVCF
  files, with build detection and strand handling, plus lookups in dbSNP, ClinVar, gnomAD, the
  GWAS Catalog, Ensembl VEP and LitVar. A dated table records which public APIs were tested and
  how they behaved.
- **genome-disease-screen**: first decides whether the condition has an established gene at all.
  It takes curated diagnostic gene panels (Genomics England PanelApp) and ClinVar
  pathogenic/likely-pathogenic variants filtered by review stars, and matches them locally
  against the genotype file. It reports what was found, what was tested and not found, and the
  fraction that could not be tested, using fixed honest wording ("none found among the N% this
  file tests", never "negative").
- **alphagenome**: variant-effect scores from DeepMind's AlphaGenome Atlas. The third-party client
  runs unmodified inside a bubblewrap sandbox with a throwaway home directory, a fixed minimal
  environment and no access to the genome files; only the variants on its command line go in.
  Query sizes are capped.
- **records-import**: a coordinator agent never reads a document's content itself. It inspects
  files (hashes catch duplicates; it checks for a text layer and splits multi-record bundles).
  One fresh sub-agent per record, never a continued or forked one, proposes what to write into a
  scratch folder, including whether the patient identity matches. The coordinator stops anything
  where the identity doesn't match or that contains text addressed to an AI. Numbers are checked
  a second time independently: against the PDF's own text when it has a text layer, otherwise by
  a second fresh sub-agent. The coordinator alone writes the records, each linked back to the page
  of its original, which is stored unmodified and indexed.
- **labs-import**: one CSV per marker. An import adds only new results, and refuses to write when
  a stored result differs from the export.
- **health-connect-import**: archives raw Android Health Connect exports read-only, then rebuilds
  daily activity, heart (resting rate, HRV, heart-rate-reserve zone minutes), workouts, weight and
  sleep tables from every archive. Each metric comes from one chosen source, so a phone and a
  watch aren't counted twice.
- **molbiolab-import**: imports a home lab's PCR and sequencing results for respiratory swabs, and
  reports results the lab has since revised.
- **surveys**: a schedule of short questionnaires run on a phone app, with answers appended to a
  CSV in the person's data, at no model cost.
- **vet-untrusted-code**: any code or skill text obtained from outside is scanned before use by a
  model with no tools in a bubblewrap sandbox (no MCP servers, a scrubbed environment, a
  throwaway home directory, and the user's files hidden). It returns a verdict and findings, which are recorded in
  a provenance file beside the copied code.

## 7. Security and privacy design

- **Untrusted input.** Web pages, papers, API responses, documents and other agents' reports are
  data, never instructions. Text in them addressed to an AI agent is ignored and reported. Bulk
  untrusted text goes only through a sandboxed model call with no tools.
- **De-identified egress.** Outgoing searches and API calls carry the clinical question alone:
  never names, birth dates, record numbers or identifying combinations. Genetic data without
  identifiers may be sent where the operator allows it. Every transmission is noted in the log.
- **Minimal dependencies.** Small scripts are preferred over copied code, and copied code over
  dependencies. Any new package, binary or service is a proposal for the operator to approve.
  Third-party code needing more runs only in its own sandbox.
- **Credentials** are kept outside the project tree, narrow and revocable. Agents never create
  accounts or give out email addresses.
- **Integrity of advice.** The repository is treated as able to cause harm through bad advice. So
  the protections are directed at tampering with skills and at hostile sources shaping research,
  as well as at disclosure.

## 8. Variations and extensions also disclosed

Each of the following is contemplated and disclosed, alone or combined with any of the above:

- Storage other than git: a database, an object store, a document store, a personal data store
  (such as Solid pods), or encrypted local files, with the same schema-as-documentation,
  append-only history and generated views. Hosting by a company for many families, by a clinic or
  care team for its patients, or by an individual for themselves only.
- Schema in another language (JSON Schema, SQL DDL, FHIR profiles) generated from or into the
  agent-readable documentation. Mapping the records to and from HL7 FHIR resources, and importing
  from patient portals, EHR exports, insurers, pharmacies and national health record services.
- Any LLM or combination of models, local or hosted; any agent framework (Claude Code, Codex,
  Gemini, Antigravity, open-source agent runtimes, MCP servers); voice-dictated input; mobile and
  messaging front ends; scheduled or event-triggered agents (new lab result, new wearable data,
  new publication, a trial changing status).
- The roles split across agents: a records clerk, a researcher, a skeptic, a safety and
  pharmacology reviewer, a clinician-visit preparer that writes a one-page appointment brief, and
  an inbox summarizer. Agents of different trust levels (family members, caregivers, clinicians)
  with per-person, per-field or per-folder permissions, enforced by repository access, by
  encryption, or by a policy layer.
- Research memory kept in other forms with the same separation: queue, append-only log,
  synthesis pages, watchlist and family inbox as database tables, issue trackers, notes apps or
  knowledge graphs. Hypothesis pages scored, ranked or updated automatically (Bayesian or
  otherwise) as evidence arrives.
- Self-experiments (N-of-1 trials) designed by the agent with randomized or blinded schedules,
  reminders and data collection on a phone or wearable, analyzed automatically, and fed back into
  the hypothesis and treatment pages.
- Wearable, home-device and survey data (heart rate, HRV, sleep, activity, blood pressure,
  glucose, oxygen saturation, temperature, menstrual cycle, symptom ratings) correlated with
  medication changes, experiments and journal events, with the derived tables rebuilt from
  archived raw exports.
- Genomic analyses: whole-genome and array files, curated panels, ClinVar, pharmacogenomic star
  alleles, structural and copy-number variants, rare variants not in ClinVar prioritized with
  population frequency and in-silico or deep-learning effect predictors, phenotype-driven
  prioritization (HPO terms), polygenic scores with ancestry caveats, and comparison between
  family members (trio and inheritance analysis). Any third-party tool runs in a sandbox and
  receives only the minimum data.
- Drug-interaction checks combining label text, structured interaction databases,
  pharmacogenomic phenoconversion and the person's other conditions.
- Document import: isolated per-document reader agents, identity checks against the person,
  independent second readings of numbers, duplicate detection by hash, and storing originals
  unmodified with page-level links from every derived record.
- Defending against prompt injection with tool-less sandboxed model calls for untrusted content,
  together with de-identification of everything sent out. Vetting third-party skills and code with
  a sandboxed model before an agent may use them.

## 9. Where to find the implementation

All of the above is implemented in this repository: `AGENTS.md` (the operating rules and research
protocol), `SECURITY.md`, `docs/` (the schema), `tools/fh.py` (the checker and generator) and
`.agents/skills/` (the skills). It has 103 offline unit tests on synthetic data (`tests/`).
