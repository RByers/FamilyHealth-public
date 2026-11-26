#!/usr/bin/env python3
"""Import a person's respiratory PCR results from MolBioLab into people/<Name>/data/infections.csv.

    python3 .agents/skills/molbiolab-import/molbiolab.py <Name> [--source <MolBioLab name>]
                                                         [--molbiolab <checkout>] [--key <file>] [--write]

Contacts github.com (ssh, read-only deploy key). Standard library plus the git command; run
from the repo root.

Reads MolBioLab's data/samples.csv, data/pathogens.csv and data/species.csv, fetched from
GitHub's origin/main into a temporary sparse, blobless clone (only those three files are
downloaded; the clone is deleted afterwards), or from a local checkout with --molbiolab,
and builds one row per sample whose `Source` is exactly the person
(pooled family samples are skipped and listed). The format is docs/people/data/infections.md.

Without --write it only reports what would change: NEW samples, CHANGED rows (MolBioLab
revised a result, column by column), and stored rows MolBioLab no longer has (GONE). With
--write it writes the file, adding and updating rows. A GONE row is never deleted: it is
reported and the script exits 1 so the operator can decide. Exit 0 otherwise.
"""
import argparse
import csv
import datetime
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
REMOTE = "git@github.com:RByers/MolBioLab.git"
DEFAULT_KEY = "~/.ssh/deploy-RByers-MolBioLab"
FILES = ["samples.csv", "pathogens.csv", "species.csv"]
COLUMNS = ["date", "sample", "episode", "day", "symptoms", "prior", "organism", "type",
           "positive", "negative", "sequencing", "notes"]


def fetch(key, remote=REMOTE):
    """Fetch FILES from the remote's default branch into a new temp dir laid out like a checkout.

    Returns (tempdir object, commit hash). Keep the tempdir alive while reading."""
    key = os.path.expanduser(key)
    if not os.path.exists(key):
        sys.exit(f"deploy key {key} not found (--key, or --molbiolab for a local checkout)")
    env = dict(os.environ, GIT_SSH_COMMAND=f"ssh -i {key} -o IdentitiesOnly=yes -o BatchMode=yes")
    tmp = tempfile.TemporaryDirectory(prefix="molbiolab-")
    repo = os.path.join(tmp.name, "r")

    def git(*args):
        r = subprocess.run(["git", *args], cwd=repo if os.path.isdir(repo) else tmp.name, env=env,
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"git {args[0]} failed: {r.stderr.strip()}")
        return r.stdout.strip()

    git("clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", remote, repo)
    git("sparse-checkout", "set", "--no-cone", *[f"/data/{f}" for f in FILES])
    git("checkout", "-q")
    return tmp, git("rev-parse", "HEAD")


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def iso_date(text):
    """MolBioLab's `M/D/YYYY` or `M/D/YY`, optionally followed by a time -> (YYYY-MM-DD, time)."""
    day, _, time = text.strip().partition(" ")
    m, d, y = day.split("/")
    y = int(y) + (2000 if len(y) == 2 else 0)
    return datetime.date(y, int(m), int(d)).isoformat(), time.strip()


def clean(text):
    """Collapse whitespace, including the newlines some MolBioLab cells contain."""
    return " ".join((text or "").split())


def sequencing_text(p):
    parts = []
    if p.get("Sequenced"):
        parts.append("run " + ", ".join(clean(p["Sequenced"]).split()))
    if p.get("Closest"):
        closest = f"closest {p['Closest']}"
        if p.get("Closest Identity"):
            closest += f" {p['Closest Identity']} identity"
        if p.get("Location"):
            closest += f" ({clean(p['Location'])})"
        parts.append(closest)
    return "; ".join(parts)


def sort_key(row):
    """Oldest first; samples taken the same day in label order (S9 before S10)."""
    num = row["sample"].lstrip("S")
    return row["date"], int(num) if num.isdigit() else 0, row["sample"]


