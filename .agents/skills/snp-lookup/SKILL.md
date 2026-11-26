---
name: snp-lookup
description: Look up specific genetic variants (rsIDs, a gene plus protein change, or chromosome positions) in a family member's genotype file and in public databases, and interpret the result correctly. Reads 23andMe, AncestryDNA, MyHeritage/FTDNA and VCF files with genome.py; gets positions, plus-strand alleles, ClinVar classifications, population frequency, GWAS associations, in-silico scores and papers with variant.py. Use when a paper, article or doctor mentions a SNP, mutation or genotype and the question is what a person's result is, what the variant means, or which allele is the risk allele.
---

Two scripts, both stdlib only, run from the repo root:

- `.agents/skills/snp-lookup/genome.py` reads a person's file. It never uses the network.
- `.agents/skills/snp-lookup/variant.py` asks public databases about a variant. It
  sends only the public identifier.

Genotype files are under `people/<Name>/data/genome/` (described in
`docs/people/data/genome.md`; they are read-only links to the protected drive).
For small variants use the `*.snp-indel.genome.vcf.gz` file. Run
`genome.py info <file>` once to see the format and build; on a whole-genome file
that pass takes under a minute.

## Privacy

Genetic data may be sent: a person's genotype, a batch of their variants, or a
genotype file (SECURITY.md rule 11; the operator doesn't consider it particularly
private). Never send a name or other identifying detail with it. Looking up the
public identifier and comparing locally is usually still the simplest route.

## The usual sequence

```
python3 .agents/skills/snp-lookup/variant.py find 'HFE C282Y'          # paper gives a protein change -> rsID
python3 .agents/skills/snp-lookup/variant.py info rs1800562            # where, which alleles, how common, ClinVar
python3 .agents/skills/snp-lookup/genome.py info   <file>              # once per file: format, build, call rate
python3 .agents/skills/snp-lookup/genome.py lookup <file> rs1800562    # the person's genotype
```

**In a sequencing VCF, look up by position, not rsID.** A VCF names only the
sites where the person differs from the reference. Where they match it, there is
no rsID in the file, just a reference block covering the position, so an rsID
lookup comes back `ABSENT` exactly when the answer is "homozygous reference":

```
python3 .agents/skills/snp-lookup/variant.py positions rs7412 rs429358 --build GRCh38
python3 .agents/skills/snp-lookup/genome.py lookup <file.vcf.gz> 19:44908822 19:44908684
```

`genome.py lookup` takes `chrom:pos` in the file's own build, and `--ids-file`
for a list. `variant.py liftover 19:45411941 --to GRCh38` converts a
position between builds. `variant.py papers`, `gwas` and `vep` give literature,
trait associations, and consequence with in-silico scores.

## Reading a genotype correctly

These are the errors that produce confident wrong answers. Check each one.

1. **Not in the file is not a result.** An array tests about 600,000 chosen
   positions; `ABSENT` means the chip has no probe there. In a sequencing gVCF
   (the `.genome.vcf.gz` files), every sequenced position is either a variant
   record or inside a reference block, and `genome.py lookup` by position says
   which; a position in neither was not sequenced. A block or call marked
   `LOW-DEPTH` (under 8 reads) or `LOW-QUAL` is not a trustworthy result either
   way. Never report "does not carry" from an rsID that merely wasn't found.
2. **`--` is a no-call**, also unknown.
3. **Strand.** Array files and `variant.py info` both report alleles on the plus
   strand of the reference. Papers usually write the change on the gene's coding
   strand, so for a minus-strand gene the letters are complemented (A↔T, C↔G).
   MTHFR "C677T" (rs1801133) is G>A in the file: the risk allele is **A**, and a
   person who is `AG` carries one copy. `variant.py info` prints the gene's strand
   and the coding change next to the plus-strand alleles: translate the paper's
   allele to the plus strand before counting copies. Old numbering differs too
   (677 is c.665 in the current transcript); trust the rsID, not the number.
4. **Palindromic SNPs (A/T or C/G)** read the same on both strands, so the
   letters cannot reveal a strand mix-up. Rely on the file being plus strand, and
   when a source's allele frequency is far from 0.5, check that its "risk allele"
   frequency matches the plus-strand allele's.
5. **Which allele is the effect allele.** GWAS and polygenic-score sources name
   an effect allele that may be the reference allele, the common allele, or given
   on the other strand (`variant.py gwas` shows it as the paper reported it).
   State the allele, its frequency, and the number of copies the person has.
