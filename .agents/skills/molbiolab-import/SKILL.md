---
name: molbiolab-import
description: Import a family member's respiratory infection results (home-lab PCR tests and sequencing of nasal swabs) from the MolBioLab repository into people/<Name>/data/infections.csv. molbiolab.py reads MolBioLab's samples.csv, pathogens.csv and species.csv, reports new samples and results MolBioLab has since revised, and with --write updates the file. Use when asked to import or refresh infection, cold, virus, PCR or sequencing results, when MolBioLab has new samples for someone, or when asked which infections a person has had.
---

MolBioLab (github.com/RByers/MolBioLab, the family's molecular biology lab) swabs family members
when they're sick, runs PCR assays and sequences what it finds to type it. Its `data/` folder is
the authoritative record; this repository keeps a per-person copy in `data/infections.csv`,
format in `docs/people/data/infections.md`. Read MolBioLab's `data/samples.md` and
`data/pathogens.md` when a column's meaning matters.

## Import or refresh

```
python3 .agents/skills/molbiolab-import/molbiolab.py Sam            # report only
python3 .agents/skills/molbiolab-import/molbiolab.py Sam --write
python3 tools/fh.py build && python3 tools/fh.py check
```

- The script fetches MolBioLab's `origin/main` itself, with a read-only deploy key
  (`~/.ssh/deploy-RByers-MolBioLab`, `--key` for another), into a temporary sparse clone holding
  only `data/samples.csv`, `pathogens.csv` and `species.csv`, and deletes it afterwards. Don't
  check MolBioLab out. It prints the commit it read; put that in the commit message.
  `--molbiolab <path>` reads a local checkout instead (tests use that).
- `--source` gives the name MolBioLab uses when it differs from the folder name. Only samples
  whose `Source` is the person alone are imported; pooled family swabs are listed and skipped.
- **CHANGED**: MolBioLab revised something (a genotype re-called, a doubtful result withdrawn, a
  note added). Its data wins: `--write` rewrites the row. MolBioLab's git history and the row's
  own notes keep what was there before. Mention revised identifications (`organism`, `type`,
  `positive`) to the operator.
- **GONE**: a stored sample MolBioLab no longer lists as the person's (relabelled or moved to
  another person). The script keeps the row and exits 1: ask the operator before deleting it.
- Don't edit `infections.csv` by hand. A wrong result is fixed in MolBioLab (its own workflow,
  in its own worktree) and re-imported.

## After importing

- The CSV is a record. What the results mean (how often the person gets sick, which viruses
  recur, how it relates to their conditions) is research: follow the research protocol in
  `AGENTS.md` and write it under `research/`.
- A new infection worth a clinician's attention (influenza or COVID-19 in someone with relevant
  conditions, a pathogen that isn't a common cold virus) goes in the person's
  `research/inbox.md`.

Tests: `nice -n 5 python3 -m unittest discover -s tests` (`tests/test_molbiolab.py`, with a
synthetic MolBioLab `data/` folder in `tests/fixtures/molbiolab/`).