def build(lab, source):
    """Return (rows sorted by date, pooled sample labels skipped)."""
    data = os.path.join(lab, "data")
    samples = read_csv(os.path.join(data, "samples.csv"))
    pathogens = {p["Sample"]: p for p in read_csv(os.path.join(data, "pathogens.csv"))}
    species = {s["Species"]: s["Name"] for s in read_csv(os.path.join(data, "species.csv"))}
    rows, pooled = [], []
    for s in samples:
        names = [n.strip() for n in s["Source"].split(",")]
        if source not in names:
            continue
        if names != [source]:
            pooled.append(s["Label"])
            continue
        date, time = iso_date(s["Date"])
        episode = s.get("Cold", "").strip()
        # pathogens.csv files each identification against the episode's primary sample.
        p = pathogens.get(episode) or pathogens.get(s["Label"]) or {}
        primary = p.get("Sample") == s["Label"]
        notes = [clean(s.get("Note"))]
        if time:
            notes.insert(0, f"collected {time}")
        if primary and p.get("Notes"):
            notes.append("Typing: " + clean(p["Notes"]))
        rows.append({
            "date": date,
            "sample": s["Label"],
            "episode": episode,
            "day": s.get("Day", "").strip(),
            "symptoms": clean(s.get("Symptoms")),
            "prior": s.get("Prob", "").strip(),
            "organism": species.get(p.get("Species", ""), p.get("Species", "")),
            "type": clean(p.get("Type")),
            "positive": clean(s.get("Confirmed+")).rstrip(","),
            "negative": clean(s.get("Negative")).rstrip(", ").rstrip(","),
            "sequencing": sequencing_text(p) if primary else "",
            "notes": "; ".join(n for n in notes if n),
        })
    rows.sort(key=sort_key)
    return rows, pooled


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("person", help="folder name under people/")
    ap.add_argument("--source", help="name in MolBioLab's Source column (default: the folder name)")
    ap.add_argument("--molbiolab", help="read a local MolBioLab checkout instead of fetching from GitHub")
    ap.add_argument("--key", default=DEFAULT_KEY, help="read-only deploy key (default: %(default)s)")
    ap.add_argument("--write", action="store_true", help="write the file (default: report only)")
    a = ap.parse_args()

    person_dir = os.path.join(ROOT, "people", a.person)
    if not os.path.isdir(person_dir):
        sys.exit(f"no folder people/{a.person}")
    if a.molbiolab:
        tmp, lab = None, a.molbiolab
    else:
        tmp, commit = fetch(a.key)
        lab = os.path.join(tmp.name, "r")
        print(f"MolBioLab origin/main {commit[:10]}")
    try:
        rows, pooled = build(lab, a.source or a.person)
    finally:
        if tmp:
            tmp.cleanup()
    out = os.path.join(person_dir, "data", "infections.csv")
    stored = {r["sample"]: r for r in read_csv(out)} if os.path.exists(out) else {}
    new = {r["sample"]: r for r in rows}

    for r in rows:
        old = stored.get(r["sample"])
        if old is None:
            print(f"NEW {r['sample']} {r['date']} {r['organism'] or '-'} {r['type']}".rstrip())
        else:
            for c in COLUMNS:
                if old.get(c, "") != r[c]:
                    print(f"CHANGED {r['sample']} {c}: {old.get(c, '')!r} -> {r[c]!r}")
    gone = [k for k in stored if k not in new]
    for k in gone:
        print(f"GONE {k}: stored but no longer in MolBioLab as {a.source or a.person}'s; kept")
    if pooled:
        print(f"skipped pooled family samples: {', '.join(pooled)}")
    print(f"{len(rows)} samples, {sum(1 for r in rows if r['organism'])} with an identified organism")

    if a.write:
        keep = [stored[k] for k in gone]
        final = sorted(rows + keep, key=sort_key)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
            w.writeheader()
            for r in final:
                w.writerow({c: r.get(c, "") for c in COLUMNS})
        print(f"wrote {os.path.relpath(out, ROOT)}")
    elif any(k not in stored or stored[k] != {c: new[k][c] for c in COLUMNS} for k in new):
        print("dry run: rerun with --write to apply")
    return 1 if gone else 0


if __name__ == "__main__":
    sys.exit(main())
