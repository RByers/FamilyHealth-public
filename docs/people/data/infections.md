---
applies_to: people/*/data/infections.csv
columns: [date, sample, episode, day, symptoms, prior, organism, type, positive, negative, sequencing, notes]
required_columns: [date, sample]
date_columns: [date]
---
Documents the `people/*/data/infections.csv` file, which lists the person's respiratory swabs tested by PCR in the family's home lab (MolBioLab, github.com/RByers/MolBioLab) and what was found in them: one row per sample, oldest first. Samples that found nothing are kept too, so the file also shows which illnesses were tested and came back negative.

The file is a copy of MolBioLab's `data/samples.csv` and `data/pathogens.csv`, which are the authoritative record and say more (Cq values per assay, melt curves, the experiment notes). Their companion `.md` files explain each column in full. Don't edit rows by hand: change MolBioLab, then re-import with the `molbiolab-import` skill (`.agents/skills/molbiolab-import/`), which rewrites rows that MolBioLab has since revised.

Columns:

- `date`: when the swab was collected, `YYYY-MM-DD`
- `sample`: MolBioLab's sample label (`S81`), unique in the file. Rows are matched on it when re-importing
- `episode`: the sample label MolBioLab uses as the illness episode's ID (its `Cold` column). Samples with the same value are the same illness. Empty when no episode was tracked
- `day`: days since symptoms of that episode began; `0` is the day they started
- `symptoms`: how the person felt at collection, as the lab recorded it
- `prior`: 0-10, how likely the person thought it was, before any test, that they had a respiratory infection (MolBioLab's `Prob`); 10 means a rapid test was already positive. Not a severity score
- `organism`: what was identified in the episode, by MolBioLab's species name (`Rhinovirus A`). Filled on every sample of an episode that has an identification, because the identification belongs to the illness. Empty when nothing was identified
- `type`: the subtype, genotype or lineage (`HRV-A44`, `RSVB`, `PQ.2.8.1`), when typed
- `positive`: the assays that were positive on this sample, as the lab wrote them, with the PCR cycle threshold (Cq) in brackets: lower means more virus. A trailing `?` marks a result the lab doubts
- `negative`: the assays or panels that found nothing on this sample
- `sequencing`: for the sample sequenced to type the episode: the sequencing run, and the closest public sequence with its identity and where and when it was collected
- `notes`: the lab's notes on the sample, then (after `Typing:`) its notes on the identification

What an infection pattern means (frequency, which viruses recur) is research, not record: it goes in the person's `research/` folder.
