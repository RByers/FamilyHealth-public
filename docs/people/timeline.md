---
applies_to: people/*/timeline.md
generated: true
---
Documents the `people/*/timeline.md` file, a generated chronological list of every dated entry in the person's files.

Written by `python3 tools/fh.py build`; never edit it. Dates are recorded where they apply, and this file only collects them for lookup:

- `## History` bullets in any of the person's files
- visits and journal entries (the date in the file name)
- experiment `start` and `end` dates
- lab results (one line per date and lab in `data/labs/`)
- infections (one line per illness with an identified organism in `data/infections.csv`, at its first sample)
