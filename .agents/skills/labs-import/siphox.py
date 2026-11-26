#!/usr/bin/env python3
"""Import a SiPhox Health CSV export into people/<Name>/data/labs/.

    python3 .agents/skills/labs-import/siphox.py <Name> <export.csv> [--dry-run]

Contacts no hosts. Standard library only; run from the repo root.

An export holds every test the account has taken, one date column each, so most of
its results are usually already stored. A result already stored (same marker file,
date and lab) must match exactly: value, unit, ranges and test name. If any differs,
or the export has a marker this script has no file name for, it writes nothing and
exits 1. Otherwise it adds the new results, keeps each file sorted by date, and
exits 0. Then run `python3 tools/fh.py build` to regenerate the summaries.
"""
import argparse
import csv
import datetime
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LAB = "SiPhox"
COLUMNS = ["date", "value", "unit", "ranges", "lab", "test", "notes"]
TIERS = ["optimal", "good", "fair"]          # SiPhox's range columns, best first
NOT_BLOOD = {"Body", "Activity"}             # export sections that aren't blood tests

# SiPhox's test name -> marker file in data/labs/ (docs/people/data/labs.md).
# Add a line when SiPhox reports a new marker, reusing an existing file for the same analyte.
FILES = {
    "Lipoprotein (a)": "lipoprotein-a",
    "HDL Cholesterol": "hdl-cholesterol",
    "Triglycerides": "triglycerides",
    "Apolipoprotein A1 (APOA1)": "apolipoprotein-a1",
    "Apolipoprotein B (APOB)": "apolipoprotein-b",
    "Calculated LDL-Cholesterol": "ldl-cholesterol",
    "LDL-C:HDL-C Ratio": "ldl-hdl-ratio",
    "ApoB:ApoA1 Ratio": "apob-apoa1-ratio",
    "VLDL Cholesterol (Calc)": "vldl-cholesterol",
    "Cholesterol, Total": "total-cholesterol",
    "Total Cholesterol:HDL Ratio": "total-cholesterol-hdl-ratio",
    "LDL-C:ApoB Ratio": "ldl-apob-ratio",
    "Fasting Glucose": "glucose-fasting",
    "% Hemoglobin A1C": "hba1c",
    "Estim. Avg Glu (eAG)": "estimated-average-glucose",
    "Morning Cortisol": "cortisol-morning",
    "Albumin": "albumin",
    "Triglycerides:HDL Ratio": "triglycerides-hdl-ratio",
    "High-Sensitivity CRP": "hs-crp",
    "Homocysteine (HCY)": "homocysteine",
    "Anti-Mullerian Hormone (AMH)": "amh",
    "Estradiol (Sensitive)": "estradiol",
    "Follicle-Stimulating Hormone (FSH)": "fsh",
    "Luteinizing Hormone (LH)": "lh",
    "Prolactin (PRL)": "prolactin",
    "Sex Hormone-Binding Globulin (SHBG)": "shbg",
    "Dehydroepiandrosterone Sulfate (DHEA-S)": "dhea-s",
    "LH:FSH Ratio": "lh-fsh-ratio",
    "Cortisol:DHEA-S Ratio": "cortisol-dhea-s-ratio",
    "Cystatin C": "cystatin-c",
    "Blood Urea Nitrogen (BUN)": "bun",
    "Creatinine": "creatinine",
    "BUN:Creatinine Ratio": "bun-creatinine-ratio",
    "eGFR": "egfr",
    "Aspartate Aminotransferase (AST)": "ast",
    "Alanine Aminotransferase (ALT)": "alt",
    "Total Bilirubin": "bilirubin-total",
    "AST:ALT Ratio": "ast-alt-ratio",
    "Thyroid Stimulating Hormone (TSH)": "tsh",
    "Free Thyroxine (Free T4)": "free-t4",
    "Free triiodothyronine (Free T3)": "free-t3",
    "Thyroperoxidase Antibody (TPOAb)": "tpo-antibodies",
    "Free T3:Free T4 Ratio": "free-t3-free-t4-ratio",
    "TSH:T4 Ratio": "tsh-free-t4-ratio",
    "25-(OH) Vitamin D": "vitamin-d-25-oh",
    "Folate": "folate",
    "Vitamin B12": "vitamin-b12",
    "Ferritin": "ferritin",
    "Non-HDL Cholesterol": "non-hdl-cholesterol",
    "LDL Cholesterol": "ldl-cholesterol",
    "Daytime Cortisol": "cortisol-daytime",
    "Fasting Insulin": "insulin-fasting",
    "Testosterone, Total (Males)": "testosterone-total",
    "Testosterone:Cortisol Ratio": "testosterone-cortisol-ratio",
    "Testosterone, Free (calc)": "testosterone-free",
    "Free Androgen Index (FAI)": "free-androgen-index",
    "% Free Testosterone": "testosterone-free-percent",
    "Sodium": "sodium",
    "Potassium": "potassium",
    "MCV": "mcv",
    "MCH": "mch",
    "MCHC": "mchc",
    "RDW": "rdw",
    "MPV": "mpv",
    "Hemoglobin": "hemoglobin",
    "Hematocrit": "hematocrit",
    "Red blood cell count": "red-blood-cell-count",
    "White blood cell count": "white-blood-cell-count",
    "Platelet count": "platelet-count",
    "Neutrophil count": "neutrophil-count",
    "Lymphocyte count": "lymphocyte-count",
    "Monocyte count": "monocyte-count",
    "Eosinophil count": "eosinophil-count",
    "Basophil count": "basophil-count",
    "Erythropoietin": "erythropoietin",
    "Immature Granulocytes Count": "immature-granulocyte-count",
    "Immature Granulocytes (Absolute)": "immature-granulocytes-absolute",
    "Nucleated Red Blood Cell count": "nucleated-red-blood-cell-count",
    "Nucleated Red Blood Cell count percentage": "nucleated-red-blood-cell-percent",
    "Prostate-Specific Antigen (PSA)": "psa",
    "Alkaline Phosphatase (ALP)": "alkaline-phosphatase",
}


