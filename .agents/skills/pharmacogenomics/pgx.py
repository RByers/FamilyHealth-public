#!/usr/bin/env python3
"""Pharmacogenomics from CPIC: which genes matter for a drug, and what a genotype file shows for them.

    pgx.py pairs --drug sertraline | --gene CYP2C19     gene-drug pairs with CPIC evidence level
    pgx.py recs  sertraline                            CPIC's recommendation for each phenotype
    pgx.py alleles CYP2C19 [--all]                     star alleles: function and defining variants
    pgx.py check GENOME CYP2C19 CYP2C9 ...             the defining variants found in a genotype file

Allele definitions come live from api.cpicpgx.org (nothing is hard-coded), and
the genotype file is read locally: only gene and drug names are sent. Stdlib only.

`check` reports variants. It does NOT call a diplotype or a metaboliser status:
on array data most defining variants are untested, and an untested variant is
unknown, not normal.
"""

import argparse
import bisect
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "snp-lookup"))
from genome import Genome, LOW_DEPTH  # noqa: E402  (sibling skill: the genotype-file reader)

API = "https://api.cpicpgx.org/v1"
UA = "familyhealth-research/1"            # CPIC refuses Python's default User-Agent
UNRESOLVABLE = {
    "CYP2D6": "whole-gene deletion (*5), duplications and CYP2D7 hybrids decide the phenotype and no SNP file shows them: "
              "CYP2D6 status is UNRESOLVED from this data whatever is listed below",
    "HLA-A": "HLA alleles need HLA typing; CPIC defines them by no SNP",
    "HLA-B": "HLA alleles need HLA typing; CPIC defines them by no SNP",
    "UGT1A1": "the common *28 allele is a TA-repeat length that arrays do not measure",
    "G6PD": "X-linked: males have one copy, so read a single letter as the whole genotype",
}


def get(path, params):
    url = API + path + "?" + urllib.parse.urlencode(params, safe="*,().")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        sys.exit(f"CPIC API HTTP {e.code}: {e.read()[:200].decode('utf-8', 'replace')}")
    except urllib.error.URLError as e:
        sys.exit(f"cannot reach api.cpicpgx.org: {e.reason}")


def cmd_pairs(a):
    p = {"select": "drugname,genesymbol,cpiclevel,clinpgxlevel,pgxtesting,usedforrecommendation,guidelinename,guidelineurl",
         "order": "cpiclevel,drugname,genesymbol"}
    if a.drug:
        p["drugname"] = "eq." + a.drug.lower()
    if a.gene:
        p["genesymbol"] = "eq." + a.gene.upper()
    rows = get("/pair_view", p)
    if not rows:
        print("no CPIC gene-drug pair on record (check the generic name). That means CPIC has not assessed it,\n"
              "not that genes are irrelevant: check the label's pharmacogenomics text (drug-info skill) and FDA's table.")
        return
    print("drug\tgene\tCPIC level\tin a guideline?\tFDA label testing\tguideline")
    for r in rows:
        print(f"{r['drugname']}\t{r['genesymbol']}\t{r['cpiclevel']}\t{r['usedforrecommendation']}\t{r.get('pgxtesting') or '-'}\t"
              f"{r.get('guidelinename') or '-'} {r.get('guidelineurl') or ''}")
    print("# Level A or B: genotype should (A) or could (B) change prescribing, and a guideline exists or is planned.\n"
          "# Level C or D: evidence too weak or no prescribing action; do not present these as actionable.")


