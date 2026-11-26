#!/usr/bin/env python3
"""Public annotation for a variant: what it is, where it is, and what is known about it.

    variant.py info   rs1801133 [...]      positions on GRCh37/38, plus-strand alleles, gene and strand,
                                           coding/protein change, ClinVar summary, population frequency
    variant.py positions rs1801133 rs429358 [--build GRCh38]   rsID -> chrom:pos, to look up in a VCF
    variant.py find   'HFE C282Y'          gene + protein change (or any text) -> rsID, via LitVar2
    variant.py papers rs1800562            PMIDs that mention the variant (LitVar2 text mining)
    variant.py gwas   rs1801133 [--max 15] GWAS Catalog associations, smallest p-value first
    variant.py vep    rs1801133 | 'NM_005957.5:c.665C>T'    consequence and in-silico scores (GRCh38)
    variant.py liftover 19:45411941 [--to GRCh38]            convert a position between builds

Stdlib only. Sends only the identifier it is given, never a genotype.
Hosts: api.ncbi.nlm.nih.gov, www.ncbi.nlm.nih.gov, www.ebi.ac.uk, rest.ensembl.org, grch37.rest.ensembl.org.
All positions printed are 1-based (VCF style) and all alleles are on the plus strand.
"""

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "familyhealth-research/1"     # several of these APIs refuse Python's default
_last = {}


def get(url, params=None, gap=0.4, missing_ok=False):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    host = urllib.parse.urlsplit(url).netloc
    for attempt in range(3):
        wait = _last.get(host, 0) + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Content-Type": "application/json",
                                                       "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in (400, 404) and missing_ok:
                return None
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            sys.exit(f"HTTP {e.code} from {host}: {e.read()[:200].decode('utf-8', 'replace')}")
        except urllib.error.URLError as e:
            if attempt < 2:
                time.sleep(2)
                continue
            sys.exit(f"cannot reach {host}: {e.reason}")


def rsnum(s):
    m = re.fullmatch(r"rs(\d+)", s.strip(), re.I)
    if not m:
        sys.exit(f"{s!r} is not an rsID; use `variant.py find` to turn a gene and protein change into one")
    return m.group(1)


def refsnp(num):
    """NCBI record, following merges. Returns (current rs number, json) or (num, None)."""
    for _ in range(4):
        d = get(f"https://api.ncbi.nlm.nih.gov/variation/v0/refsnp/{num}", missing_ok=True)
        if not d:
            return num, None
        merged = (d.get("merged_snapshot_data") or {}).get("merged_into")
        if merged:
            num = merged[0]
            continue
        return num, d
    return num, None


