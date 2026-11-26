#!/usr/bin/env python3
"""The mechanical steps of importing medical documents into people/<Name>/ (SKILL.md beside this).

    records.py inspect  <Name> <file>...            hash, size, pages, text layer, exact duplicates
    records.py store    <Name> <file> <dest-name>   keep the original in data/documents/
    records.py index    <Name> <rows.csv>           merge rows into data/documents.csv
    records.py labs     <Name> <rows.csv>           merge lab results into data/labs/
    records.py verify   <file.pdf> <rows.csv>       check lab rows against the PDF's text layer

store, index and labs take --dry-run. Each writes nothing and exits 1 when it finds a problem.

Contacts no hosts. Standard library only (plus poppler's pdfinfo and pdftotext for PDFs); run
from the repo root. Formats: docs/people/data/documents.md, documents-index.md and labs.md.
"""
import argparse
import csv
import hashlib
import os
import re
import shutil
import statistics
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "labs-import"))
import fh  # noqa: E402
import protected as drive  # noqa: E402  (where and how originals are kept on the protected drive)
import siphox  # noqa: E402  (the lab file reader and writer)

LARGE = 5 << 20                # bytes; larger originals go on the protected drive (documents.md)
SCANNED_BELOW = 50             # a page with fewer characters of text than this is an image
DEST_NAME = re.compile(r"\d{4}-\d{2}-\d{2}-[a-z0-9]+(-[a-z0-9]+)*\.[a-z0-9]+")
INDEX_DOC = "docs/people/data/documents-index.md"
LAB_ROW = ["marker"] + siphox.COLUMNS
FAR = 5                        # times the median of stored results before a new one is questioned


class Problem(Exception):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def documents_dir(person, root=ROOT):
    return os.path.join(root, "people", person, "data", "documents")


def stored_hashes(person, root=ROOT):
    """{sha256: file name} for every original kept for the person."""
    folder = documents_dir(person, root)
    out = {}
    sums = os.path.join(folder, "SHA256SUMS")
    if os.path.exists(sums):
        with open(sums) as f:
            out = dict(line.split(None, 1) for line in f if line.strip())
        out = {digest: name.strip() for digest, name in out.items()}
    if os.path.isdir(folder):
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if name != "SHA256SUMS" and os.path.isfile(path):      # a dangling link isn't a file
                out.setdefault(sha256(path), name)
    return out


# ---------- inspect ----------

def pdf_pages(path):
    """The text layer of each page, or None if the file isn't a readable PDF."""
    try:
        out = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    pages = out.decode("utf-8", "replace").split("\f")
    return pages[:-1] if len(pages) > 1 else pages


def text_layer(pages):
    """'text', 'scanned', or 'mixed (scanned pages: 2,3)'."""
    scanned = [n for n, text in enumerate(pages, 1) if len("".join(text.split())) < SCANNED_BELOW]
    if not scanned:
        return "text"
    if len(scanned) == len(pages):
        return "scanned"
    return "mixed (scanned pages: " + ",".join(map(str, scanned)) + ")"


def inspect(person, paths, root=ROOT):
    """One dict per file: what an importer needs to know before reading it."""
    stored = stored_hashes(person, root)
    batch, out = {}, []
    for path in paths:
        digest = sha256(path)
        size = os.path.getsize(path)
        pages = pdf_pages(path) if path.lower().endswith(".pdf") else None
        if digest in stored:
            duplicate = "already stored as " + stored[digest]
        elif digest in batch:
            duplicate = "same file as " + batch[digest]
        else:
            duplicate = ""
        batch.setdefault(digest, path)
        out.append({
            "file": path, "sha256": digest, "bytes": size,
            "keep": "protected drive" if size > LARGE else "git",
            "pages": len(pages) if pages is not None else "",
            "text": text_layer(pages) if pages is not None else "not a PDF with text: read it as an image",
            "duplicate": duplicate,
        })
    return out


# ---------- store ----------

def store(person, src, name, root=ROOT, protected=None, dry_run=False):
    """Keep src as data/documents/<name>: in git, or read-only on the protected drive when large.

    protected is the FamilyHealth folder on the drive; by default the one of the account that
    owns the person's repository (tools/protected.py)."""
    if not DEST_NAME.fullmatch(name):
        raise Problem(f"{name}: name it YYYY-MM-DD-short-title.ext, lowercase with hyphens")
    digest = sha256(src)
    stored = stored_hashes(person, root)
    if digest in stored:
        raise Problem(f"{src} is already stored as {stored[digest]}")
    rel = os.path.join("people", person, "data", "documents")
    folder = os.path.join(root, rel)
    dest = os.path.join(folder, name)
    large = os.path.getsize(src) > LARGE
    if large and protected is None:
        try:
            protected = drive.root(person)
        except ValueError as e:
            raise Problem(str(e))
    target_dir = os.path.join(protected, rel) if large else None
    if os.path.lexists(dest) or (large and os.path.lexists(os.path.join(target_dir, name))):
        raise Problem(f"{name} already exists with different content; choose another name")
    where = "protected drive, linked from " if large else ""
    if dry_run:
        return f"would store {where}{os.path.join(rel, name)}"
    os.makedirs(folder, exist_ok=True)
    if large:                                    # as DATA.md, "Adding a file"
        try:
            target = drive.keep(src, target_dir, name)
        except ValueError as e:
            raise Problem(str(e))
        os.symlink(target, dest)
        with open(os.path.join(folder, "SHA256SUMS"), "a") as f:
            f.write(f"{digest}  {name}\n")
    else:
        shutil.copyfile(src, dest)
        os.chmod(dest, 0o644)
    return f"stored {where}{os.path.join(rel, name)}"


