---
name: alphagenome
description: Get Google DeepMind's AlphaGenome Atlas prediction of how much a single-letter DNA change is likely to disturb gene regulation, splicing or a protein, as an AlphaGenome Variant Impact (AVI) score with the biological feature driving it. ag.py runs DeepMind's own script inside a sandbox, for single variants or for every possible change across a window. Use to prioritise rare or unclassified variants (especially non-coding and splice-region ones that ClinVar and protein-level scores say nothing about), to check a variant a paper proposes, or to see where in a region a change would matter. Research predictions only, never a clinical result.
---

AlphaGenome is a DNA sequence model: given up to a million letters of sequence it
predicts gene expression, splicing, chromatin accessibility and protein binding
across tissues, and so what a variant changes. The **Atlas** (September 2026) is
that model run in advance on all 9 billion possible single-letter changes in the
human genome. The **AVI score** condenses each one into a single number that also
folds in AlphaMissense (protein changes) and conservation.

This fills a real gap in the other skills here. ClinVar knows only variants
someone has already reported, and CADD, REVEL and AlphaMissense say little
outside protein-coding sequence. A whole genome holds thousands of rare
non-coding variants; this is the tool for asking which of them plausibly do
anything.

## Running it

`.agents/skills/alphagenome/ag.py`, from the repo root. Coordinates are GRCh38,
1-based, with the `chr` prefix: `chr9:128225994:G>A`.

```
python3 .agents/skills/alphagenome/ag.py --check                              # key, environment, sandbox
python3 .agents/skills/alphagenome/ag.py query "chr9:128225994:G>A" --format json
python3 .agents/skills/alphagenome/ag.py query "chr9:128225994:G>A" --include_track_info --format json
python3 .agents/skills/alphagenome/ag.py region --region chr9:128225984-128226004 --output scan.tsv
python3 .agents/skills/alphagenome/ag.py metadata --features --format json
python3 .agents/skills/alphagenome/ag.py gtf --gene CAPN3 --exons --format json
```

`ag.py` passes everything after the subcommand to DeepMind's script
(`upstream/scripts/alphagenome_atlas_avi.py`, unmodified). The full option list,
output fields and file formats are in `upstream/SKILL.upstream.md`; `ag.py query
--help` works without a key. Files written with `-o` land in a scratch directory
that `ag.py` prints. `gtf` downloads 318 MB of gene annotation once and needs
about 4.5 GB of memory: the box is shared, so use it sparingly
(`variant.py vep` in `snp-lookup` answers most gene-structure questions).

The key is one line in `~/.secrets/FamilyHealth/alphagenome_api_key` (mode 600).
Never print it, put it on a command line, or copy it into the repo or `~/.env`.

## Where `upstream/SKILL.upstream.md` and this file differ, this file wins

The upstream instructions were written for a general research setting. Here:

- **No `annotate`**, and no `--input_file`, for now: `ag.py` refuses
  `annotate`, and the sandbox cannot read files outside its scratch directory.
  Sending a person's variants is allowed (SECURITY.md rule 11); enabling this is
  a TODO.md item.
- **No `uv`, no `~/.env`, no "credentials" protocol.** The environment is the
  micromamba env `fh-alphagenome` (`tools/alphagenome-env.yml`) and the key is
  read by `ag.py`. If `--check` reports something missing, tell the operator;
  don't install or write keys yourself.
- **Atlas website links are optional, not mandatory.** A link to
  `deepmind.google.com/science/alphagenome/atlas` contains the variant, so
  opening it tells Google's site which variant is being looked at, under whatever
  account the browser is signed into. Offer a link when the family would benefit
  from the plots; don't attach one to every variant.
- Findings are recorded through the research protocol in `AGENTS.md`.

## Privacy: what a query reveals

Each `query` sends the variant (position and both alleles) and the key to
Google's API, which is tied to the operator's Google account. DeepMind's terms
sit behind a sign-in and were not readable when this was written, so assume
queries are kept.

The operator has decided that's fine (SECURITY.md rule 11, 2026-11-16): the
family's genetic data isn't treated as particularly private. Query a family
member's variants directly, one at a time or several in one `query`. A window
scan (`region --region chr:start-end`) is still useful for seeing every possible
change around a variant, but it's no longer needed to hide which one a person
carries. `annotate` (a whole VCF) is still refused by `ag.py`, for code reasons
only (TODO.md).

## Reading the score

The AVI Phred score ranks a variant against all 9 billion possible single-letter
changes: 10 is the top 10%, 20 the top 1%, 30 the top 0.1%, 40 the top 0.01%.
`top_modality` names what drives it (Splicing, AlphaMissense, a
transcription-factor or chromatin signal, conservation), and
`--include_track_info` adds the tissue or cell type and gene.

What that does and does not mean:

- **It predicts molecular disturbance, not disease.** A high score says the
  change probably alters splicing, expression or a protein somewhere. Whether
  that matters depends on the gene, the tissue, the inheritance pattern and the
  person's picture. Most high-scoring variants in anyone's genome are harmless.
- **It is a ranking, so numbers that sound rare are not.** A genome carries four
  to five million variants, so even if they scored no higher than random
  changes, tens of thousands would be "top 1%" and thousands "top 0.1%". A score is useful for ordering a short
  list that was built for other reasons (rare in gnomAD, in a gene that fits the
  symptoms), not for finding candidates genome-wide.
- **Frequency still comes first.** A variant common in the population is not the
  cause of a rare condition whatever its score (`variant.py info`).
- **Check the mechanism makes sense.** A splicing-driven score in a gene whose
  loss causes the condition is a coherent lead. A chromatin signal in an
  unrelated tissue is not. Say which.
- **Low score is not clearance.** The model has documented blind spots (DeepMind
  ships worked examples of misses), and the Atlas covers single-letter changes
  only: insertions and deletions need the live model (TODO.md).
- **Research use only.** The terms of the key prohibit clinical use, and nothing
  here is validated for diagnosis. Report scores as "predicted molecular effect",
  with the evidence level stated as *computational prediction*, below any
  observed evidence. A lead worth acting on goes to a clinical geneticist, who
  can order a test that looks at the RNA or the protein directly.

## A sensible way to use it on a genome

1. Start from a question and a gene list (`genome-disease-screen`).
2. Find the person's rare variants in those genes (rare in gnomAD, good depth and
   quality), including ones ClinVar does not list.
3. Score them here (`query`, up to 25 at a time); keep those scoring high with a mechanism that
   fits the gene.
4. Look at what else is known (`variant.py info`, `papers`, `vep`), and write up
   the short list as questions for clinicians.

## Status

Set up on 2026-11-16 and first used with a key the same day. The example variant
above returns AVI Phred 24.66, top 0.3421%, a DNM1 splice acceptor, matching the
figure in DeepMind's documentation; a window scan in a test gene ranked a stop codon,
a splice site, glycine substitutions and synonymous changes in the expected
order. Nothing has been compared with the Atlas website. `region` output has no
per-feature columns: for the breakdown, `query` all three changes at each of a
few neighbouring positions (at most 25 variants), which still does not say which
allele the person carries. Source, licence
and scan results: `PROVENANCE.md`; `update_upstream.py` checks whether DeepMind
has changed the vendored files.
