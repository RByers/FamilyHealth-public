---
name: drug-info
description: Look up authoritative information on a medication or supplement (official label text, drug class and mechanism, the Canadian product and its monograph) and check a medication list for interactions that the labels themselves state. drug.py queries openFDA, RxNorm and Health Canada's Drug Product Database. Use when asked what a drug is for, its side effects, warnings or dosing limits, whether two or more of a person's medications or supplements interact, or to review a person's whole medication list before a doctor or pharmacist visit.
---

`.agents/skills/drug-info/drug.py` (stdlib only, run from the repo root). It sends
drug names only. Each person's list is in `people/<Name>/medications/`; those
files are records, so findings go in the person's `research/` folder (the
research protocol in `AGENTS.md`), and an interaction that looks dangerous goes
at the top of `research/inbox.md` marked **URGENT**.

This skill supports a conversation with a pharmacist or prescriber. It does not
replace one, and nothing it finds is a reason to start, stop or change a medicine.

## Looking up one drug

```
python3 .agents/skills/drug-info/drug.py label sertraline                       # which sections exist
python3 .agents/skills/drug-info/drug.py label sertraline --section boxed_warning --section drug_interactions
python3 .agents/skills/drug-info/drug.py classes sertraline                     # ATC class, mechanism
python3 .agents/skills/drug-info/drug.py canada lipitor                         # or --din <DIN>
```

- Use the **generic (ingredient) name**. Canadian brands (such as Lipitor)
  are not in the US data: `canada` gives the ingredient, then use that.
- `label` is the US prescribing information, picked as the newest
  single-ingredient label. The Canadian product monograph is the authority for a
  product sold in Canada and can differ (indications, dose limits): `canada`
  prints its PDF link. Quote label text; don't paraphrase doses or warnings.
- Label adverse-reaction tables give rates from trials. `drug.py faers` gives
  counts of spontaneous reports, which have no denominator and prove no
  causation: use it only to answer "has this ever been reported", and say so.
- Plain-language pages: MedlinePlus drug pages. Breastfeeding: LactMed. Liver
  injury: LiverTox (both on NCBI Bookshelf, which blocks automated fetches: ask
  the person to open them).

## Supplements

Supplements have no official label of this kind, and `label` will either find
nothing or find an unrelated prescription product with the same ingredient
(magnesium sulfate injection): check the product name it prints. For evidence,
use the `health-research` skill (PubMed; NIH Office of Dietary Supplements fact
sheets, which block automated fetches). The NIH supplement label database
(`https://api.ods.od.nih.gov/dsld/v9/search-filter?q=...`) tells you what is in a
named product. The drug's own label is the best free source on a
drug-supplement interaction (for example, minerals reducing absorption).

## Checking interactions

There is no free interaction-checker API: NLM's was discontinued in January 2024,
DrugBank's data is licensed, and the consumer checkers (drugs.com, Medscape)
forbid scraping. What remains is defensible if its limits are stated:

1. **What the labels say about each other.**
   ```
   python3 .agents/skills/drug-info/drug.py interactions warfarin ibuprofen simvastatin clarithromycin
   ```
   For every ordered pair it searches one drug's label (warnings,
   contraindications, interactions, pharmacology) for the other drug's name and
   class names, and prints the sentences. Matching is literal, and labels speak
   in classes ("NSAIDs", "CYP3A4 inhibitors", "drugs that prolong the QT
   interval", "serotonergic drugs"), so add the words each drug goes by:
   `--term ibuprofen=NSAID --term clarithromycin=macrolide,CYP3A4`.
2. **Read each drug's full `drug_interactions` and `contraindications`
   sections** for the classes it names, and check whether anything else on the
   list belongs to them (`drug.py classes`, and the label's own
   `clinical_pharmacology` for which enzymes clear it).
3. **Check the mechanisms that labels state only in general terms.** For each,
   find the supporting sentence in a label before reporting it:
   - one drug inhibits or induces the enzyme that clears another (CYP2D6, CYP2C19,
     CYP3A4, CYP2C9, CYP1A2). FDA's table of substrates, inhibitors and inducers
     is the reference list;
   - two or more serotonergic drugs;
   - two or more QT-prolonging drugs, especially with low potassium or magnesium
     (CredibleMeds keeps the reference lists; registration required);
   - added bleeding risk (antiplatelets, anticoagulants, NSAIDs);
   - opposing or added effects on heart rate and blood pressure;
   - added sedation, or added anticholinergic load (sedating antihistamines with
     other such drugs);
   - absorption (one drug reducing another's uptake).
4. **Report a table**: pair, what the source says (quoted, with the label's date
   and link), and the basis: *label states it*, *inferred from mechanism*, or
   *nothing found in the sources checked*.

Always say:

- "Nothing found" means these sources do not mention it. It never means safe.
  Interaction checkers disagree with each other, labels are incomplete, and
  supplements are barely covered.
- Whether an interaction matters depends on dose, timing, age, kidney and liver
  function, and genotype (the `pharmacogenomics` skill). Many listed interactions
  are managed deliberately by the prescriber.
- Take the list to a pharmacist, who has a full interaction database and the
  complete profile, before drawing conclusions.

For older adults, also consider the AGS Beers Criteria and anticholinergic
burden scales (published tables, no API).
