Documentation for the repository's structure and file formats. It is also the schema: `tools/fh.py check` reads these files and verifies that `people/` and `knowledge/` match them.

## Layout

- [people/](people/README.md): how each `people/<Name>/` folder is organized, one doc file per kind of file. Each folder is its own git repository (AGENTS.md, "Repositories"); the schema for all of them lives here.
- [knowledge.md](knowledge.md): the shared `knowledge/` notes.
- Agent rules, including the research protocol: [AGENTS.md](../AGENTS.md).
- Data stored outside git: [DATA.md](../DATA.md).

There are no README files inside the individual people folders. A doc file here describes the matching path in every person's folder: `docs/people/symptoms.md` describes `people/*/symptoms/`.

## Principles

- **Records and research are separate.** Record files (`info`, `goals`, `conditions`, `symptoms`, `medications`, `therapies`, `experiments`, `visits`, `journal`, `data`) hold only what the family or a clinician has said, or what was measured. Everything an agent infers goes under `research/` or `knowledge/`. See the research protocol in AGENTS.md.
- **Dates live where they apply.** Any record can end with a `## History` section of dated bullets (below). The per-person `timeline.md` is generated from them, as a lookup; never edit it.
- **Say where a fact came from when it isn't the family's own report**, inline: `(Dr. Lee, 2026-03)` or `(measured at home)`.
- **Links are relative markdown links**, or `links` fields in frontmatter. The checker verifies they resolve.
- **File names** are lowercase kebab-case (`lower-back-pain.md`). Visits and research log entries are `YYYY-MM-DD-short-title.md`.
- **Summaries.** A record's `name` field is its one-line summary. Markdown files without frontmatter start with a summary paragraph.

## History sections

```markdown
## History

- 2026-09-23: Started at 10mg. RX# 0000000
- 2026-10: Dose raised to 20mg
- 2023: Largely resolved
```

Each bullet is `- DATE: text`, where the date is `YYYY-MM-DD`, `YYYY-MM` or `YYYY` (use the precision you actually know). Keep bullets oldest first. Continuation lines are indented two spaces. Bullets are copied into `timeline.md`, and `build` rewrites their relative links to work from there, so link as you would anywhere else in the file. Record changes here (a dose change, a new prescription, a symptom getting worse) instead of rewriting the old text, so the past stays visible.

## Checks

```bash
python3 tools/fh.py check   # validate everything; run before every commit
python3 tools/fh.py build   # regenerate summary.md, timeline.md and data/labs/summary.md
```

`check` verifies that:

- every file under `people/` and `knowledge/` is described by exactly one doc file here
- frontmatter has the required fields, no unknown fields, and valid values
- file names, required sections, History bullets and CSV columns follow the rules
- every relative link in every markdown file resolves
- every original in `data/documents/` has a row in `data/documents.csv`, and each row's file and records exist
- the generated `summary.md` and `timeline.md` are up to date

It needs Python 3 with PyYAML (`python3-yaml`).

## Schema format

A doc file becomes a schema by starting with YAML frontmatter:

```yaml
---
applies_to: people/*/medications/*.md   # * matches within one folder, ** across folders
fields:                                 # frontmatter the file must have; omit for files without frontmatter
  name: string                          # required
  status: [active, paused]              # required, one of these values
  dose?: string                         # optional (trailing ?)
filename: kebab                         # kebab (default), date-slug or any
sections: [Design, Result]              # required "## " headings
allowed_sections: [Active, Low priority] # if set, only these "## " headings may appear
generated: true                         # written by fh.py build; contents not checked
columns: [date, test, value]            # CSV files: the exact header
required_columns: [date, test]          # CSV columns that can't be empty
date_columns: [date]                    # CSV columns holding YYYY-MM-DD dates
column_values: {kind: [lab, imaging]}   # CSV columns limited to these values
---
```

Field types: `string`, `int`, `bool`, `date` (`YYYY`, `YYYY-MM` or `YYYY-MM-DD`), `strings` (a list), `links` (a list of paths relative to the person's folder, each of which must exist), or a list of allowed values.

To add a new kind of file, add a doc file with an `applies_to` pattern and describe the format below the frontmatter. To add a field, add it to the doc file's `fields`.