# ---------- the document index ----------

def index_schema():
    for schema in fh.load_schemas([]):
        if schema["doc"].replace(os.sep, "/") == INDEX_DOC:
            return schema
    raise Problem(f"{INDEX_DOC} is missing")


def read_csv(path, columns):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != columns:
            raise Problem(f"{path}: header isn't {','.join(columns)}")
        rows = list(reader)
    for n, row in enumerate(rows, 2):
        if None in row or None in row.values():
            raise Problem(f"{path}:{n}: wrong number of columns (quote cells that contain commas)")
    return rows


def write_csv(path, columns, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def first_page(row):
    return int(row["pages"].split("-")[0]) if row["pages"] else 0


def merge_index(person, rows_path, root=ROOT, dry_run=False):
    """Add rows to data/documents.csv. Returns (lines to print, ok)."""
    schema = index_schema()
    columns = schema["columns"]
    person_dir = os.path.join(root, "people", person)
    path = os.path.join(person_dir, "data", "documents.csv")
    stored = read_csv(path, columns)
    by_key = {(r["file"], r["pages"]): r for r in stored}
    new, lines, problems = [], [], []
    for n, row in enumerate(read_csv(rows_path, columns), 2):
        where = f"{rows_path}:{n}"
        for err in fh.index_row_errors(row, schema, person_dir):
            problems.append(f"{where}: {err}")
        old = by_key.get((row["file"], row["pages"]))
        if old is None:
            new.append(row)
            by_key[(row["file"], row["pages"])] = row
        elif old == row:
            lines.append(f"already indexed: {row['file']} {row['pages']}".rstrip())
        else:
            problems.append(f"{where}: {row['file']} {row['pages']} is indexed with different content".replace("  ", " "))
    if problems:
        return ["PROBLEM: " + p for p in problems] + ["Nothing written."], False
    lines += [f"new: {r['date']} {r['file']} {r['pages']}".rstrip() for r in new]
    if new and not dry_run:
        write_csv(path, columns, sorted(stored + new, key=lambda r: (r["date"], r["file"], first_page(r))))
    return lines, True


# ---------- lab rows ----------

def lab_row_errors(row):
    out = []
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", row["marker"]):
        out.append(f"marker {row['marker']!r} isn't a kebab-case file name")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["date"]) or fh.date_str(row["date"]) is None:
        out.append(f"date {row['date']!r} isn't YYYY-MM-DD")
    for col in ("value", "lab", "test"):
        if not row[col].strip():
            out.append(f"{col} is empty")
    try:
        fh.parse_ranges(row["ranges"])
    except ValueError as e:
        out.append(str(e))
    return out


def merge_labs(person, rows_path, root=ROOT, dry_run=False, separate=False):
    """Add lab results to data/labs/<marker>.csv. Returns (lines to print, ok).

    A result is the same as a stored one when the marker, date and lab match: an equal value is
    skipped, a different one is a conflict. An equal value on the same date from another lab is
    probably the same result entered twice, and blocks too unless `separate` is set."""
    folder = os.path.join(root, "people", person, "data", "labs")
    new, lines, problems, checks = {}, [], [], []
    stored = {}
    for n, row in enumerate(read_csv(rows_path, LAB_ROW), 2):
        where = f"{rows_path}:{n} ({row['marker']} {row['date']})"
        errors = lab_row_errors(row)
        if errors:
            problems += [f"{where}: {e}" for e in errors]
            continue
        stem = row.pop("marker")
        if stem not in stored:
            stored[stem] = siphox.read_rows(os.path.join(folder, stem + ".csv"))
            if not stored[stem]:
                checks.append(f"NEW MARKER FILE: {stem}.csv. Check no existing file holds this analyte under another name")
        same_day = [r for r in stored[stem] if r["date"] == row["date"]]
        same_lab = [r for r in same_day if r["lab"] == row["lab"]]
        if any(siphox.same_value(r["value"], row["value"]) and r["unit"] == row["unit"] for r in same_lab):
            lines.append(f"already stored: {stem} {row['date']} {row['value']} {row['unit']}".rstrip())
            continue
        if same_lab:
            had = ", ".join(f"{r['value']} {r['unit']}".strip() for r in same_lab)
            problems.append(f"{where}: CONFLICT: {row['lab']} result stored as {had}, document says "
                            f"{row['value']} {row['unit']}".rstrip())
            continue
        twins = [r for r in same_day if siphox.same_value(r["value"], row["value"])]
        if twins and not separate:
            problems.append(f"{where}: POSSIBLE DUPLICATE: {row['value']} is stored for that day under lab "
                            f"{twins[0]['lab']!r}. Drop the row, or pass --separate if they are two tests")
            continue
        checks += questions(stem, row, stored[stem])
        new.setdefault(stem, []).append(row)
        stored[stem] = stored[stem] + [row]
        lines.append(f"new: {stem} {row['date']} {row['value']} {row['unit']}".rstrip())
    if problems:
        return ["PROBLEM: " + p for p in problems] + ["Nothing written."], False
    if new and not dry_run:
        siphox.write(new, folder)
    return lines + checks, True


