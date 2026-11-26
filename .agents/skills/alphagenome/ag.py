#!/usr/bin/env python3
"""Run Google DeepMind's AlphaGenome Atlas script inside a sandbox.

    ag.py query "chr9:128225994:G>A" [more variants] [--include_track_info] [--format json]
    ag.py region --region chr9:128225990-128226000 [--min_phred 15] [-o scan.tsv]
    ag.py metadata --features | --scorers | --tracks --query GATA1
    ag.py gtf --gene CAPN3 --exons            (downloads 318 MB once; needs about 4.5 GB of memory)
    ag.py --help | ag.py query --help
    ag.py --check                             is the key, environment and sandbox in place?

Everything after the subcommand goes to upstream/scripts/alphagenome_atlas_avi.py unchanged.
Variants are GRCh38, 1-based, written chr:pos:ref>alt with the `chr` prefix.

What this wrapper is for (SECURITY.md rule 3):
  - The upstream script and its Python packages are third-party code. They run in a bubblewrap
    jail with a throwaway HOME: no access to people/, the genome files, ~/.secrets, ~/.ssh or
    ~/.claude. They get the API key, the arguments, a scratch directory and the network.
  - `annotate` (upload a VCF or variant table) is refused, because the jail can't read input files
    from outside its scratch directory; `query` takes at most MAX_QUERY variants. Sending a person's
    variants is allowed by policy (SECURITY.md rule 11); enabling `annotate` is a TODO.md item.
  - Output files (-o / --output) are written to the scratch directory this prints.

Hosts: gdmscience.googleapis.com (the variants or region queried, and the key);
storage.googleapis.com (GENCODE download for `gtf`; sends nothing of ours).
Key: one line in ~/.secrets/FamilyHealth/alphagenome_api_key (mode 600), from https://alphagenome.google/api
Environment: micromamba env fh-alphagenome (tools/alphagenome-env.yml).
"""

import os
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SCRIPT = os.path.join(HERE, "upstream", "scripts", "alphagenome_atlas_avi.py")
KEY_FILE = os.path.expanduser("~/.secrets/FamilyHealth/alphagenome_api_key")
ENV_PREFIX = os.environ.get("FH_ALPHAGENOME_ENV") or os.path.expanduser("~/micromamba/envs/fh-alphagenome")
CACHE = os.path.expanduser("~/cache/alphagenome")          # public reference data only (GENCODE)
HIDDEN = ("/home", "/root", "/run/user", "/tmp", "/var/tmp", "/mnt", "/media", "/srv", "/protected")
ALLOWED = ("query", "region", "metadata", "gtf")
NEEDS_KEY = ("query", "region", "metadata")
MAX_QUERY = 25


def read_key():
    try:
        st = os.stat(KEY_FILE)
    except OSError:
        return None, (f"no API key at {KEY_FILE}\n"
                      "  Get a free key (non-commercial use) at https://alphagenome.google/api, then:\n"
                      "    mkdir -p -m 700 ~/.secrets/FamilyHealth\n"
                      "    (umask 077; cat > ~/.secrets/FamilyHealth/alphagenome_api_key)   # paste the key, Enter, Ctrl-D")
    if stat.S_IMODE(st.st_mode) & 0o077:
        return None, f"{KEY_FILE} is readable by other users: chmod 600 it"
    with open(KEY_FILE) as f:
        key = f.read().strip()
    return (key, None) if key else (None, f"{KEY_FILE} is empty")


def jail(bwrap, home, work):
    cmd = [bwrap, "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc"]
    for p in HIDDEN:
        if os.path.isdir(p):
            cmd += ["--tmpfs", p]
    os.makedirs(CACHE, exist_ok=True)
    os.makedirs(os.path.join(home, ".cache"), exist_ok=True)
    cmd += ["--ro-bind", ENV_PREFIX, ENV_PREFIX,
            "--ro-bind", os.path.join(HERE, "upstream"), os.path.join(HERE, "upstream"),
            "--bind", home, home,
            "--bind", CACHE, os.path.join(home, ".cache", "alphagenome"),
            "--bind", work, work, "--chdir", work,
            "--unshare-all", "--share-net", "--die-with-parent", "--new-session", "--cap-drop", "ALL"]
    return cmd


