#!/usr/bin/env python3
"""Look up drug labels, classes, Canadian products and label-stated interactions.

    drug.py label  DRUG [--section drug_interactions] [--list]   US label text (openFDA)
    drug.py classes DRUG                    RxNorm id, ATC class, mechanism / effect classes
    drug.py canada BRAND | --din DIN        Health Canada product, ingredients, ATC, monograph PDF
    drug.py interactions DRUG DRUG [DRUG...] [--term sertraline=SSRI,serotonergic]
                                            what each drug's label says about the others
    drug.py faers  DRUG [--max 15]          most-reported reactions (NOT rates, NOT causation)

DRUG is a generic (ingredient) name. Stdlib only. Sends drug names only.
Hosts: api.fda.gov, rxnav.nlm.nih.gov, health-products.canada.ca.
There is no free interaction-checker API (NLM's ended January 2024): `interactions`
searches label text, so "nothing found" never means "no interaction".
"""

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "familyhealth-research/1"
INTERACTION_SECTIONS = ["boxed_warning", "contraindications", "warnings_and_cautions", "warnings", "precautions",
                        "drug_interactions", "clinical_pharmacology", "pharmacokinetics"]
SKIP_KEYS = {"openfda", "id", "set_id", "version", "effective_time", "spl_product_data_elements",
             "package_label_principal_display_panel"}


def get_json(url, params=None, missing_ok=False):
    if params:
        url += "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote, safe=':"+')
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8", "replace") or "null")
        except urllib.error.HTTPError as e:
            if e.code == 404 and missing_ok:
                return None
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            sys.exit(f"HTTP {e.code} from {urllib.parse.urlsplit(url).netloc}")
        except urllib.error.URLError as e:
            if attempt < 2:
                time.sleep(2)
                continue
            sys.exit(f"cannot reach {urllib.parse.urlsplit(url).netloc}: {e.reason}")


def fda_label(drug):
    """The most recently updated single-ingredient US prescription or OTC label for a generic name."""
    q = f'openfda.generic_name:"{drug}"'
    for extra in (" AND _exists_:drug_interactions", ""):
        d = get_json("https://api.fda.gov/drug/label.json",
                     {"search": q + extra, "sort": "effective_time:desc", "limit": 25}, missing_ok=True)
        # "magnesium" must not match "esomeprazole magnesium": the name has to lead the generic name
        results = [r for r in (d or {}).get("results", [])
                   if any(g.lower().startswith(drug.lower()) for g in r.get("openfda", {}).get("generic_name", []))]
        single = [r for r in results if len(r.get("openfda", {}).get("substance_name", ["?", "?"])) == 1]
        if single or results:
            return (single or results)[0], (d["meta"]["results"]["total"], bool(single))
    return None, (0, False)


def label_header(r, meta):
    o = r.get("openfda", {})
    t = r.get("effective_time", "?")
    return (f"# US label via openFDA: {', '.join(o.get('brand_name', ['?']))} ({', '.join(o.get('generic_name', ['?']))}), "
            f"{', '.join(o.get('manufacturer_name', ['?']))}, effective {t[:4]}-{t[4:6]}-{t[6:8]}, set_id {r.get('set_id')}\n"
            f"# one of {meta[0]} labels for this name" + ("" if meta[1] else "; NOTE: a combination product, no single-ingredient label found")
            + f"\n# https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={r.get('set_id')}")


def cmd_label(a):
    r, meta = fda_label(a.drug)
    if not r:
        sys.exit(f"no US label found for {a.drug!r}: check the spelling, use the generic name; supplements have no label")
    print(label_header(r, meta))
    sections = sorted(k for k in r if k not in SKIP_KEYS and not k.endswith("_table"))
    if a.list or not a.section:
        print("sections: " + " ".join(sections))
        if not a.section:
            return
    for s in a.section:
        if s not in r:
            print(f"\n## {s}: not in this label")
            continue
        print(f"\n## {s}\n" + "\n\n".join(r[s]))