def questions(stem, row, stored):
    """Things worth a second look at the page: not errors, but what a misread digit looks like."""
    out = []
    what = f"{stem} {row['date']} {row['value']} {row['unit']}".rstrip()
    group, words = fh.classify(row["value"], fh.parse_ranges(row["ranges"]))
    flagged = "flagged" in row["notes"].lower()
    if group == "out" and not flagged:
        out.append(f"CHECK: {what} is {words} for '{row['ranges']}' but the notes record no lab flag")
    if group in ("best", "inner") and flagged:
        out.append(f"CHECK: {what} is inside '{row['ranges']}' but the notes say the lab flagged it")
    units = {r["unit"] for r in stored if r["lab"] == row["lab"]}
    if units and row["unit"] not in units:
        out.append(f"CHECK: {what}: earlier {row['lab']} results are in {', '.join(sorted(units)) or 'no unit'}")
    value = fh.number(row["value"])
    earlier = [v for v in (fh.number(r["value"]) for r in stored if r["unit"] == row["unit"]) if v]
    if value and earlier:
        median = statistics.median(earlier)
        if not median / FAR <= value <= median * FAR:
            out.append(f"CHECK: {what} is far from earlier results (median {median:g})")
    return out


# ---------- verify ----------

def squash(text):
    return " ".join(text.casefold().split())


def verify(pdf, rows_path):
    """Lab rows whose test name and value can't be found together in the PDF's text layer."""
    pages = pdf_pages(pdf)
    if pages is None or text_layer(pages) != "text":
        raise Problem(f"{pdf} has no complete text layer: check the rows against the page images instead")
    lines = [squash(line) for page in pages for line in page.splitlines()]
    missing = []
    for row in read_csv(rows_path, LAB_ROW):
        name, value = squash(row["test"]), squash(row["value"])
        token = re.compile(r"(?<![\d.])" + re.escape(value) + r"(?![\d]|\.\d)")
        hits = [i for i, line in enumerate(lines) if name in line]
        if not hits:
            missing.append(f"{row['marker']}: test name {row['test']!r} isn't in the text")
        elif not any(token.search(" ".join(lines[i:i + 3]).replace(name, " ", 1)) for i in hits):
            missing.append(f"{row['marker']}: value {row['value']!r} isn't beside {row['test']!r}")
    return missing


# ---------- command line ----------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("inspect")
    p.add_argument("person")
    p.add_argument("files", nargs="+")
    p = sub.add_parser("store")
    p.add_argument("person")
    p.add_argument("file")
    p.add_argument("name", help="YYYY-MM-DD-short-title.ext")
    p.add_argument("--dry-run", action="store_true")
    for name in ("index", "labs"):
        p = sub.add_parser(name)
        p.add_argument("person")
        p.add_argument("rows")
        p.add_argument("--dry-run", action="store_true")
    p.add_argument("--separate", action="store_true",
                   help="store results that equal another lab's result of the same day")
    p = sub.add_parser("verify")
    p.add_argument("pdf")
    p.add_argument("rows")
    args = ap.parse_args(argv)
    if args.cmd != "verify" and not os.path.isdir(os.path.join(ROOT, "people", args.person)):
        print(f"no folder people/{args.person}")
        return 2
    try:
        if args.cmd == "inspect":
            for d in inspect(args.person, args.files):
                print(f"{d['file']}\n  sha256 {d['sha256'][:16]}  {d['bytes']} bytes -> {d['keep']}"
                      f"  pages: {d['pages'] or '-'}  text layer: {d['text']}")
                if d["duplicate"]:
                    print(f"  DUPLICATE: {d['duplicate']}. Don't import it")
            return 0
        if args.cmd == "store":
            print(store(args.person, args.file, args.name, dry_run=args.dry_run))
            return 0
        if args.cmd == "verify":
            missing = verify(args.pdf, args.rows)
            print("\n".join("NOT FOUND: " + m for m in missing) or "OK: every test name and value is in the text")
            return 1 if missing else 0
        if args.cmd == "index":
            lines, ok = merge_index(args.person, args.rows, dry_run=args.dry_run)
        else:
            lines, ok = merge_labs(args.person, args.rows, dry_run=args.dry_run, separate=args.separate)
        print("\n".join(lines))
        return 0 if ok else 1
    except (Problem, siphox.ExportError) as e:
        print(f"error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
