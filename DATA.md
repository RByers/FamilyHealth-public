Lists the data of this project that lives outside git, on argus's protected drive.

Rules for the drive: `~/projects/argus-config/dataretention.md`.

| Path in the repo | Class | Holds |
|---|---|---|
| `people/*/data/genome/*.vcf.gz` | permanent-large | raw genome sequencing results (docs/people/data/genome.md) |
| `people/*/data/documents/*` (larger files only) | permanent-large | original medical documents over the size limit in docs/people/data/documents.md; the `records-import` skill adds them |
| `people/*/data/health-connect/*.json` | permanent-large | raw Health Connect exports from the phone (docs/people/data/health-connect.md); the `health-connect-import` skill adds them |

## How it's stored

Each file is at `/protected/permanent/<account>/projects/FamilyHealth/<path in the repo>`, where
`<account>` is the account that owns that person's repository (`<name>-health`: `sam-health` for
Sam, `alex-health` for Alex), whichever account adds it; `tools/protected.py` works this out for
the `records-import` and `health-connect-import` skills. Other accounts can read the files but not
change them. alex-health can also add files to Sam's folder, through a group that can write it:
see argus-config `dataretention.md`, "Adding a user". The repo holds an absolute symlink to each
file at its path. A path under `people/<Name>/` belongs to that person's own repository
(AGENTS.md, "Repositories"), so its symlink and `SHA256SUMS` are committed there.

- **The symlinks are committed**, so every clone and worktree on argus gets them. This departs
  from dataretention.md ("Don't commit the symlink") on purpose: analysis only happens on argus.
  Anywhere else the links dangle.
- **The files are read-only** (mode 444, in a directory its owner can't write, though a group
  sharing it may): raw data is never modified,
  and `permanent/` keeps every version forever anyway. Derived files (indexes, filtered subsets)
  don't go there; write them elsewhere.
- **Each directory of links has a `SHA256SUMS`** in git. Check the files with
  `sha256sum -c SHA256SUMS` from that directory.

## Adding a file

```bash
D=people/Sam/data/genome                                        # directory in the repo
T=/protected/permanent/sam-health/projects/FamilyHealth/$D     # under the repo's owning account
mkdir -p "$T" "$D"
[ -O "$T" ] && chmod u+w "$T"
cp --update=none --preserve=timestamps ~/newfile.vcf.gz "$T"/
chmod 444 "$T"/newfile.vcf.gz
[ -O "$T" ] && { [ -g "$T" ] && chmod u-w "$T" || chmod a-w "$T"; }
ln -s "$T/newfile.vcf.gz" "$D"/
(cd "$D" && sha256sum newfile.vcf.gz >> SHA256SUMS)
```

Only the directory's owner can chmod it; another account adding through the group leaves its mode
alone. A shared directory (setgid) keeps its group write. `tools/protected.py` (`keep`) does the same for the skills.
