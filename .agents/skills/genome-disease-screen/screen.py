#!/usr/bin/env python3
"""Screen a genotype file for ClinVar pathogenic / likely pathogenic variants in a set of genes.

    screen.py panels 'cardiomyopathy'                  find Genomics England PanelApp panels by name
    screen.py genes --panel 53 [--amber]         a panel's diagnostic-grade ("green") genes
    screen.py fetch-clinvar [--build GRCh37]     download ClinVar's VCF to the cache (about 200 MB per build)
    screen.py run GENOME --panel 53              screen against a panel's green genes
    screen.py run GENOME --genes MYBPC3,MYH7 [--condition 'cardiomyopathy'] [--min-stars 2]

Reads the person's file locally and sends nothing about it anywhere; the only
network use is downloading public data (panelapp.genomicsengland.co.uk, ftp.ncbi.nlm.nih.gov).
ClinVar is cached in $FAMILYHEALTH_CACHE or ~/cache/clinvar. Stdlib only.

A screen of array data can find some known variants. It cannot rule a condition out.
"""

import argparse
import bisect
import datetime
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "snp-lookup"))
from genome import Genome, LOW_DEPTH  # noqa: E402  (sibling skill: the genotype-file reader)

UA = "familyhealth-research/1"       # PanelApp refuses Python's default
PANELAPP = "https://panelapp.genomicsengland.co.uk/api/v1/"
CACHE = os.environ.get("FAMILYHEALTH_CACHE") or os.path.expanduser("~/cache/clinvar")
STARS = {"practice_guideline": 4, "reviewed_by_expert_panel": 3,
         "criteria_provided,_multiple_submitters,_no_conflicts": 2,
         "criteria_provided,_single_submitter": 1, "criteria_provided,_conflicting_classifications": 1}


def get_json(url):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            sys.exit(f"HTTP {e.code} from {url}")
        except urllib.error.URLError as e:
            if attempt < 2:
                time.sleep(2)
                continue
            sys.exit(f"cannot reach {url}: {e.reason}")


def cmd_panels(a):
    url, n = PANELAPP + "panels/?page=1", 0          # the API's ?search= does not filter, so page and match here
    while url:
        d = get_json(url)
        for p in d["results"]:
            hay = " ".join([p["name"], p.get("disease_group") or "", p.get("disease_sub_group") or ""]
                           + [str(x) for x in p.get("relevant_disorders") or []])
            if re.search(a.pattern, hay, re.I):
                n += 1
                print(f"{p['id']}\tv{p['version']}\t{p['stats']['number_of_genes']} genes\t{p['name']}\t"
                      f"[{'; '.join(str(x) for x in (p.get('relevant_disorders') or [])[:4])}]")
        url = d.get("next")
        time.sleep(0.3)
    print(f"# {n} panels match. Read the panel name: it states the scope (e.g. 'with a likely monogenic cause').")


def panel_genes(pid, amber=False):
    d = get_json(f"{PANELAPP}panels/{pid}/")
    keep = {"3", "2"} if amber else {"3"}
    genes = {g["entity_name"]: g.get("mode_of_inheritance") or "" for g in d["genes"] if str(g.get("confidence_level")) in keep}
    return genes, f"PanelApp panel {d['id']} '{d['name']}' v{d['version']} ({'green+amber' if amber else 'green'} genes)"


def cmd_genes(a):
    genes, label = panel_genes(a.panel, a.amber)
    print(f"# {label}: {len(genes)} genes")
    for g, moi in sorted(genes.items()):
        print(f"{g}\t{moi}")


def clinvar_path(build):
    return os.path.join(CACHE, f"clinvar_{build}.vcf.gz")


def cmd_fetch(a):
    os.makedirs(CACHE, exist_ok=True)
    dest = clinvar_path(a.build)
    url = f"https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_{a.build}/clinvar.vcf.gz"
    print(f"downloading {url} -> {dest}", file=sys.stderr)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    tmp = dest + ".part"
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    os.replace(tmp, dest)
    print(f"{dest}: {os.path.getsize(dest) / 1e6:.0f} MB, {clinvar_date(dest)}")


def clinvar_date(path):
    with gzip.open(path, "rt") as f:
        for line in f:
            if line.startswith("##fileDate="):
                return "ClinVar release " + line.strip().split("=", 1)[1]
            if not line.startswith("##"):
                break
    return "ClinVar release date unknown"


