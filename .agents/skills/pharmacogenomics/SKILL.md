---
name: pharmacogenomics
description: Work out whether a person's genes are relevant to a medication they take or may be offered, using CPIC guidelines, and what their genotype file does and does not show for those genes. pgx.py lists gene-drug pairs with evidence levels, CPIC's prescribing recommendations per metaboliser phenotype, star-allele definitions, and the allele-defining variants present in a 23andMe/AncestryDNA/VCF file. Use when asked about drug-gene interactions, metaboliser status (CYP2D6, CYP2C19, CYP2C9 and others), why a drug might work poorly or cause side effects for genetic reasons, or whether pharmacogenomic testing is worth requesting.
---

`.agents/skills/pharmacogenomics/pgx.py` (stdlib only, run from the repo root).
Definitions and recommendations are fetched live from CPIC, the Clinical
Pharmacogenetics Implementation Consortium, so nothing here goes stale silently.
Only gene and drug names are sent; the genotype file is read locally.

Nothing this skill produces is a reason to start, stop or change a medicine or
dose. Its useful outputs are: "this drug has a well-evidenced gene interaction, so
a clinical pharmacogenomic test is worth asking about", and "here is what to tell
the prescriber or pharmacist".

## Steps

1. **Which genes matter for the drug?**
   ```
   python3 .agents/skills/pharmacogenomics/pgx.py pairs --drug sertraline
   ```
   Only CPIC level **A** or **B** pairs count as actionable. Level C and D mean
   the evidence does not support changing prescribing: report them as "no
   guidance", not as a finding. No row means CPIC has not assessed the drug; it
   does not mean genes are irrelevant. FDA labels and the Dutch DPWG sometimes
   cover drugs CPIC does not (FDA's Table of Pharmacogenetic Associations lists
   some drugs that CPIC has not assessed); read the
   label's own text with the `drug-info` skill.
2. **What does CPIC recommend, per phenotype?**
   ```
   python3 .agents/skills/pharmacogenomics/pgx.py recs sertraline
   ```
   Quote the recommendation and its strength (Strong, Moderate, Optional) with
   the guideline link. Don't paraphrase doses.
3. **What does the genotype file show?**
   ```
   python3 .agents/skills/pharmacogenomics/pgx.py check <file> CYP2C19 CYP2C9
   python3 .agents/skills/pharmacogenomics/pgx.py alleles CYP2C19      # the definitions
   ```
   `check` lists the allele-defining variants the file contains, how many of the
   gene's defining positions the file has data for, and which altered-function
   alleles it says nothing about. For a GRCh38 sequencing file it matches
   single-base positions by coordinate and counts reference blocks as reference;
   alleles defined by an insertion, deletion or repeat are not evaluated. For an
   array it matches by rsID.

## What `check` does not do, and why

It does not output a diplotype (`*1/*2`) or a metaboliser status, on purpose:

- **Untested is unknown, not normal.** Star-allele logic defines `*1` as "none of
  the variants found". An array that tests 4 of 40 positions would call nearly
  everyone `*1/*1`, a normal metaboliser, from missing data. Tools that do this
  on consumer files are the main source of wrong pharmacogenomic reports. A
  whole genome has data at most positions, but indel-defined alleles and phase
  still need a dedicated caller: PharmCAT is the standard one (TODO.md), and until
  it is set up, a diplotype is not something to state.
- **CYP2D6 cannot be resolved from SNP data.** Whole-gene deletion, duplication
  and hybrids with the CYP2D7 pseudogene decide the phenotype and are invisible
  to arrays and to ordinary variant calls from sequencing. Always report CYP2D6
  as unresolved, whatever variants show.
- **Phase.** Two variants may sit on one copy of the gene (one working copy left)
  or on both (none left). The file cannot tell.
- **HLA-B and HLA-A** alleles need HLA typing; **UGT1A1\*28** is a repeat length
  arrays do not measure; **G6PD** is X-linked (one copy in males).

What can be said from `check`: "the file shows one copy of rs4244285 A, the
variant that defines the no-function allele CYP2C19\*2; if confirmed, and if no
other variant is present, that corresponds to an intermediate metaboliser." With
the ifs. `https://api.cpicpgx.org/v1/diplotype?genesymbol=eq.CYP2C19&diplotype=eq.*1/*2`
maps a confirmed diplotype to CPIC's phenotype.

## Phenoconversion: the medication list matters as much as the genes

A drug that inhibits an enzyme makes a genetically normal metaboliser behave like
a poor one for every other drug that enzyme clears. Paroxetine and bupropion are
strong CYP2D6 inhibitors, and fluvoxamine strongly inhibits CYP2C19
(FDA's drug-interaction tables). So for anyone taking such a drug, the genotype
alone misdescribes them. For each gene in play, list the person's current
medicines that inhibit or induce that enzyme (labels via `drug-info`) next to the
genotype, and say that the net effect is not computed.

## Always include

- Consumer array genotypes are not clinical grade: confirm with an accredited
  pharmacogenomic test before anyone acts. A clinical test also covers the
  alleles and copy-number changes this cannot see.
- Genotype is one input beside age, kidney and liver function, other medicines
  and how the drug is actually working for the person.
- The date, and that CPIC data was fetched live.
- This is for a conversation with the prescriber or pharmacist. In Canada a
  community pharmacist can review the full medication profile.

Don't generate "nutrigenomic" advice (MTHFR and supplements, and the like): CPIC
has no guidance for supplements, and the evidence for acting on those genotypes
is poor.

Follow the research protocol in `AGENTS.md`: write a dated entry in the person's
`research/log/` (question, method including searches that found nothing, findings
with their sources, source quality), update the `research/hypotheses/` and
`research/treatments/` pages the findings bear on, and put anything the family
should see in `research/inbox.md`. General findings that aren't about one person
go in `knowledge/`. Never write a finding into a record file (`conditions/`,
`medications/`, `therapies/`, `symptoms/`): propose the change in the inbox.