def rx_classes(drug):
    """{'rxcui':..., 'ATC': [...], 'MOA': [...], 'PE': [...], 'EPC': [...]} for an ingredient name."""
    out = {"rxcui": None, "ATC": set(), "MOA": set(), "PE": set(), "EPC": set()}
    d = get_json("https://rxnav.nlm.nih.gov/REST/rxcui.json", {"name": drug, "search": 2})
    ids = (d or {}).get("idGroup", {}).get("rxnormId") or []
    out["rxcui"] = ids[0] if ids else None
    for src, relas in (("ATC", None), ("MEDRT", "has_moa has_pe"), ("FDASPL", "has_epc")):
        p = {"drugName": drug, "relaSource": src}
        if relas:
            p["relas"] = relas
        d = get_json("https://rxnav.nlm.nih.gov/REST/rxclass/class/byDrugName.json", p, missing_ok=True)
        for x in ((d or {}).get("rxclassDrugInfoList") or {}).get("rxclassDrugInfo", []):
            if x.get("minConcept", {}).get("tty") not in ("IN", "PIN", "MIN"):
                continue
            c = x["rxclassMinConceptItem"]
            kind = "ATC" if src == "ATC" else c.get("classType", "")
            if kind in out:
                out[kind].add(c["className"])
    return out


def cmd_classes(a):
    c = rx_classes(a.drug)
    print(f"{a.drug}: RxCUI {c['rxcui'] or 'NOT FOUND in RxNorm (US vocabulary; try the ingredient name)'}")
    for k, label in (("ATC", "ATC class"), ("EPC", "FDA pharmacologic class"), ("MOA", "mechanism of action"),
                     ("PE", "physiologic effect")):
        print(f"  {label}: {'; '.join(sorted(c[k])) or '-'}")


