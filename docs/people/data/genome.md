---
applies_to: people/*/data/genome/*
filename: any
---
Documents the people/*/data/genome/ directory, which holds a person's raw genome sequencing results.

The `.vcf.gz` files are symlinks to read-only files on argus's protected drive, not in git, and
`SHA256SUMS` holds their checksums: see [DATA.md](../../../DATA.md).

Files keep the name the sequencing provider gave them. Those this was written for (30x whole genome
sequencing) are gzipped VCF 4.2 against the GRCh38.p13 reference:

- `*.snp-indel.genome.vcf.gz`: single nucleotide variants and small insertions and deletions, as a
  genome VCF (it also has records for the positions that match the reference)
- `*.sv.vcf.gz`: structural variants
- `*.cnv.vcf.gz`: copy number variants

Other providers' files may use another build (hg19/GRCh37) and name chromosomes `chr1`, `chr2`, ...

Check a file's build (`##contig` and `##reference` header lines) before using its positions with
any other file or database.

The `snp-lookup`, `genome-disease-screen` and `pharmacogenomics` skills in `.agents/skills/` read
the `snp-indel` file. Nothing reads the structural and copy number files yet (TODO.md). Read
SECURITY.md before working with these files.

## Querying

Use bcftools from MolBioLab's `seq` environment ([AGENTS.md](../../../AGENTS.md), "Analysis
tools"). Two things to know about the these files:

- Chromosomes are named `1`, `2`, ... `X`, without a `chr` prefix. A region written `chr7:...`
  matches nothing and gives no error.
- There are no index files, and none can be written beside the read-only data. Write the index to
  a scratch directory and name it after `##idx##`:

  ```bash
  S="micromamba run -n seq"
  $S bcftools index -t -o "$TMP/snp.tbi" "$VCF"
  $S bcftools view -H -r 7:117480000-117670000 "$VCF##idx##$TMP/snp.tbi"
  ```