def load_targets(path, genes, condition, min_stars):
    """ClinVar P/LP records in the genes (and/or matching the condition), as dicts."""
    out = []
    cond = re.compile(condition, re.I) if condition else None
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
        for line in f:
            if line[0] == "#" or "athogenic" not in line:
                continue
            chrom, pos, vid, ref, alt, _q, _f, info = line.rstrip("\n").split("\t")[:8]
            kv = dict(x.split("=", 1) for x in info.split(";") if "=" in x)
            sig = kv.get("CLNSIG", "")
            if "athogenic" not in sig or sig.startswith("Conflicting"):
                continue
            syms = [g.split(":")[0] for g in kv.get("GENEINFO", "").split("|") if g]
            if genes and not set(syms) & genes:
                continue
            name = kv.get("CLNDN", "").replace("_", " ")
            if cond and not cond.search(name):
                continue
            stars = STARS.get(kv.get("CLNREVSTAT", ""), 0)
            if stars < min_stars:
                continue
            out.append(dict(chrom=chrom, pos=int(pos), ref=ref, alt=alt, id=vid, sig=sig.replace("_", " "), stars=stars,
                            genes=[g for g in syms if not genes or g in genes] or syms, name=name,
                            rs=["rs" + r for r in kv.get("RS", "").split("|") if r]))
    return out


def trim(pos, ref, alt):
    """Shortest form of a variant, as ClinVar writes it: drop shared trailing bases, then shared leading ones."""
    while len(ref) > 1 and len(alt) > 1 and ref[-1] == alt[-1]:
        ref, alt = ref[:-1], alt[:-1]
    while len(ref) > 1 and len(alt) > 1 and ref[0] == alt[0]:
        ref, alt, pos = ref[1:], alt[1:], pos + 1
    return pos, ref, alt


def classify_array(t, gt):
    """(status, detail) for one ClinVar target against an array genotype string."""
    if gt == "--":
        return "nocall", "no-call"
    ref, alt = t["ref"], t["alt"]
    if len(ref) == 1 and len(alt) == 1:
        if alt in gt:
            zyg = "hemizygous" if len(gt) == 1 else ("homozygous" if gt.count(alt) == 2 else "heterozygous")
            return "carried", f"genotype {gt}: {zyg} for {alt}"
        odd = set(gt) - {ref, alt}
        return "clear", f"genotype {gt}" + (f" (unexpected allele {''.join(sorted(odd))}: other allele at this site, or a strand problem)" if odd else "")
    if set(gt) <= {"D", "I"}:
        want = "D" if len(ref) > len(alt) else ("I" if len(alt) > len(ref) else None)
        if want is None:
            return "manual", f"genotype {gt} for a complex variant: cannot be interpreted automatically"
        if want in gt:
            return "carried", (f"genotype {gt}: appears to carry the {'deletion' if want == 'D' else 'insertion'} "
                               "(array indel calls are the least reliable; treat as unconfirmed)")
        return "clear", f"genotype {gt}"
    return "manual", f"genotype {gt} at an indel site: cannot be interpreted automatically"