def cmd_info(a):
    for q in a.ids:
        asked = rsnum(q)
        num, d = refsnp(asked)
        print(f"== rs{num}" + (f"  (rs{asked} was merged into it)" if num != asked else ""))
        if not d or "primary_snapshot_data" not in d:
            print("  not found in dbSNP (withdrawn, or never existed)")
            continue
        p = d["primary_snapshot_data"]
        alleles = []          # plus-strand (ref, alt) per allele index, from the GRCh38 placement
        for pl in p["placements_with_allele"]:
            asm = [t["assembly_name"] for t in pl["placement_annot"]["seq_id_traits_by_assembly"]]
            if not asm or not pl["seq_id"].startswith("NC_"):
                continue
            sp = [x["allele"]["spdi"] for x in pl["alleles"] if "spdi" in x["allele"]]
            if not sp:
                continue
            chrom = {"23": "X", "24": "Y", "12920": "MT"}.get(str(int(pl["seq_id"][3:9])), str(int(pl["seq_id"][3:9])))
            ref = sp[0]["deleted_sequence"]
            alts = [s["inserted_sequence"] for s in sp if s["inserted_sequence"] != s["deleted_sequence"]]
            print(f"  {asm[0].split('.')[0]:7} {chrom}:{sp[0]['position'] + 1}  ref {ref or '-'}  alt {','.join(x or '-' for x in alts)}"
                  + ("" if len(ref) == 1 and all(len(x) == 1 for x in alts) else
                     "   (indel/repeat: position is the first changed base after NCBI normalisation; VCF files anchor one base earlier)"))
            if pl.get("is_ptlp"):
                alleles = [(s["deleted_sequence"], s["inserted_sequence"]) for s in sp]
        print(f"  type: {p.get('variant_type')}; alleles above are on the PLUS strand, as array files report them")
        for i, ann in enumerate(p["allele_annotations"]):
            ref, alt = alleles[i] if i < len(alleles) else ("?", "?")
            genes = []
            for asm in ann.get("assembly_annotation", [])[:1]:
                for g in asm.get("genes", []):
                    hg = [r.get("hgvs") for r in g.get("rnas", []) if r.get("hgvs")]
                    prot = []
                    for r in g.get("rnas", []):
                        s = ((r.get("protein") or {}).get("variant") or {}).get("spdi")
                        if s and s["deleted_sequence"] != s["inserted_sequence"]:
                            prot.append(f"p.{s['deleted_sequence']}{s['position'] + 1}{s['inserted_sequence']}")
                    genes.append(f"{g['locus']} ({g['orientation']} strand) " + "; ".join(dict.fromkeys(hg[:3] + prot[:2])))
            if i == 0:
                for g in genes:
                    print(f"  gene: {g.split(') ')[0]})")
                    if "minus" in g:
                        print("        minus-strand gene: papers that write the change in coding terms use the COMPLEMENT "
                              "of the plus-strand letters (A<->T, C<->G)")
                continue
            freq = []
            for f in ann.get("frequency", []):
                if f["study_name"] in ("GnomAD_genomes", "GnomAD_exomes", "1000Genomes_30X", "ALFA", "TOPMED") and f["total_count"]:
                    freq.append(f"{f['study_name']} {f['allele_count'] / f['total_count']:.4g} ({f['allele_count']}/{f['total_count']})")
            clin = {}
            for c in ann.get("clinical", []):
                key = ("/".join(c.get("clinical_significances", [])), c.get("review_status", ""))
                clin.setdefault(key, []).extend(c.get("disease_names", []))
            print(f"  allele {ref}>{alt}:")
            for g in genes:
                print(f"    {g}")
            print(f"    frequency: {'; '.join(freq) or 'none recorded (rare or unobserved)'}")
            for (sig, rev), names in sorted(clin.items()):
                names = list(dict.fromkeys(n for n in names if n not in ("not provided", "not specified")))
                print(f"    ClinVar: {sig} [{rev}] {'; '.join(names[:6])}{' ...' if len(names) > 6 else ''}")
            if not clin:
                print("    ClinVar: no record for this allele")
        print(f"  cited in {len(d.get('citations', []))} PubMed records (dbSNP); "
              f"https://www.ncbi.nlm.nih.gov/snp/rs{num}  https://www.ncbi.nlm.nih.gov/clinvar/?term=rs{num}")
    print("\n# ClinVar lines are per condition and per submitter group: read the review status. "
          "'no_assertion_criteria_provided' is an unreviewed claim.")


def cmd_positions(a):
    """rsID -> chrom:pos in one build, in the form genome.py lookup takes."""
    for q in a.ids:
        num, d = refsnp(rsnum(q))
        hit = None
        for pl in ((d or {}).get("primary_snapshot_data") or {}).get("placements_with_allele", []):
            asm = [t["assembly_name"] for t in pl["placement_annot"]["seq_id_traits_by_assembly"]]
            sp = [x["allele"]["spdi"] for x in pl["alleles"] if "spdi" in x["allele"]]
            if asm and asm[0].startswith(a.build) and pl["seq_id"].startswith("NC_") and sp:
                n = int(pl["seq_id"][3:9])
                chrom = {23: "X", 24: "Y", 12920: "MT"}.get(n, str(n))
                snv = len(sp[0]["deleted_sequence"]) == 1 and all(len(x["inserted_sequence"]) == 1 for x in sp)
                # the reference is whichever record inserts what it deletes: don't rely on it being first
                alts = ",".join(x["inserted_sequence"] or "-" for x in sp if x["inserted_sequence"] != x["deleted_sequence"])
                hit = (f"{chrom}:{sp[0]['position'] + 1}\tref {sp[0]['deleted_sequence'] or '-'} alt {alts}"
                       + ("" if snv else "\tINDEL: files write these one base earlier; look at the surrounding positions too"))
        print(f"rs{num}\t{hit or 'not placed on ' + a.build}")


