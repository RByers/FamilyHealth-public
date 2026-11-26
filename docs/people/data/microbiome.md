---
applies_to: people/*/data/microbiome/*.csv
columns: [taxon, abundance, category]
required_columns: [taxon, abundance]
---
Documents the `people/*/data/microbiome/` directory, which holds the microbes a stool (gut microbiome) test detected: one CSV file per test, one microbe per row.

**One file per test**, named `YYYY-MM-DD-service.csv` with the date the sample was collected and the testing service in kebab case: `2026-01-15-example-service.csv`. Unlike [labs/](labs.md), results aren't kept per marker: a microbiome report lists hundreds of microbes, and different services name and group them differently, so one test's list stays together as the service printed it.

Columns:

- `taxon`: the microbe's name exactly as printed, including suffixes such as `Blautia_A wexlerae_A` or placeholder names such as `CAG-41 sp900066215`. Don't correct or merge names; two rows with similar names are different entries in the service's database
- `abundance`: relative abundance in percent of the sample, as printed, without the `%`
- `category`: the service's own label for the microbe (Tiny Health: `Beneficial`, `Variable`, `Unfriendly` or `Unknown`), exactly as printed. Empty when the report doesn't print one in text (Tiny Health labels only its top 20 species in words; the rest only by colour)

Rows are in the report's order, which is usually by abundance, highest first.

This file holds only the species list. The report's other results (its scores, functional metrics, flagged microbes and the service's interpretation) go in the visit note for the test ([../visits.md](../visits.md)), and the report itself in [documents/](documents.md). A report with no species list in text needs no file here.