def match(path, targets, vcf):
    """{ClinVar id: (status, detail, rsid seen)} for every target the genotype file says something about."""
    by_pos, by_rs, starts = {}, {}, {}
    for t in targets:
        by_pos.setdefault((t["chrom"], t["pos"]), []).append(t)
        for r in t["rs"]:
            by_rs.setdefault(r, []).append(t)
        starts.setdefault(t["chrom"], []).append(t["pos"])
    for v in starts.values():
        v.sort()
    span = max((len(t["ref"]) for t in targets), default=1) + 60     # how far left a padded indel record can start
    status = {}
    rank = {"carried": 4, "manual": 3, "clear": 2, "nocall": 1}

    def note(t, st, detail, rsid):
        if t["id"] not in status or rank[st] > rank[status[t["id"]][0]]:
            status[t["id"]] = (st, detail, rsid)

    for rec in Genome(path):
        pos = int(rec.pos) if rec.pos.isdigit() else -1
        if not vcf:
            hits = {id(t): t for t in by_pos.get((rec.chrom, pos), []) + by_rs.get(rec.rsid, [])}
            if set(rec.gt) & {"D", "I"}:          # array indels sit one base after ClinVar's VCF anchor position
                hits.update({id(t): t for t in by_pos.get((rec.chrom, pos - 1), []) if len(t["ref"]) != len(t["alt"])})
            for t in hits.values():
                if t["chrom"] != rec.chrom:
                    continue
                if set(rec.gt) & {"D", "I"} and len(t["ref"]) == len(t["alt"]):
                    continue
                if rec.gt != "--" and not set(rec.gt) & {"D", "I"} and len(t["ref"]) != len(t["alt"]):
                    continue          # a letter genotype comes from a SNV probe and says nothing about an indel here
                if abs(t["pos"] - pos) > 1:
                    note(t, "manual", f"{rec.rsid} is in the file at {rec.chrom}:{rec.pos}, not ClinVar's position "
                                      f"{t['pos']}: build mismatch or a relocated rsID", rec.rsid)
                    continue
                st, detail = classify_array(t, rec.gt)
                note(t, st, detail, rec.rsid)
            continue
        lst = starts.get(rec.chrom)
        if not lst:
            continue
        low = rec.depth is not None and rec.depth < LOW_DEPTH
        if rec.end:               # gVCF reference block: every target inside it is called homozygous reference
            lo = bisect.bisect_left(lst, pos)
            if lo < len(lst) and lst[lo] <= rec.end:
                for p in lst[lo:bisect.bisect_right(lst, rec.end)]:
                    for t in by_pos[(rec.chrom, p)]:
                        if rec.gt == "--" or low:
                            note(t, "nocall", f"reference block with too few reads (depth {rec.depth})", ".")
                        else:
                            note(t, "clear", "inside a gVCF reference block", ".")
            continue
        last = pos + len(rec.ref) - 1
        lo = bisect.bisect_left(lst, pos)
        if lo >= len(lst) or lst[lo] > last + span:
            continue
        alleles = rec.gt.split("/")
        mine = {trim(pos, rec.ref, al) for al in set(alleles) if al != rec.ref and rec.gt != "--"}
        for p in lst[lo:bisect.bisect_right(lst, last)]:
            for t in by_pos[(rec.chrom, p)]:
                if rec.gt == "--":
                    note(t, "nocall", "no-call", rec.rsid)
                elif (t["pos"], t["ref"], t["alt"]) in mine:
                    zyg = "homozygous" if len(alleles) > 1 and len(set(alleles)) == 1 else "heterozygous"
                    flags = " ".join(x for x in rec.note.split() if x.startswith(("LOW", "FILTER")))
                    note(t, "carried", f"genotype {rec.gt[:60]} at {rec.chrom}:{rec.pos}: {zyg}, depth {rec.depth}"
                         + (f"  !! {flags}: weak call" if flags else ""), rec.rsid)
                elif low:
                    note(t, "nocall", f"record with too few reads (depth {rec.depth})", rec.rsid)
                else:
                    note(t, "clear", f"genotype {rec.gt[:40]} (ref {rec.ref[:20]}) at {rec.chrom}:{rec.pos}", rec.rsid)
    return status