6. **Build.** Consumer arrays are GRCh37; sequencing files and most current
   databases are GRCh38. Positions are only meaningful within one build:
   `variant.py info` and `positions` give both, `genome.py info` gives the
   file's. Sequencing genotypes print as `T/C` with the reference allele known;
   arrays print `CT`, sorted.
7. **Merged and multi-allelic rsIDs.** `variant.py info` follows merged rsIDs and
   lists every alternate allele separately, each with its own ClinVar status. Make
   sure the allele the person carries is the allele the paper is about.
8. **Indels.** In a VCF an insertion or deletion is written starting one base
   before the change, often padded with surrounding repeat sequence, and the
   same change can be written at several positions in a repeat. Look at the
   records around the position, compare the actual sequence change, and say when
   you could not match it with confidence. 23andMe files show indels only as
   `D`/`I`, and `i`-numbered internal IDs have no public definition: report those
   as uninterpreted.
9. **X, Y and MT** are a single letter in males in 23andMe files and a doubled
   letter in AncestryDNA files. One copy is the whole genotype there.

## Interpreting what it means

- **Frequency first.** A variant carried by 1 person in 100 cannot be the sole
  cause of a condition affecting 1 in 5,000. `variant.py info` prints gnomAD
  frequencies per allele.
- **ClinVar is per condition and per submitter group.** Read the review status:
  `practice_guideline` and `reviewed_by_expert_panel` are strong,
  `criteria_provided_multiple_submitters_no_conflicts` is good,
  `criteria_provided_single_submitter` is one lab's view, and
  `no_assertion_criteria_provided` is an unreviewed claim. "Pathogenic" for a
  recessive condition means two copies; one copy is carrier status.
- **Sequencing is much more reliable than an array, and still not a clinical
  report.** A 30x consumer genome calls most single-base variants well, but check
  the depth and quality printed with the call, distrust regions that have a
  near-identical copy elsewhere (CYP2D6, PMS2, SMN1, HLA), and remember that
  larger deletions and duplications are in the separate `*.cnv.vcf.gz` and
  `*.sv.vcf.gz` files, which these scripts do not read. Confirm anything that
  matters in an accredited lab.
- **Rare variants on arrays are usually false.** In UK Biobank, only 16% of very
  rare (<0.001%) heterozygous chip calls were confirmed by sequencing, and for
  BRCA1/2 a positive chip result was right 4.2% of the time (Weedon 2021, BMJ,
  PMID 33589468). In a clinical lab's series, 40% of variants from consumer raw
  data were false positives (Tandy-Connor 2018, PMID 29565420). Common variants
  are called accurately (>99%). So: a rare, serious finding from an array is a
  reason to ask for a clinical test, and nothing more.
- **In-silico scores (CADD, REVEL, AlphaMissense, SIFT, PolyPhen)** estimate
  whether a protein change is disruptive, not whether it causes disease. They rate
  the common, harmless MTHFR variant above as "likely pathogenic / deleterious".
  They never outweigh frequency or ClinVar.
- **GWAS associations** are small average effects across a population, mostly
  measured in people of European ancestry. One SNP rarely changes an individual's
  risk meaningfully; say the effect size, not just "associated with".
- **A single paper is a hypothesis.** Use `variant.py papers` and the
  `health-research` skill to see whether the finding was replicated.

## Writing it up

Give the rsID, gene, position and build, the plus-strand genotype as in the file
(with depth for sequencing), the allele of interest and how many copies, the
frequency, the evidence and its strength, and the limits above that apply. For
anything clinically significant, the next step is confirmation by an accredited
lab and, ideally, a genetic counsellor.

Follow the research protocol in `AGENTS.md`: write a dated entry in the person's
`research/log/` (question, method including searches that found nothing, findings
with their sources, source quality), update the `research/hypotheses/` and
`research/treatments/` pages the findings bear on, and put anything the family
should see in `research/inbox.md`. General findings that aren't about one person
go in `knowledge/`. Never write a finding into a record file (`conditions/`,
`medications/`, `therapies/`, `symptoms/`): propose the change in the inbox.

## Sources behind the scripts

Tested 2026-11-16; `references/apis.md` has the endpoints, the ones that are
dead, and the checks to rerun when something breaks.
