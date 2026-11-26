This repository contains tools for agentic analysis and management of healthcare for a family.

This is the public version: the tools, schema and agent skills, with no personal records. Each person's records live in a separate private repository checked out at `people/<Name>/` (see "Repositories" in [AGENTS.md](AGENTS.md)), so `people/` is empty here. Names in examples are invented. [DISCLOSURE.md](DISCLOSURE.md) describes the system as a whole. It is licensed for noncommercial use under the PolyForm Noncommercial License 1.0.0, except `DISCLOSURE.md` (CC BY 4.0) and the AlphaGenome skill's `upstream/` folder (Google's own licences): see [LICENSE](LICENSE).

Goals:
 - Collect health information in one place, such as for easy lookup during doctor visits
 - Enable hypothesis generation of potential causes of health issues for discussion with doctors and other healthcare practitioners
 - Manage the tracking of casual experiments to test different treatment ideas

Layout:
 - `people/`: one folder per person, holding their records (conditions, symptoms, medications, visits, data) and the agent research about them. Start with a person's generated `summary.md`.
 - `knowledge/`: research notes that aren't about one person.
 - `docs/`: the structure and file formats, which `tools/fh.py` enforces. Start at [docs/README.md](docs/README.md).
 - `tools/fh.py`: `check` validates the data, `build` regenerates each person's summary and timeline. `tools/alphagenome-env.yml` is the environment for the `alphagenome` skill.
 - `.agents/skills/`: agent skills and their scripts for literature research, genome lookups and medication checks ([README](.agents/skills/README.md)).
 - [SECURITY.md](SECURITY.md): privacy and security rules. [TODO.md](TODO.md): larger projects not yet done.
 - [AGENTS.md](AGENTS.md): rules for agents, including the research protocol.
 - [DATA.md](DATA.md): data stored outside git.

Each directory's purpose is documented in its README.md, or for the folders inside `people/<Name>/` in the matching file under `docs/people/`. Record files start with YAML frontmatter whose `name` is the one-line summary; other markdown files start with a summary paragraph.