def check():
    ok = True
    key, err = read_key()
    for label, good, detail in (
            ("API key", key is not None, err or KEY_FILE),
            ("environment", os.path.exists(os.path.join(ENV_PREFIX, "bin", "python")),
             ENV_PREFIX + "  (micromamba create -y -f tools/alphagenome-env.yml)"),
            ("bubblewrap", bool(shutil.which("bwrap")), "bwrap on PATH"),
            ("upstream script", os.path.exists(SCRIPT), SCRIPT)):
        print(f"{'ok     ' if good else 'MISSING'} {label}: {detail}")
        ok = ok and good
    return 0 if ok else 1


def scratch_dir():
    """Session scratch directory (SECURITY.md rule 19): FH_SCRATCH_DIR, CLAUDE_JOB_DIR/tmp,
    the checkout's ignored .scratch/, or None (system temp). update_upstream.py imports it."""
    explicit = os.environ.get("FH_SCRATCH_DIR")
    if explicit and os.path.isdir(explicit):
        return explicit
    job = os.environ.get("CLAUDE_JOB_DIR")
    if job and os.path.isdir(os.path.join(job, "tmp")):
        return os.path.join(job, "tmp")
    if os.path.exists(os.path.join(REPO_ROOT, ".git")):
        local = os.path.join(REPO_ROOT, ".scratch")
        try:
            os.makedirs(local, mode=0o700, exist_ok=True)
            return local
        except OSError:
            pass
    return None


def main():
    args = sys.argv[1:]
    if args[:1] == ["--check"]:
        sys.exit(check())
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        args = ["--help"]
    sub = next((a for a in args if not a.startswith("-")), None)
    wants_help = any(a in ("-h", "--help", "--helpfull") for a in args)
    if sub == "annotate":
        sys.exit("ag.py: `annotate` is not supported yet: the jail can't read an input file (TODO.md). Use `query`\n"
                 f"for up to {MAX_QUERY} variants at a time, or `region` to score every possible change across a window.")
    if sub is not None and sub not in ALLOWED:
        sys.exit(f"ag.py: unknown subcommand {sub!r}; expected one of {', '.join(ALLOWED)}")
    if sub == "query" and sum(1 for a in args if a.count(":") >= 2 and ">" in a) > MAX_QUERY:
        sys.exit(f"ag.py: at most {MAX_QUERY} variants per query: split a longer list into several queries")
    bwrap = shutil.which("bwrap")
    python = os.path.join(ENV_PREFIX, "bin", "python")
    if not bwrap or not os.path.exists(python):
        sys.exit("ag.py: sandbox or environment missing; run `ag.py --check`")
    key = None
    if sub in NEEDS_KEY and not wants_help:
        key, err = read_key()
        if err:
            sys.exit("ag.py: " + err)
    scratch = scratch_dir()
    home = tempfile.mkdtemp(prefix="ag-home-", dir=scratch)
    work = tempfile.mkdtemp(prefix="ag-out-", dir=scratch)
    env = {"PATH": os.path.join(ENV_PREFIX, "bin") + ":/usr/bin:/bin", "HOME": home, "TMPDIR": home,
           "LANG": os.environ.get("LANG", "C.UTF-8"), "MPLCONFIGDIR": home, "PYTHONDONTWRITEBYTECODE": "1"}
    if key:
        env["ALPHAGENOME_API_KEY"] = key           # the script's name for it
        env["ALPHA_GENOME_API_KEY"] = key          # the client library's name for it
    try:
        rc = subprocess.run(jail(bwrap, home, work) + [python, "-I", SCRIPT, *args], env=env).returncode
    finally:
        shutil.rmtree(home, ignore_errors=True)
    if os.listdir(work):
        print(f"# output files: {work}", file=sys.stderr)
    else:
        os.rmdir(work)
    sys.exit(rc)


if __name__ == "__main__":
    main()