def litvar(query):
    return get("https://www.ncbi.nlm.nih.gov/research/litvar2-api/variant/autocomplete/", {"query": query}, missing_ok=True) or []


def cmd_find(a):
    hits = litvar(a.query)
    if not hits:
        sys.exit("no variant found; try 'GENE p.X123Y' with one-letter amino acids, or the HGVS in `variant.py vep`")
    for h in hits[:a.max]:
        print(f"{h.get('rsid') or h.get('_id')}\t{','.join(h.get('gene') or [])}\t{h.get('hgvs') or h.get('name')}\t"
              f"{h.get('pmids_count', 0)} papers")
    print("# text-mined matches: confirm with `variant.py info` that the gene and protein change agree")


def cmd_papers(a):
    hits = [h for h in litvar(a.rsid) if (h.get("rsid") or "").lower() == a.rsid.lower()]
    if not hits:
        sys.exit("LitVar2 has no entry for this variant (it may still appear in papers under another name)")
    vid = hits[0]["_id"]
    d = get("https://www.ncbi.nlm.nih.gov/research/litvar2-api/variant/get/" + urllib.parse.quote(vid, safe="") + "/publications")
    pm = sorted(d.get("pmids", []), reverse=True)
    print(f"# {a.rsid} {','.join(hits[0].get('gene') or [])} {hits[0].get('hgvs') or ''}: {d.get('pmids_count')} papers "
          f"mention it (text mining; newest PMIDs first)")
    print(" ".join(str(x) for x in pm[:a.max]))
    print("# read them with: .agents/skills/health-research/lit.py show PMID ...")


def cmd_gwas(a):
    d = get("https://www.ebi.ac.uk/gwas/rest/api/v2/associations",
            {"rs_id": a.rsid, "size": a.max, "sort": "p_value", "direction": "asc"}, missing_ok=True)
    items = ((d or {}).get("_embedded") or {}).get("associations", [])
    total = ((d or {}).get("page") or {}).get("totalElements", len(items))
    print(f"# GWAS Catalog: {total} associations for {a.rsid}; showing {len(items)}")
    print("p-value\teffect-allele\tfreq\teffect\ttrait\tPMID\tstudy")
    for x in items:
        eff = x.get("beta") or (f"OR {x['or_value']}" if x.get("or_value") else "-")
        print(f"{x.get('pvalue_mantissa')}e{x.get('pvalue_exponent')}\t{','.join(x.get('snp_effect_allele') or ['?'])}\t"
              f"{x.get('risk_frequency') or '-'}\t{eff}\t{'; '.join(x.get('reported_trait') or [])}\t"
              f"{x.get('pubmed_id')}\t{x.get('accession_id')}")
    print("# Effect alleles are AS THE PAPER REPORTED THEM, sometimes on the gene's strand, and '?' when not given: check\n"
          "# them against the plus-strand alleles from `variant.py info` before applying them to a genotype.\n"
          "# GWAS effects are population averages and usually small; an association is not a diagnosis.")


