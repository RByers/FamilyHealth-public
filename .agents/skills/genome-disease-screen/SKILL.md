---
name: genome-disease-screen
description: Find the known disease-causing variants for a condition or set of genes and check a family member's genotype file against them, reporting what was found, what was tested and not found, and how much could not be tested at all. Gene lists come from Genomics England PanelApp diagnostic panels; variants from ClinVar (pathogenic and likely pathogenic, with review stars); screen.py does the matching locally. Use when asked whether someone's genome shows a genetic cause or risk for a specific disease, to screen a genome against a gene panel, or to evaluate a hypothesised diagnosis genetically.
---

`.agents/skills/genome-disease-screen/screen.py` (stdlib only, run from the repo
root) does the work. It reads the genotype file locally and sends nothing about
it anywhere; its only network use is downloading public panels and ClinVar. It
uses the file reader from the `snp-lookup` skill, whose SKILL.md covers file
formats and the single-variant pitfalls. Read that first if you haven't.

## What this can and cannot answer

It can find **already-known** variants at positions the file **has data for**. A
30x whole-genome gVCF covers nearly all of them (about 98% of the known
pathogenic variants in one diagnostic panel's genes, in a test run); a consumer array
covers a few percent. The screen prints the figure for the run. Either way, the
honest forms of the answer are:

- "No known pathogenic variant was found among the N% that this file tests" (never
  "negative", never "ruled out"), or
- "The file shows variant X, which needs confirming in a clinical lab" (never
  "has", never "diagnosed").

A screen cannot see: positions without data, variants no one has reported to
ClinVar before (most rare disease-causing variants in any one family are new or
unclassified, and judging those needs a clinical geneticist), deletions and
duplications of exons or genes (the provider's `*.cnv.vcf.gz` and `*.sv.vcf.gz`
files hold calls for those, which `screen.py` does not read), repeat expansions,
mosaicism, genes that short reads map badly (those with pseudogenes or near-identical
copies, such as PMS2 or SMN1), or whether two variants in one gene are on the same copy or opposite
copies. And many conditions have no single-gene cause to find (below).

## Steps

1. **Decide whether the condition is monogenic at all.** Check before screening:
   GeneReviews or MedlinePlus Genetics for the condition, a PanelApp panel, a
   ClinGen gene-disease curation. If there is no established gene, say so, and
   stop or screen only for the conditions that mimic it.
   - Many conditions are polygenic or of unknown cause. There is no panel to
     screen. Polygenic scores exist for some, but they are population tools
     built almost entirely on European-ancestry data, need imputation and an
     ancestry-matched reference to mean anything, and do not diagnose an
     individual (TODO.md).
2. **Get the gene list from a curated source**, and record its name and version:
   ```
   python3 .agents/skills/genome-disease-screen/screen.py panels 'cardiomyopathy|arrhythmia'
   python3 .agents/skills/genome-disease-screen/screen.py genes --panel <id>
   ```
   Green genes are diagnostic grade. Don't build a list from a phenotype-to-gene
   lookup (HPO returns hundreds of genes for one symptom): every extra gene adds
   false leads and no sensitivity. ClinGen and GenCC (in
   `.agents/skills/snp-lookup/references/apis.md`) are the cross-check.
3. **Fetch ClinVar once per build** (about 200 MB, cached in `~/cache/clinvar`,
   refresh when the screen says it is old):
   ```
   python3 .agents/skills/genome-disease-screen/screen.py fetch-clinvar --build GRCh37
   ```
   `genome.py info <file>` tells you the build: arrays are GRCh37, most
   sequencing VCFs GRCh38. Use the `*.snp-indel.genome.vcf.gz` file. A screen of
   a whole genome takes about a minute.
4. **Run the screen**:
   ```
   python3 .agents/skills/genome-disease-screen/screen.py run <file> --panel <id>
   python3 .agents/skills/genome-disease-screen/screen.py run <file> --genes MYBPC3,MYH7 --min-stars 2
   python3 .agents/skills/genome-disease-screen/screen.py run <file> --condition 'long QT'
   ```
   `--condition` matches ClinVar's condition names and can be combined with genes.
   `--min-stars 1` (default) drops variants submitted without assertion criteria.
5. **Follow up every "apparently carried" line** before reporting it:
   - `variant.py info <rsID>` (snp-lookup): how common is it? A "pathogenic"
     variant carried by more than about 1 in 1,000 people is a risk factor, a
     recessive carrier allele, or a misclassification, not a diagnosis.
   - Open the ClinVar link: which condition, which inheritance, how many
     submitters, any conflict, when last evaluated.
   - Inheritance from the panel: `BIALLELIC` genes need two pathogenic copies;
     one is carrier status and usually has no health effect.
   - How good is the call? From sequencing: the depth and any `LOW-DEPTH`,
     `LOW-QUAL` or `FILTER` flag on the line, and `genome.py lookup` at the
     position to see the record. From an array, a rare variant is more likely a
     miscall than real: only 16% of very rare array calls were confirmed by
     sequencing in UK Biobank (Weedon 2021, PMID 33589468).
   - Does the person's actual picture fit the condition? A finding that explains
     nothing they have is weak; say so.
6. **Report** the header block as printed (panel and version, ClinVar release,
   the tested percentage), then the findings with the follow-up, then the limits.
   "Needs manual review" lines are positions where the file and ClinVar disagree
   about location or the variant is too complex to match: describe them, don't
   guess. No-calls are positions with too few reads to judge.

The operator has authorized exploratory screening beyond the condition under
investigation (AGENTS.md, "Security and privacy"). A wide screen surfaces carrier
status and adult-onset risks along with everything else: report those in the
person's `research/inbox.md` with the same follow-up and the same caution as any
other finding, and with more caution the less they were expected.

## Where the result goes

Follow the research protocol in `AGENTS.md`: write a dated entry in the person's
`research/log/` (question, method including searches that found nothing, findings
with their sources, source quality), update the `research/hypotheses/` and
`research/treatments/` pages the findings bear on, and put anything the family
should see in `research/inbox.md`. General findings that aren't about one person
go in `knowledge/`. Never write a finding into a record file (`conditions/`,
`medications/`, `therapies/`, `symptoms/`): propose the change in the inbox.

Record the command, panel version and ClinVar release in the log entry. Phrase
the outcome as a question for clinicians: whether a clinical gene panel or a
genetics referral is warranted is their call, and for most suspected genetic
conditions that test, not this screen, is the real answer.
