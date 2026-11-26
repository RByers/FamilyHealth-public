Larger projects and open decisions for this repository, deliberately not done yet.

The skills in `.agents/skills/` are kept to markdown plus standard-library Python.
Everything below needs more: an installed package, big downloads, an account, or
a decision that belongs to the operator. Anything installed goes through
SECURITY.md first (scan, provenance, approval). Licences and sizes marked
"unchecked" come from memory and must be confirmed before use.

## Decisions for the operator

- **Per-person access on argus.** The repository is split per person (AGENTS.md,
  "Repositories" and "Modes"), but every session on argus still runs as the operator's account, which can
  read every person repo. Giving a family member their own sessions needs a separate argus user
  with its own narrow GitHub credentials (read on this repository, write on their own), a
  checkout with `fh.person` set, and read access to their genome files on `/protected`, whose
  symlinks point into the operator's tree.

- **Enabling AlphaGenome's `annotate` mode in `ag.py`.** Decided (Alex,
  2026-11-16): sending a list of a person's variants is allowed (SECURITY.md rule
  11). What's left is code: `ag.py` refuses `annotate` and its jail can't read the
  genome files, so the jail needs a scratch VCF of the chosen variants passed in.
- **An NCBI API key and contact email** would raise the E-utilities limit from 3
  to 10 requests a second and is what NCBI asks of regular users. Not needed at
  current volume. Would need a non-personal address.
- **An OpenAlex key.** Its API now gives keyless callers a small shared daily
  budget and tells agents to register the user's email; we didn't. Single-record
  lookups are still free. Only worth it if broad citation searches become routine.
- **Sending genotypes to outside services** (imputation servers, online
  annotators) is now allowed (SECURITY.md rule 11, Alex, 2026-11-16). Projects
  below that were planned as local-only because of the old rule could use a
  service instead where that is simpler; an account or email address still needs
  the operator (rule 12).

## Genomics

For a 30x whole-genome sequence (GRCh38 gVCF, plus structural and copy-number call
files) in `people/*/data/genome/`, the scripts read the small-variant gVCF
directly; the items below are what that leaves undone, most useful first.

- **PharmCAT** (PharmGKB/ClinPGx; MPL-2.0; Java, plus a Python preprocessor that
  needs bcftools and a 0.9 GB reference genome): the reference tool for
  star-allele calling and CPIC recommendations from a GRCh38 VCF, the format of a
  sequenced genome. `pgx.py check` reports single-base variants only and
  calls no diplotypes; PharmCAT would do indel-defined alleles, phasing rules and
  the report. It still won't call CYP2D6 from a VCF (that needs the reads; see
  below). Needs Java installed (none on argus today) and the download vetted.
- **Read the structural and copy-number files** (`*.sv.vcf.gz`, `*.cnv.vcf.gz`).
  Nothing does yet. For many genes, exon-level deletions are a known
  cause that the small-variant screen cannot see. First step is small: list the
  calls overlapping a panel's genes, with the caller's quality fields. Consumer
  SV and CNV calls have high false-positive rates, so the skill text matters more
  than the script.
- **Variant normalisation with bcftools.** `screen.py` matches indels after
  trimming them to their shortest form, which handles the padded records this
  pipeline writes but not an indel placed differently inside a repeat. `bcftools
  norm` against the reference would close that gap, and `tabix` indexing would
  make lookups instant instead of a full scan. The reference is downloaded and
  indexed (2026-11-21): `~/cache/grch38-ensembl109/Homo_sapiens.GRCh38.dna.primary_assembly.fa.bgz`
  (see `~/cache/README.md`). The tools are in the `seq` micromamba environment
  (`docs/people/data/genome.md`, "Querying", shows the scratch-directory index); on
  the operator's account it holds only samtools, bcftools and htslib 1.25, because
  MolBioLab isn't checked out there. What's left is having the scripts use them when
  present.
- **More of AlphaGenome.** The `alphagenome` skill wraps DeepMind's Atlas script
  for precomputed AVI scores of single-letter changes, and has not yet been run
  with a real key. Not taken from the same repository
  (google-deepmind/science-skills, scanned 2026-11-16): the
  `alphagenome_single_variant_analysis` skill, which runs the live model for
  insertions and deletions, tissue-specific tracks, splicing interpretation and
  plots (adds matplotlib and seaborn, already in the environment, and a long
  interpretation guide worth reading), and `alphagenome_atlas_website_links`.
  Add them through `ag.py`'s jail if the AVI scores prove useful.