def cmd_run(a):
    genes, label = {}, []
    if a.panel:
        genes, lab = panel_genes(a.panel, a.amber)
        label.append(lab)
    if a.genes:
        extra = [g.strip() for g in a.genes.split(",") if g.strip()]
        genes.update({g: genes.get(g, "") for g in extra})
        label.append("genes given: " + ",".join(extra))
    if a.condition:
        label.append(f"ClinVar condition name matching /{a.condition}/")
    if not genes and not a.condition:
        sys.exit("give --panel, --genes or --condition")

    g = Genome(a.genome)
    first = next(iter(g), None)
    if first is None:
        sys.exit("no genotype records found in the file")
    build = a.build or (g.build or "").split(" ")[0]
    if build not in ("GRCh37", "GRCh38"):
        sys.exit(f"cannot tell the file's genome build ({g.build!r}); pass --build GRCh37 or GRCh38 after checking a known SNP")
    path = clinvar_path(build)
    if not os.path.exists(path):
        sys.exit(f"{path} is missing: run `screen.py fetch-clinvar --build {build}` (about 200 MB)")
    age = (time.time() - os.path.getmtime(path)) / 86400
    targets = load_targets(path, set(genes), a.condition, a.min_stars)
    if not targets:
        sys.exit("no ClinVar pathogenic / likely pathogenic records match: check the gene symbols")
    vcf = g.format == "vcf"
    status = match(a.genome, targets, vcf)

    n = len(targets)
    cnt = {k: sum(1 for s in status.values() if s[0] == k) for k in ("carried", "manual", "clear", "nocall")}
    assayed = cnt["carried"] + cnt["manual"] + cnt["clear"]
    print(f"# Screen of {os.path.basename(a.genome)} ({g.format}, {build}) on {datetime.date.today()}")
    print(f"# Gene set: {'; '.join(label)}")
    print(f"# {clinvar_date(path)} (file is {age:.0f} days old" + ("; refresh with fetch-clinvar" if age > 45 else "") + ")"
          f"; pathogenic or likely pathogenic, at least {a.min_stars} star(s)")
    print(f"#\n# Known P/LP variants in scope: {n}")
    print(f"#   tested by this file:      {assayed} ({100 * assayed / n:.1f}%)   <- the rest were NOT looked at")
    print(f"#   not tested / no data:     {n - assayed - cnt['nocall']}" + (f"   (+{cnt['nocall']} no-calls)" if cnt["nocall"] else ""))
    print(f"#   tested and not carried:   {cnt['clear']}")
    print(f"#   apparently carried:       {cnt['carried']}")
    print(f"#   need manual review:       {cnt['manual']}")
    if vcf and not getattr(g, "gvcf", False):
        print("#   (plain VCF: a position with no record is homozygous reference OR uncovered; counted here as not tested)")
    if vcf:
        print("#   (indels are matched after trimming to their shortest form; one written differently by the caller can be missed)")
    print("#\ngene\tinheritance (panel)\tP/LP known\ttested\tcarried")
    per = {}
    for t in targets:
        for gene in t["genes"]:
            row = per.setdefault(gene, [0, 0, 0])
            row[0] += 1
            st = status.get(t["id"], ("",))[0]
            row[1] += st in ("carried", "manual", "clear")
            row[2] += st == "carried"
    for gene, row in sorted(per.items()):
        if row[1] or len(per) <= 60:
            print(f"{gene}\t{genes.get(gene, '') or '-'}\t{row[0]}\t{row[1]}\t{row[2]}")
    for kind, title in (("carried", "APPARENTLY CARRIED (unconfirmed)"), ("manual", "NEEDS MANUAL REVIEW")):
        rows = [t for t in targets if status.get(t["id"], ("",))[0] == kind]
        if rows:
            print(f"\n## {title}")
        for t in sorted(rows, key=lambda t: -t["stars"]):
            st, detail, rsid = status[t["id"]]
            print(f"{'/'.join(t['genes'])}  {t['chrom']}:{t['pos']} {t['ref'][:12]}>{t['alt'][:12]}  {rsid if rsid != '.' else ','.join(t['rs']) or '-'}\n"
                  f"  {detail}\n  ClinVar {t['id']}: {t['sig']}, {t['stars']} star(s); {t['name'][:200]}\n"
                  f"  https://www.ncbi.nlm.nih.gov/clinvar/variation/{t['id']}/")
    print("\n# How to read this (state these with any result you report):")
    if not vcf:
        print("# - Array calls of RARE variants are mostly wrong: in UK Biobank only 16% of very rare chip calls were confirmed by\n"
              "#   sequencing (Weedon 2021, PMID 33589468). A 'carried' line is a lead to confirm in a clinical lab, not a finding.")
    else:
        print("# - Sequencing calls are far more reliable than array calls, but this is a consumer-grade pipeline, not a clinical\n"
              "#   report: check depth and quality on each 'carried' line, and confirm anything that matters in an accredited lab.\n"
              "# - Small variants only. Genes with near-identical copies elsewhere (CYP2D6, PMS2, SMN1 ...) are called badly\n"
              "#   by short reads; exon-level deletions are in the provider's separate CNV/SV files, which this does not read.")
    print("# - 'Not carried' covers only the tested fraction above. Untested variants, new variants, deletions/duplications,\n"
          "#   repeat expansions and anything outside these genes are invisible here. This screen cannot rule a condition out.\n"
          "# - Pathogenic means disease-causing for the named condition and inheritance. One copy in a recessive (BIALLELIC)\n"
          "#   gene is carrier status. Check the gene's inheritance, the variant's frequency (variant.py info) and the stars.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("panels")
    s.add_argument("pattern", help="regular expression matched against panel names and disorders")
    s.set_defaults(fn=cmd_panels)
    s = sub.add_parser("genes")
    s.add_argument("--panel", required=True)
    s.add_argument("--amber", action="store_true", help="include moderate-evidence genes")
    s.set_defaults(fn=cmd_genes)
    s = sub.add_parser("fetch-clinvar")
    s.add_argument("--build", default="GRCh37", choices=["GRCh37", "GRCh38"])
    s.set_defaults(fn=cmd_fetch)
    s = sub.add_parser("run")
    s.add_argument("genome")
    s.add_argument("--panel")
    s.add_argument("--amber", action="store_true")
    s.add_argument("--genes", help="comma-separated HGNC symbols")
    s.add_argument("--condition", help="regular expression on ClinVar's condition name")
    s.add_argument("--min-stars", type=int, default=1, help="ClinVar review stars (default 1: has assertion criteria)")
    s.add_argument("--build", choices=["GRCh37", "GRCh38"], help="override the build detected from the file")
    s.set_defaults(fn=cmd_run)
    a = ap.parse_args()
    try:
        a.fn(a)
    except BrokenPipeError:
        pass


if __name__ == "__main__":
    main()