def cmd_recs(a):
    rows = get("/recommendation_view", {"drugname": "eq." + a.drug.lower(),
                                         "select": "phenotypes,activityscore,implications,drugrecommendation,classification,comments,population,guidelinename,guidelineurl"})
    if not rows:
        print("CPIC has no recommendation for this drug. See `pgx.py pairs --drug` for its evidence level.")
        return
    print(f"# {rows[0]['guidelinename']}  {rows[0]['guidelineurl']}")
    for r in sorted(rows, key=lambda r: json.dumps(r["phenotypes"], sort_keys=True)):
        ph = "; ".join(f"{g} {v}" + (f" (activity score {r['activityscore'][g]})" if (r.get("activityscore") or {}).get(g) not in (None, "n/a") else "")
                       for g, v in sorted(r["phenotypes"].items()))
        print(f"\n{ph}" + (f"  [{r['population']}]" if r.get("population") not in (None, "general") else ""))
        print(f"  implication: {'; '.join(f'{g}: {v}' for g, v in sorted((r.get('implications') or {}).items()))}")
        print(f"  recommendation ({r['classification']}): {r['drugrecommendation']}")
        if r.get("comments") and r["comments"] != "n/a":
            print(f"  comments: {r['comments']}")
    print("\n# These are CPIC's words for prescribers. They assume a clinically confirmed genotype, and other medicines can\n"
          "# change the effective phenotype (phenoconversion). Take them to the prescriber or pharmacist; never act on them alone.")


def definitions(gene):
    """(alleles, locations): alleles = [dict(name, function, activity, structural, variants=[(location, allele)])]."""
    gene = gene.upper()
    locs = {x["id"]: x for x in get("/sequence_location", {"genesymbol": "eq." + gene, "limit": 5000,
                                                           "select": "id,name,chromosomelocation,proteinlocation,dbsnpid,position"})}
    for x in locs.values():
        m = re.fullmatch(r"g\.\d+([ACGT])>([ACGT])", x.get("chromosomelocation") or "")
        x["ref"], x["alt"] = m.groups() if m else (None, None)
    alle = get("/allele", {"genesymbol": "eq." + gene, "limit": 5000,
                           "select": "name,definitionid,clinicalfunctionalstatus,activityvalue"})
    if not alle:
        sys.exit(f"CPIC has no allele definitions for {gene}")
    defs = {x["id"]: x for x in get("/allele_definition", {"genesymbol": "eq." + gene, "limit": 5000,
                                                           "select": "id,structuralvariation,matchesreferencesequence"})}
    vals = {}
    ids = [str(x["definitionid"]) for x in alle]
    for i in range(0, len(ids), 150):
        for v in get("/allele_location_value", {"alleledefinitionid": f"in.({','.join(ids[i:i + 150])})", "limit": 20000}):
            vals.setdefault(v["alleledefinitionid"], []).append(v)
    out = []
    for x in alle:
        variants = []
        for v in vals.get(x["definitionid"], []):
            loc = locs.get(v["locationid"])
            if loc and v["variantallele"] != loc["ref"]:
                variants.append((loc, v["variantallele"]))
        d = defs.get(x["definitionid"], {})
        out.append(dict(name=x["name"], function=x.get("clinicalfunctionalstatus") or "unknown", activity=x.get("activityvalue"),
                        structural=bool(d.get("structuralvariation")), reference=bool(d.get("matchesreferencesequence")),
                        variants=variants))

    def key(al):
        m = re.match(r"\*(\d+)", al["name"])
        return (0, int(m.group(1)), al["name"]) if m else (1, 0, al["name"])
    return sorted(out, key=key), locs


def show_variant(loc, allele):
    return f"{loc.get('dbsnpid') or loc.get('chromosomelocation')}:{allele}" + (f" ({loc['proteinlocation']})" if loc.get("proteinlocation") else "")


def cmd_alleles(a):
    alleles, _ = definitions(a.gene)
    print(f"# {a.gene.upper()}: {len(alleles)} alleles in CPIC. Variant letters are on the plus strand of GRCh38, as array files report.")
    if a.gene.upper() in UNRESOLVABLE:
        print(f"# NOTE: {UNRESOLVABLE[a.gene.upper()]}")
    shown = 0
    for al in alleles:
        if not a.all and al["function"].lower() in ("unknown", "uncertain function", "unknown function"):
            continue
        shown += 1
        what = ("reference sequence" if al["reference"] else "STRUCTURAL (deletion, duplication or hybrid: not visible in SNP data)"
                if al["structural"] else " + ".join(show_variant(l, v) for l, v in al["variants"]) or "no variant listed")
        print(f"{al['name']}\t{al['function']}" + (f" (activity {al['activity']})" if al["activity"] else "") + f"\t{what}")
    if shown < len(alleles):
        print(f"# {len(alleles) - shown} alleles of unknown or uncertain function hidden (--all shows them)")
    print("# An allele is present only if ALL its listed variants are on the same chromosome copy. Many alleles share variants.")