class ExportError(Exception):
    pass


def range_text(cell):
    """'70 - 105' -> '70-105'; '-' or '' -> None."""
    cell = cell.strip()
    if cell in ("", "-"):
        return None
    m = re.fullmatch(r"(-?[\d.]+)\s*-\s*(-?[\d.]+)", cell)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    m = re.fullmatch(r"([<>])\s*(-?[\d.]+)", cell)
    if m:
        return m.group(1) + m.group(2)
    raise ExportError(f"can't read range {cell!r}")


def parse_export(path, labs=None):
    """Return (results, skipped, unknown).

    results: [(file stem, row dict)]; skipped: [(section, name, date, value, unit)] for
    non-blood sections; unknown: SiPhox test names with no entry in FILES.

    Columns that row 2 calls "Third-party Results" are results SiPhox didn't measure:
    `labs` ({date: lab name}) names the lab, "unknown" if absent, and notes say so.
    Two panels on one date reporting the same marker with different values both
    stay, each with its panel name in notes.
    """
    labs = labs or {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if len(rows) < 3 or [c.strip() for c in rows[1][1:5]] != ["Unit", "Optimal", "Good", "Fair"]:
        raise ExportError("not a SiPhox export: row 2 should be 'Exported: ...,Unit,Optimal,Good,Fair,<panels>'")
    dates = {}
    for col, cell in enumerate(rows[0]):
        if col >= 5 and cell.strip():
            try:
                dates[col] = datetime.datetime.strptime(cell.strip(), "%b %d, %Y").date().isoformat()
            except ValueError:
                raise ExportError(f"can't read date {cell!r} in row 1, column {col + 1}")
    if not dates:
        raise ExportError("no test dates in row 1")
    panels = {c: rows[1][c].strip() if c < len(rows[1]) else "" for c in dates}
    results, skipped, unknown = [], [], []
    section = None
    for n, row in enumerate(rows[2:], start=3):
        row = row + [""] * (max(dates) + 1 - len(row))
        name = row[0].strip()
        if not name:
            continue
        if not any(c.strip() for c in row[1:]):
            section = name
            continue
        unit = row[1].strip()
        values = [(c, row[c].strip()) for c in sorted(dates) if row[c].strip() not in ("", "-")]
        if section in NOT_BLOOD:
            skipped += [(section, name, dates[c], v, unit) for c, v in values]
            continue
        if name not in FILES:
            unknown.append(name)
            continue
        try:
            tiers = [(t, range_text(row[i])) for i, t in enumerate(TIERS, start=2)]
        except ExportError as e:
            raise ExportError(f"row {n} ({name}): {e}")
        ranges = "; ".join(f"{t} {r}" for t, r in tiers if r)
        for c, value in values:
            lab, notes = LAB, ""
            if panels[c] == "Third-party Results":
                lab = labs.get(dates[c], "unknown")
                notes = "uploaded to SiPhox as a third-party result"
                if lab == "unknown":
                    notes += "; lab not known yet, operator to find out"
            results.append((FILES[name], {"date": dates[c], "value": value, "unit": unit, "ranges": ranges,
                                          "lab": lab, "test": name, "notes": notes}, panels[c]))
    # same marker, date and lab from two panels with different values: keep both, say which is which
    groups = {}
    for stem, row, panel in results:
        groups.setdefault((stem, row["date"], row["lab"]), []).append((row, panel))
    for group in groups.values():
        if len({r["value"] for r, _ in group}) > 1:
            for r, panel in group:
                r["notes"] = "; ".join(x for x in (r["notes"], f"SiPhox panel: {panel}") if x)
    results = [(stem, row) for stem, row, _ in results]
    return results, skipped, unknown


def same_value(a, b):
    try:
        return float(a) == float(b)
    except ValueError:
        return a.strip() == b.strip()


def differences(old, new):
    out = []
    if not same_value(old["value"], new["value"]):
        out.append(f"value {old['value']!r} stored, {new['value']!r} in export")
    for col in ("unit", "ranges", "test"):
        if (old.get(col) or "") != new[col]:
            out.append(f"{col} {old.get(col)!r} stored, {new[col]!r} in export")
    return out


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ExportError(f"{path}: header isn't {','.join(COLUMNS)}")
        return list(reader)


def plan(results, folder):
    """Return (new rows by stem, number already stored, conflicts)."""
    new, matched, conflicts = {}, 0, []
    stored = {}
    for stem, row in results:
        if stem not in stored:
            stored[stem] = {(r["date"], r["lab"], r["notes"]): r for r in read_rows(os.path.join(folder, stem + ".csv"))}
        key = (row["date"], row["lab"], row["notes"])
        old = stored[stem].get(key)
        if old is None:
            new.setdefault(stem, []).append(row)
            stored[stem][key] = row
        elif old is row or not differences(old, row):
            matched += 1
        else:
            conflicts.append(f"{stem}.csv {row['date']} ({row['test']}): " + "; ".join(differences(old, row)))
    return new, matched, conflicts


def write(new, folder):
    os.makedirs(folder, exist_ok=True)
    for stem, rows in sorted(new.items()):
        path = os.path.join(folder, stem + ".csv")
        allrows = sorted(read_rows(path) + rows, key=lambda r: r["date"])
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(allrows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("person", help="folder name under people/, such as Sam")
    ap.add_argument("export", help="the CSV file downloaded from SiPhox")
    ap.add_argument("--lab", action="append", default=[], metavar="DATE=LAB",
                    help="the lab behind a third-party column, e.g. 2022-05-02=LifeLabs (repeatable); others are 'unknown'")
    ap.add_argument("--dry-run", action="store_true", help="report what would change; write nothing")
    args = ap.parse_args(argv)
    person_dir = os.path.join(ROOT, "people", args.person)
    if not os.path.isdir(person_dir):
        print(f"no folder people/{args.person}")
        return 2
    folder = os.path.join(person_dir, "data", "labs")
    try:
        results, skipped, unknown = parse_export(args.export, dict(a.split("=", 1) for a in args.lab))
        new, matched, conflicts = plan(results, folder)
    except ExportError as e:
        print(f"error: {e}")
        return 2
    dates = sorted({r["date"] for _, r in results})
    print(f"Export: {len(results)} blood results on {', '.join(dates)}")
    print(f"Already stored and matching: {matched}")
    print(f"New: {sum(map(len, new.values()))} results in {len(new)} files")
    for section, name, date, value, unit in skipped:
        print(f"Not a blood test, not imported: {section}: {name} = {value} {unit} ({date})")
    for name in unknown:
        print(f"UNKNOWN MARKER: {name!r} has no file name. Add it to FILES in siphox.py")
    for c in conflicts:
        print(f"CONFLICT: {c}")
    if unknown or conflicts:
        print("Nothing written.")
        return 1
    if args.dry_run:
        print("Dry run: nothing written.")
        return 0
    write(new, folder)
    print(f"Wrote {os.path.relpath(folder, ROOT)}/. Now run: python3 tools/fh.py build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