def cmd_canada(a):
    base = "https://health-products.canada.ca/api/drug/"
    p = {"lang": "en", "type": "json"}
    p.update({"din": a.din} if a.din else {"brandname": a.brand})
    prods = get_json(base + "drugproduct/", p) or []
    if isinstance(prods, dict):
        prods = [prods]
    if not prods:
        sys.exit("no Health Canada product found (brand names must match the start of the registered name)")
    for pr in prods[:a.max]:
        code = pr["drug_code"]
        ings = get_json(base + "activeingredient/", {"lang": "en", "type": "json", "id": code}) or []
        atc = get_json(base + "therapeuticclass/", {"lang": "en", "type": "json", "id": code}) or []
        atc = atc if isinstance(atc, list) else [atc]
        print(f"{pr.get('brand_name')}  DIN {pr.get('drug_identification_number')}  {pr.get('company_name')}  "
              f"(updated {pr.get('last_update_date')})")
        for i in ings if isinstance(ings, list) else [ings]:
            print(f"  ingredient: {i.get('ingredient_name')} {i.get('strength', '')} {i.get('strength_unit', '')}")
        for t in atc:
            print(f"  ATC: {t.get('tc_atc_number', '')} {t.get('tc_atc', '')}")
        page = f"https://health-products.canada.ca/dpd-bdpp/info?lang=eng&code={code}"
        pm = "-"
        try:
            req = urllib.request.Request(page, headers={"User-Agent": UA})
            html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
            m = re.search(r"https://pdf\.hres\.ca/dpd_pm/\d+\.PDF", html, re.I)
            pm = m.group(0) if m else "none linked"
        except (urllib.error.URLError, OSError):
            pm = "(product page not reachable)"
        print(f"  product page: {page}\n  product monograph PDF: {pm}")
    if len(prods) > a.max:
        print(f"# {len(prods) - a.max} more products (other strengths or makers); use --max or --din")


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.;:])\s+(?=[A-Z0-9(\[])", text) if s.strip()]


def cmd_interactions(a):
    extra = {}
    for t in a.term or []:
        k, _, v = t.partition("=")
        extra.setdefault(k.lower(), []).extend(x for x in v.split(",") if x)
    info = {}
    for d in a.drugs:
        r, meta = fda_label(d)
        c = rx_classes(d)
        info[d] = dict(label=r, meta=meta, terms=[d] + sorted(c["ATC"] | c["EPC"]) + extra.get(d.lower(), []))
        print(f"# {d}: " + (f"label {r['effective_time']} ({', '.join(r.get('openfda', {}).get('brand_name', ['?']))})"
                             if r else "NO US LABEL (supplement, or name not recognised): nothing can be searched")
              + f"; searched for as: {' | '.join(info[d]['terms'])}")
    print("# Matching is literal. Labels say 'SSRIs', 'NSAIDs', 'CYP2D6 substrates', 'drugs that prolong the QT interval':"
          "\n# add such words with --term DRUG=word,word and read the full drug_interactions sections as well.\n")
    for a_name in a.drugs:
        la = info[a_name]["label"]
        if not la:
            continue
        for b_name in a.drugs:
            if a_name == b_name:
                continue
            hits = []
            for sec in INTERACTION_SECTIONS:
                for chunk in la.get(sec, []):
                    for s in sentences(chunk):
                        for term in info[b_name]["terms"]:
                            stem = re.escape(term[:-1] if term.lower().endswith("s") else term)
                            if re.search(r"(?<![A-Za-z])" + stem, s, re.I):
                                hits.append((sec, term, s))
                                break
            seen, uniq = set(), []
            for sec, term, s in hits:
                if s not in seen:
                    seen.add(s)
                    uniq.append((sec, term, s))
            print(f"== {a_name} label, mentions of {b_name}: {len(uniq) or 'none found'}")
            for sec, term, s in uniq[:a.max]:
                print(f"  [{sec}; matched '{term}'] {s[:600]}")
            if len(uniq) > a.max:
                print(f"  ... {len(uniq) - a.max} more (raise --max)")
    print("\n# 'none found' = no literal mention in the label sections searched. It is not evidence of safety."
          "\n# Labels are US wording; supplements and many pharmacodynamic interactions are not covered. Confirm with a pharmacist.")


def cmd_faers(a):
    d = get_json("https://api.fda.gov/drug/event.json",
                 {"search": f'patient.drug.openfda.generic_name:"{a.drug}"',
                  "count": "patient.reaction.reactionmeddrapt.exact", "limit": a.max}, missing_ok=True)
    if not d:
        sys.exit("no FAERS reports found")
    print(f"# FAERS spontaneous reports naming {a.drug} (data to {d['meta'].get('last_updated')}). Counts of reports,"
          "\n# with no denominator: not incidence, not causation; other drugs and the illness itself are in the same reports.")
    for x in d["results"]:
        print(f"{x['count']:>8}  {x['term']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("label")
    s.add_argument("drug")
    s.add_argument("--section", action="append", help="repeatable; omit to list the sections")
    s.add_argument("--list", action="store_true")
    s.set_defaults(fn=cmd_label)
    s = sub.add_parser("classes")
    s.add_argument("drug")
    s.set_defaults(fn=cmd_classes)
    s = sub.add_parser("canada")
    s.add_argument("brand", nargs="?")
    s.add_argument("--din")
    s.add_argument("--max", type=int, default=3)
    s.set_defaults(fn=cmd_canada)
    s = sub.add_parser("interactions")
    s.add_argument("drugs", nargs="+")
    s.add_argument("--term", action="append", help="extra words to search for a drug: DRUG=word,word")
    s.add_argument("--max", type=int, default=6, help="sentences shown per pair")
    s.set_defaults(fn=cmd_interactions)
    s = sub.add_parser("faers")
    s.add_argument("drug")
    s.add_argument("--max", type=int, default=15)
    s.set_defaults(fn=cmd_faers)
    a = ap.parse_args()
    if a.cmd == "canada" and not (a.brand or a.din):
        ap.error("canada needs a brand name or --din")
    if a.cmd == "interactions" and len(a.drugs) < 2:
        ap.error("interactions needs at least two drugs")
    try:
        a.fn(a)
    except BrokenPipeError:
        pass


if __name__ == "__main__":
    main()