def cmd_vep(a):
    q = a.variant.strip()
    kind = "id" if re.fullmatch(r"rs\d+", q, re.I) else "hgvs"
    d = get(f"https://rest.ensembl.org/vep/human/{kind}/{urllib.parse.quote(q, safe=':')}",
            {"AlphaMissense": 1, "CADD": 1, "REVEL": 1, "SpliceAI": 1, "canonical": 1, "pick": 1, "hgvs": 1}, missing_ok=True)
    if not d:
        sys.exit("Ensembl could not interpret that; give an rsID or HGVS such as NM_005957.5:c.665C>T or 1:g.11796321G>A")
    for x in d:
        print(f"== {x.get('id') or x.get('input')}  GRCh38 {x.get('seq_region_name')}:{x.get('start')}  alleles {x.get('allele_string')} "
              f"({'plus strand' if x.get('strand', 1) == 1 else 'MINUS strand, as written in the input: complement for array files'})"
              f"  most severe: {x.get('most_severe_consequence')}")
        for t in x.get("transcript_consequences", []):
            am = t.get("alphamissense") or {}
            sp = t.get("spliceai") or {}
            print(f"  allele {t.get('variant_allele')}: {t.get('gene_symbol')} {t.get('transcript_id')} (gene strand {t.get('strand')}) "
                  f"{','.join(t.get('consequence_terms', []))} {t.get('hgvsc', '')} {t.get('hgvsp', '')} "
                  f"amino acids {t.get('amino_acids', '-')} at {t.get('protein_start', '-')}")
            print(f"    CADD {t.get('cadd_phred', '-')}  REVEL {t.get('revel', '-')}  AlphaMissense {am.get('am_pathogenicity', '-')} "
                  f"({am.get('am_class', '-')})  SIFT {t.get('sift_prediction', '-')}  PolyPhen {t.get('polyphen_prediction', '-')}  "
                  f"SpliceAI max {max([v for k, v in sp.items() if k.startswith('DS_')] or ['-'])}")
        for c in x.get("colocated_variants", []):
            if c.get("id", "").startswith("rs"):
                fr = c.get("frequencies") or {}
                bits = [f"{al}: gnomAD genomes {v.get('gnomadg', '-')}, exomes {v.get('gnomade', '-')}" for al, v in fr.items()]
                print(f"  known as {c['id']}; clinical significance on record: {','.join(c.get('clin_sig', [])) or '-'}; {'; '.join(bits)}")
    print("# In-silico scores predict whether a protein change is disruptive, not whether it causes disease, and they\n"
          "# mislabel common harmless variants. Check the population frequency and ClinVar before giving them any weight.")


def cmd_liftover(a):
    m = re.fullmatch(r"(?:chr)?([0-9XYMT]+):(\d+)", a.pos, re.I)
    if not m:
        sys.exit("position must look like 19:45411941")
    src = "GRCh37" if a.to == "GRCh38" else "GRCh38"
    host = "grch37.rest.ensembl.org" if src == "GRCh37" else "rest.ensembl.org"
    d = get(f"https://{host}/map/human/{src}/{m.group(1)}:{m.group(2)}..{m.group(2)}:1/{a.to}")
    maps = d.get("mappings", [])
    if not maps:
        sys.exit(f"{a.pos} ({src}) has no equivalent on {a.to}")
    for x in maps:
        mp = x["mapped"]
        print(f"{src} {m.group(1)}:{m.group(2)} -> {a.to} {mp['seq_region_name']}:{mp['start']}"
              + ("" if mp.get("strand", 1) == 1 else "  (STRAND FLIPPED: complement the alleles)"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("info")
    s.add_argument("ids", nargs="+")
    s.set_defaults(fn=cmd_info)
    s = sub.add_parser("positions")
    s.add_argument("ids", nargs="+")
    s.add_argument("--build", default="GRCh38", choices=["GRCh37", "GRCh38"])
    s.set_defaults(fn=cmd_positions)
    s = sub.add_parser("find")
    s.add_argument("query")
    s.add_argument("--max", type=int, default=8)
    s.set_defaults(fn=cmd_find)
    s = sub.add_parser("papers")
    s.add_argument("rsid")
    s.add_argument("--max", type=int, default=40)
    s.set_defaults(fn=cmd_papers)
    s = sub.add_parser("gwas")
    s.add_argument("rsid")
    s.add_argument("--max", type=int, default=15)
    s.set_defaults(fn=cmd_gwas)
    s = sub.add_parser("vep")
    s.add_argument("variant")
    s.set_defaults(fn=cmd_vep)
    s = sub.add_parser("liftover")
    s.add_argument("pos")
    s.add_argument("--to", default="GRCh38", choices=["GRCh37", "GRCh38"])
    s.set_defaults(fn=cmd_liftover)
    a = ap.parse_args()
    try:
        a.fn(a)
    except BrokenPipeError:
        pass


if __name__ == "__main__":
    main()