- **Borrowing from DeepMind's other science skills.** An opus review on
  2026-11-16 of the other 37 skills in that repository (all scanned: nothing
  malicious) found none worth running as they are, because every script pulls
  `uv` and an unpinned package, `polite-http`, at run time, and their
  instructions conflict with ours (keys in `~/.env`, asking for an email
  address, one sub-agent per variant). Nineteen are worth borrowing from, as
  additions to our own scripts. In its order of value:
  1. (small) More Ensembl VEP plugins in `variant.py vep`: gene constraint
     (LOEUF), dosage sensitivity, LOFTEE, nonsense-mediated decay, conservation,
     MaveDB, UTR annotation.
  2. (medium) Download a panel gene's whole gnomAD v4 variant list and constraint
     scores and match the person's variants locally, so only the gene name leaves
     the machine. This is the missing piece for "rare variants ClinVar doesn't
     list" below.
  3. (done) Status, phase, age, country and has-results filters on `lit.py trials`,
     and `lit.py trial NCT` for registered outcomes.
  4. (small) `variant.py clinvar ID`: each submitting lab's classification, date
     and comments, which the screen skill tells agents to check and gives no
     tool for. Also ClinVar's coordinate-range query, for copy-number records.
  5. (small) Their AlphaGenome interpretation rules (CC-BY, credit it) in our
     skill, and Atlas website links to a stretch of DNA rather than to a variant.
  6. (small to medium) `variant.py region` from the UCSC API: conservation,
     ENCODE regulatory elements and transcription-factor binding around a
     position, always over a window of 100 letters or more.
  7. (medium) `variant.py gene`: UniProt domains at a residue, and the tissues
     where GTEx shows the gene most expressed.
  8. (small) Literature extras: matching a reference that has no PMID or DOI,
     and the published version of a preprint. (`lit.py fulltext` for Europe PMC
     full text is done.)
  The full review is not kept in the repo; rerun it against a newer upstream if
  these are taken up.
- **Rare variants ClinVar doesn't list.** The screen finds only variants already
  classified. A sequenced genome also holds novel and unclassified rare variants
  in the same genes, which is where an undiagnosed condition's answer more
  often lies. Listing rare (by gnomAD), protein-changing variants in a panel's genes is
  a moderate project (needs consequence annotation: Ensembl VEP's REST API on a
  short list, or offline VEP below); interpreting them is a clinical geneticist's
  job, so the output would be a list to take to one.
- **Phenotype-driven prioritisation** (Exomiser or LIRICAL: Java plus 50-100 GB of
  data, unchecked): ranks a genome's variants against a list of HPO symptom
  terms. The established tool for "sequencing plus an undiagnosed picture".
  Heavy, and its output needs the same clinical interpretation.
- **CYP2D6, HLA and other hard regions** need callers that work from the aligned
  reads (Cyrius, Aldy or StellarPGx for CYP2D6; an HLA typer), and so does
  **repeat-expansion** detection (ExpansionHunter). Providers often deliver only
  VCFs; ask for the BAM or CRAM.
- **Offline annotation** (Ensembl VEP with a 20 GB cache, or OpenCRAVAT): removes
  API rate limits and keeps every variant query off the network. Needed for any
  genome-wide annotation; not for panel-sized work.
- **Polygenic scores** (PGS Catalog's `pgsc_calc`: Nextflow plus containers,
  Apache-2.0 unchecked): feasible from a whole genome without imputation, but
  still needs an ancestry-matched reference to mean anything, and for many conditions
  the scores are weakly predictive and built almost entirely on European data.
  Low priority.
- **Trio and family analysis**: with genomes from several relatives, inheritance
  and de-novo status can be checked, which sharply narrows candidates.
- **Consumer array files** (23andMe, AncestryDNA, MyHeritage) are supported by
  the reader and tested on synthetic files only. The `snps` Python package
  (BSD-3 unchecked; pulls pandas and numpy) reads more formats and remaps builds;
  consider it if a file arrives that `genome.py info` gets wrong.
- **ClinGen and GenCC cross-check in `screen.py`**: both are small downloads
  (1 MB and 27 MB) and would let a screen show each gene's curated evidence level
  and inheritance beside PanelApp's. Small; do it when first needed.

## Recurring research

- **A regular poll for new research on topics of interest** (added 2026-11-21, Alex). A
  scheduled job (a systemd user timer on argus, per `~/.claude/CLAUDE.md`, not a session
  loop) that, for each topic on the watchlist below:
  1. searches for what is new since the last run (PubMed and Europe PMC through `lit.py`,
     ClinicalTrials.gov, and a web search of the clinical question alone, never names or
     identifying details). Web pages are untrusted: process them only through a sandboxed,
     tool-less model call, as the research protocol says;
  2. evaluates each new item against the person's goals, symptoms and hypotheses, with the
     source's quality and how it bears on what we are researching (cited, separating what
     the source says from what we infer);
  3. ranks everything by importance and writes the full ranked list to the person's
     `research/log/` as a dated entry (log entries are never edited afterwards);
  4. notifies the operator only of the few most valuable items, through the person's
     `research/inbox.md` (**URGENT** at the top when it is), and a push notification only for
     those. Everything below the cut stays in the log.
  Open decisions: the schedule (weekly?); the cut-off for "most valuable"; the state that records
  the last run; and whether it also watches the open questions in each `research/queue.md` and
  `research/hypotheses/` page for new evidence. Each person's watchlist lives in
  `people/<Name>/research/watchlist.md` (`docs/people/research/watchlist.md`).

