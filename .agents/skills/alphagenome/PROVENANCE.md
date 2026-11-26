Where the third-party parts of the alphagenome skill came from, and how they were vetted.

## Copied into this repo: `upstream/`

| | |
|---|---|
| Source | https://github.com/google-deepmind/science-skills, `skills/alphagenome_variant_impact_score/` |
| Commit | `370f8f33e5bb27dffe8289ea9bdec436686613ce` (2026-11-10) |
| Licence | Apache-2.0 for code, CC-BY 4.0 for other material (`upstream/LICENSE`, `upstream/SKILL_LICENSES.md`). Copyright Google LLC. |
| Files | `scripts/alphagenome_atlas_avi.py` (unmodified, sha256 `7c1a0b7b16d8b5bb...`), `pyproject.toml` (unmodified), `SKILL.md` renamed to `SKILL.upstream.md` so it is not loaded as a skill of its own |
| Changes | None to the files. `../SKILL.md` and `../ag.py` are ours and override the upstream instructions where they conflict with SECURITY.md. |
| Scanned | 2026-11-16 with `vet-untrusted-code/scan.py` (opus, bubblewrap): verdict **review**, nothing malicious or obfuscated |

What the scan flagged, and what was done about each:

- The script sends variants, regions and the API key to Google's AlphaGenome Atlas
  API, and its `annotate` mode uploads every variant in a VCF. *`ag.py` refuses
  `annotate`, caps `query`, and the jail cannot read the genome files.*
- It loads all of `~/.env` into its environment. *The jail has a throwaway HOME, so
  there is no `~/.env` to load; the key comes from `~/.secrets/FamilyHealth/`.*
- It fetches a URL from `ALPHAGENOME_GTF_PATH` if that is set to something that is
  not a local file. *`ag.py` passes a fixed, minimal environment without it.*
- It writes a cache under `~/.cache/alphagenome` and output files with no overwrite
  check. *Both are confined: the cache is `~/cache/alphagenome` (public GENCODE
  data), output goes to a fresh scratch directory.*
- The upstream SKILL.md tells agents to install `uv` by piping a script to a shell,
  to write keys to `~/.env`, and to attach an Atlas web link to every variant.
  *Not followed here; see "Where ... this file wins" in `../SKILL.md`.*

Not copied from the same repository, though scanned in the same run:
`alphagenome_single_variant_analysis` (live model predictions, plots, splicing
interpretation), `alphagenome_atlas_website_links`, `credentials`, `uv`. See TODO.md.

## Installed, not copied: the `fh-alphagenome` environment

`tools/alphagenome-env.yml`, installed from wheels only (`--only-binary=:all:`), so
no package build script ran at install. Versions on 2026-11-16: alphagenome 2.0.0,
grpcio 1.85.1, protobuf 7.36.2, numpy 2.5.5, pandas 2.3.3, polars 2.1.0, pyarrow
26.0.1, anndata 0.13.4, pysam 0.24.1, python-dotenv 1.2.4, tabulate 0.10.0.

- **`alphagenome` 2.0.0** (PyPI wheel sha256 `b76e97d69a806f19...`, Apache-2.0,
  Google DeepMind): its Python sources were scanned on 2026-11-16, verdict
  **review**, described as the genuine SDK with no exec, subprocess, credential
  reads or hidden hosts. It talks to `gdmscience.googleapis.com:443`. Its test
  files and generated protobuf modules were left out of the scan.
- **Its dependencies** (the scientific Python stack) were not scanned: they are too
  large for this method. That is why the code runs only inside `ag.py`'s jail,
  which was checked to hide `~/.ssh`, `~/.secrets`, `~/.claude`, `people/` and
  `/protected`, and to pass only `PATH`, `HOME`, locale and the key.

## Updating

`python3 .agents/skills/alphagenome/update_upstream.py` reports whether upstream
has changed the vendored files since the commit above. If it has, it downloads
the new versions to a scratch directory as inert bytes, runs the sandboxed scan
on them, and prints the diff and the copy commands; it changes nothing in the
repo itself. Read the diff, copy the files, and update the commit, hashes and
dates above. This is deliberately not a git submodule: a submodule would put all
40 upstream skills, with their instructions to agents, inside the tree, and
would need initialising in every worktree. Raise the `alphagenome` pin in `tools/alphagenome-env.yml` only
after scanning that release's wheel.