def read_calls(path, data):
    """({location id: genotype letters, e.g. 'AG'}, Genome, notes) for every CPIC position the file has data for.

    Arrays are matched by rsID. Sequencing VCFs are matched by GRCh38 position, because a VCF names only
    variant sites: a homozygous-reference genotype sits unnamed inside a reference block."""
    by_rs, by_pos, starts = {}, {}, {}
    for gene, (alleles, locs) in data.items():
        chrom = (get("/gene", {"symbol": "eq." + gene, "select": "chr"}) or [{}])[0].get("chr", "").replace("chr", "")
        for loc in locs.values():
            if loc.get("dbsnpid"):
                by_rs.setdefault(loc["dbsnpid"].lower(), []).append(loc)
            if loc["ref"] and loc.get("position") and chrom:
                by_pos.setdefault((chrom, int(loc["position"])), []).append(loc)
                starts.setdefault(chrom, []).append(int(loc["position"]))
    for v in starts.values():
        v.sort()
    g = Genome(path)
    calls, weak = {}, 0
    it = iter(g)
    first = next(it, None)
    vcf = g.format == "vcf"
    by_position = vcf and (g.build or "").startswith("GRCh38")

    def handle(rec):
        nonlocal weak
        if not by_position:
            for loc in by_rs.get(rec.rsid.lower(), []):
                if rec.gt != "--":
                    calls[loc["id"]] = rec.gt.replace("/", "")
            return
        lst = starts.get(rec.chrom)
        if not lst or not rec.pos.isdigit():
            return
        pos = int(rec.pos)
        low = rec.depth is not None and rec.depth < LOW_DEPTH
        if rec.end:
            lo = bisect.bisect_left(lst, pos)
            for q in lst[lo:bisect.bisect_right(lst, rec.end)]:
                for loc in by_pos[(rec.chrom, q)]:
                    if rec.gt == "--" or low:
                        weak += 1
                    else:
                        calls[loc["id"]] = loc["ref"] * 2
            return
        for loc in by_pos.get((rec.chrom, pos), []):
            alleles = rec.gt.split("/")
            if rec.gt == "--" or low or "LOW-QUAL" in rec.note:
                weak += 1
            elif len(rec.ref) == 1 and rec.ref == loc["ref"] and all(len(x) == 1 for x in alleles):
                calls[loc["id"]] = "".join(alleles)
            # an indel record anchored here says nothing certain about the single base: leave it uncalled
    if first:
        handle(first)
    for rec in it:
        handle(rec)
    return calls, g, by_position, weak


