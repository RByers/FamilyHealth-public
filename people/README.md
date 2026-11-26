All the person-specific health data and research, one directory per person.

Each directory is a separate git repository, `FamilyHealth-<Name>`, so that access can be granted per person, and this repository ignores them: see "Repositories" in [../AGENTS.md](../AGENTS.md). A checkout has only the people its account can read; `python3 tools/fh.py clone <Name>` adds one.

The structure inside each folder is documented in [../docs/people/README.md](../docs/people/README.md) and checked by `python3 tools/fh.py check`. The folders have no README files of their own.