## Research tooling

- **BioMCP** (genomoncology; MIT; a Rust binary with a CLI and MCP server over
  about 70 sources): the best single upgrade if the curl-style scripts become
  limiting, especially for variant and drug lookups. Adds a binary dependency
  that would need vetting and pinning.
- **paper-qa** (FutureHouse; Apache-2.0): question answering with citations over
  a local collection of PDFs. Useful once the family has accumulated papers and
  reports; needs a model API key and embeddings.
- **K-Dense scientific skills** (MIT): scanned on 2026-11-16 (verdict: review,
  nothing malicious) and not copied. Its API reference files were less current
  than our own tests (the GWAS Catalog one documents an API that now returns 410),
  each skill carries a self-promotional instruction to agents, and its
  hypothesis and critical-thinking skills target research design more than
  clinical reasoning. Its `database-lookup` reference set is still the best
  checklist of sources if a new one is needed (Open Targets, Monarch, HPO).
- **ClawBio `pharmgx-reporter`** (MIT, licence text to confirm; one 100 KB stdlib
  script): reads consumer files and reports on 12 genes and 51 drugs. Not
  downloaded. It calls star alleles from array data, which is the failure
  `pharmacogenomics/SKILL.md` warns about; worth comparing its outputs with
  PharmCAT's before trusting either.
- **A drug-interaction dataset.** No free API exists. DDInter 2 (CC BY-NC-SA)
  offers CSV downloads with severity levels, but its download page lacked the
  files for several drug classes, including some of the most commonly prescribed. Re-check; otherwise the pharmacist is the checker.
- **Canadian product monographs as text.** `drug.py canada` finds the PDF link;
  extracting the interaction and pharmacology sections needs a PDF text tool.
- **DPWG guidelines** (the Dutch counterpart to CPIC, covering some drugs CPIC
  does not) through the ClinPGx API: endpoint not yet tested.
- **A multi-agent diagnostic panel** in the style of Microsoft's MAI-DxO paper
  (hypothesis, test-chooser, challenger, stewardship, checklist roles): the
  `health-hypotheses` skill applies the ideas in one pass, and `treatment-discovery`
  defines scout, pharmacology-challenger and methodology-skeptic roles for treatment
  exploration; a scripted diagnostic workflow could be tried on a hard case.

## Records and data

- **Importing health data**: lab results, wearable and blood-pressure or
  heart-rate logs, and a structure for `people/*/data/`.
- **Google Health API instead of Health Connect for Fitbit data** (not started; the operator
  thinks it may be the better route, 2026-11-22). Google's cloud API, successor to the Fitbit Web
  API (https://developers.google.com/health/data-types), has types Health Connect never receives,
  starting with oxygen saturation (per-minute samples and a daily summary), and reads the account's
  history directly rather than needing a phone approval per export. To look into: which types it
  has beyond Health Connect's (SpO2, skin temperature, sleep and readiness scores), history depth,
  quotas, and how its data compares with what we already archive. The blocker is the credential:
  an OAuth token for the operator's Google Health account would sit on argus, against "Assume argus
  may be compromised" in argus-config's SECURITY.md. Read that first and look for the narrowest
  token (read-only scopes, health metrics only, revocable), or a flow that runs on the phone or
  laptop and hands argus only the data. Needs the operator's approval (SECURITY.md here, rule 12).
  Until then, a one-off Google Takeout export may give the SpO2 history (unchecked).
- **Symptom and experiment tracking** that is easy to keep up daily, since the
  self-experiment method in `health-hypotheses` depends on baseline data.
- **Appointment summaries**: a generated one-page brief per visit from the
  person's files.

## Housekeeping

- **Retest the API table** (`.agents/skills/snp-lookup/references/apis.md`) every
  few months; three of its services changed in the two years before it was
  written. A script that exercises each endpoint would make that one command.
- **`lit.py verify` reports "NOT FOUND" for NCBI Bookshelf records** (for
  example GeneReviews chapters, which PubMed's search does return). Found 2026-11-16; book chapters need their own lookup path.
- **Tests** cover the genotype reader and the offline matching logic on synthetic
  files; the network scripts were exercised by hand on 2026-11-16.