def cmd_check(a):
    data = {g.upper(): definitions(g) for g in a.genes}
    calls, g, by_position, weak = read_calls(a.genome, data)
    vcf = g.format == "vcf"
    print(f"# {os.path.basename(a.genome)} ({g.format}, {g.build or 'build unknown'}); CPIC allele definitions fetched today")
    if by_position:
        print("# Sequencing file: single-base positions matched by GRCh38 coordinate, reference blocks counted as reference."
              + (f" {weak} positions had too few reads or low quality and are treated as untested." if weak else "")
              + "\n# Alleles defined by an insertion, deletion or repeat are NOT evaluated here. PharmCAT is the proper tool (TODO.md).")
    elif vcf:
        print("# VCF not on GRCh38: matched by rsID only, which misses every homozygous-reference position. Treat as incomplete.")
    for gene, (alleles, locs) in data.items():
        used = {}                                   # location id -> [(allele name, variant allele, function)]
        for al in alleles:
            for loc, v in al["variants"]:
                used.setdefault(loc["id"], []).append((al["name"], v, al["function"]))
        # a variant carried by most alleles is the gene's common backbone (the reference genome has the rare letter)
        backbone = {lid for lid, uses in used.items() if len({n for n, _, _ in uses}) > len(alleles) / 2}
        rows, tested, nonref = [], 0, {}
        for lid, uses in used.items():
            if lid in backbone or lid not in calls:
                continue
            tested += 1
            for name, v, fn in uses:
                if len(v) == 1 and v in "ACGT" and v in calls[lid]:
                    nonref.setdefault(lid, []).append((name, v, fn))
            if lid in nonref or a.verbose:
                rows.append((locs[lid], calls[lid], nonref.get(lid, [])))
        structural = [al["name"] for al in alleles if al["structural"]]
        unevaluated = sum(1 for lid in used if lid not in backbone and not locs[lid]["ref"])
        print(f"\n## {gene}")
        if gene in UNRESOLVABLE:
            print(f"!! {UNRESOLVABLE[gene]}")
        print(f"allele-defining positions with data in this file: {tested} of {len(used) - len(backbone)}"
              + (f" ({unevaluated} are indels or repeats, not evaluated)" if by_position and unevaluated else "")
              + (f"; {len(structural)} structural alleles are invisible" if structural else ""))
        blind = [al for al in alleles if al["variants"] and al["function"].lower() in ("no function", "decreased function", "increased function")
                 and not any(l["id"] in calls for l, _ in al["variants"] if l["id"] not in backbone)]
        if blind:
            print(f"altered-function alleles this file says nothing about ({len(blind)}): " + " ".join(al["name"] for al in blind[:40])
                  + (" ..." if len(blind) > 40 else ""))
        if not rows:
            print("no variant allele found at the positions with data" + ("" if tested else " (there were none)"))
        for loc, gt, hits in rows:
            copies = max((gt.count(v) for _, v, _ in hits), default=0)
            print(f"  {loc.get('dbsnpid')}  {loc.get('proteinlocation') or loc.get('name')}  ref {loc['ref'] or '?'}  genotype {gt}"
                  + (f"  -> {copies} cop{'y' if copies == 1 else 'ies'} of a variant allele" if hits else "  (reference)"))
            byfn = {}
            for name, v, fn in hits:
                if name not in byfn.setdefault(fn, []):
                    byfn[fn].append(name)
            for fn, names in sorted(byfn.items()):
                print(f"      part of: {' '.join(names[:14])}{' ...' if len(names) > 14 else ''}  [{fn}]")
        present = []
        for al in alleles:
            rest = [(l, v) for l, v in al["variants"] if l["id"] not in backbone]
            core = [(l, v) for l, v in rest if len(v) == 1 and v in "ACGT"]       # other letters are IUPAC "either" codes
            if core and all(len(v) == 1 for _, v in rest) and all(v in calls.get(l["id"], "") for l, v in core):
                present.append(f"{al['name']} [{al['function']}]")
        if present:
            print("  alleles whose every required variant is present (candidates only: phase and unevaluated alleles unknown):\n    "
                  + "; ".join(present[:20]) + (" ..." if len(present) > 20 else ""))
    print("\n# Read this as: which known variants were seen. It is not a star-allele call or a metaboliser status.\n"
          "# - A position without data is unknown, not normal. Tools that assume normal there turn missing data into '*1'.\n"
          "# - Consumer genotypes are not clinical grade: confirm with an accredited pharmacogenomic test before anyone acts.\n"
          "# - Other medicines can override the genes (a strong CYP2D6 or CYP2C19 inhibitor makes a normal metaboliser poor).\n"
          "# - Discuss with the prescriber or pharmacist; never change a medicine or dose because of this output.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("pairs")
    s.add_argument("--drug")
    s.add_argument("--gene")
    s.set_defaults(fn=cmd_pairs)
    s = sub.add_parser("recs")
    s.add_argument("drug")
    s.set_defaults(fn=cmd_recs)
    s = sub.add_parser("alleles")
    s.add_argument("gene")
    s.add_argument("--all", action="store_true")
    s.set_defaults(fn=cmd_alleles)
    s = sub.add_parser("check")
    s.add_argument("genome")
    s.add_argument("genes", nargs="+")
    s.add_argument("--verbose", action="store_true", help="also list tested positions that are reference")
    s.set_defaults(fn=cmd_check)
    a = ap.parse_args()
    if a.cmd == "pairs" and not (a.drug or a.gene):
        ap.error("pairs needs --drug or --gene")
    try:
        a.fn(a)
    except BrokenPipeError:
        pass


if __name__ == "__main__":
    main()
