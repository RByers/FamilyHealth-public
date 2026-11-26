#!/usr/bin/env python3
"""Search and verify biomedical literature: PubMed, Europe PMC, Crossref, ClinicalTrials.gov.

    lit.py search    'QUERY' [--reviews|--rcts|--guidelines] [--since 2018] [--max 15]
    lit.py show      PMID [PMID...]            citation + abstract + retraction flags
    lit.py fulltext  PMC...|PMID [--section X] open-access full text from Europe PMC (sections + tables)
    lit.py verify    PMID|DOI [...]            does it exist, what is it, is it retracted
    lit.py cited-by  PMID [--max 25]           forward citation chasing (Europe PMC)
    lit.py refs      PMID [--max 50]           backward citation chasing (Europe PMC)
    lit.py preprints 'QUERY' [--max 15]        Europe PMC preprints (not peer reviewed)
    lit.py trials    --cond 'X' [--intr 'Y'] [--status S] [--phase P] [--age A] [--country C] [--has-results]
    lit.py trial     NCT04280705               one registration: outcomes as registered, eligibility, dates
    lit.py mesh      'TERM'                    MeSH heading, scope note, entry terms

QUERY is PubMed syntax: field tags [tiab] [mh] [pt] [dp], AND/OR/NOT, quotes.
Stdlib only. Sends only the query text; never put a person's name in a query.
Hosts: eutils.ncbi.nlm.nih.gov, www.ebi.ac.uk, api.crossref.org, clinicaltrials.gov.
"""

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

TOOL = "familyhealth-research"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
_last = {}


def get(url, params=None, gap=0.4):
    """GET with per-host spacing (NCBI allows 3 requests/s without a key) and two retries."""
    if params:
        url += "?" + urllib.parse.urlencode(params)
    host = urllib.parse.urlsplit(url).netloc
    for attempt in range(3):
        wait = _last.get(host, 0) + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": TOOL + "/1"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(2 + 3 * attempt)
                continue
            sys.exit(f"HTTP {e.code} from {host}: {e.read()[:200].decode('utf-8', 'replace')}")
        except urllib.error.URLError as e:
            if attempt < 2:
                time.sleep(2)
                continue
            sys.exit(f"cannot reach {host}: {e.reason}")


def text(el):
    return "".join(el.itertext()).strip() if el is not None else ""


def pubmed_records(pmids):
    """Parsed PubMed XML for each PMID: dict with citation fields, abstract and retraction flags."""
    out = []
    for i in range(0, len(pmids), 100):
        xml = get(EUTILS + "efetch.fcgi", {"db": "pubmed", "id": ",".join(pmids[i:i + 100]),
                                             "retmode": "xml", "tool": TOOL})
        for art in ET.fromstring(xml).iter("PubmedArticle"):
            c = art.find("MedlineCitation")
            a = c.find("Article")
            authors = [(text(x.find("LastName")) + " " + text(x.find("Initials"))).strip() or text(x.find("CollectiveName"))
                       for x in a.iter("Author")]
            j = a.find("Journal")
            year = text(j.find("JournalIssue/PubDate/Year")) or text(j.find("JournalIssue/PubDate/MedlineDate"))[:4]
            types = [text(t) for t in a.iter("PublicationType")]
            notes = []
            for cc in c.iter("CommentsCorrections"):
                rt = cc.get("RefType", "")
                if rt in ("RetractionIn", "ExpressionOfConcernIn", "ErratumIn", "CommentIn", "UpdateIn"):
                    notes.append(f"{rt}: {text(cc.find('RefSource'))} (PMID {text(cc.find('PMID')) or '?'})")
            ids = {x.get("IdType"): text(x) for x in art.findall("PubmedData/ArticleIdList/ArticleId")
                   if x.get("IdType") in ("doi", "pmc", "pubmed")}
            abstract = "\n".join((f"{x.get('Label')}: " if x.get("Label") else "") + text(x)
                                 for x in a.iter("AbstractText"))
            out.append(dict(pmid=text(c.find("PMID")), title=text(a.find("ArticleTitle")), authors=authors,
                            journal=text(j.find("ISOAbbreviation")) or text(j.find("Title")), year=year,
                            types=types, notes=notes, doi=ids.get("doi", ""), pmc=ids.get("pmc", ""),
                            abstract=abstract, mesh=[text(m.find("DescriptorName")) for m in c.iter("MeshHeading")],
                            retracted="Retracted Publication" in types or any(n.startswith("RetractionIn") for n in notes),
                            concern=any(n.startswith("ExpressionOfConcernIn") for n in notes)))
    return out


def cite(r):
    au = ", ".join(r["authors"][:3]) + (" et al." if len(r["authors"]) > 3 else "")
    flag = " **RETRACTED**" if r["retracted"] else (" **EXPRESSION OF CONCERN**" if r["concern"] else "")
    kinds = [t for t in r["types"] if t not in ("Journal Article", "Research Support, Non-U.S. Gov't",
                                                 "Research Support, N.I.H., Extramural")]
    return (f"PMID {r['pmid']}{flag}  {r['year']}  {r['journal']}  [{'; '.join(kinds) or 'Journal Article'}]\n"
            f"  {r['title']}\n  {au}" + (f"\n  doi:{r['doi']}" if r["doi"] else "") + (f"  {r['pmc']}" if r["pmc"] else ""))


def cmd_search(a):
    term = a.query
    if a.reviews:
        term = f"({term}) AND (systematic[sb] OR meta-analysis[pt])"
    if a.rcts:
        term = f"({term}) AND randomized controlled trial[pt]"
    if a.guidelines:
        term = f"({term}) AND (practice guideline[pt] OR guideline[pt])"
    if a.since:
        term = f"({term}) AND {a.since}:3000[dp]"
    d = json.loads(get(EUTILS + "esearch.fcgi", {"db": "pubmed", "retmode": "json", "retmax": a.max,
                                                   "sort": a.sort, "term": term, "tool": TOOL}))["esearchresult"]
    print(f"# PubMed: {d.get('count')} results; showing {len(d.get('idlist', []))} by {a.sort}")
    print(f"# query as run: {d.get('querytranslation')}")
    for w in (d.get("warninglist") or {}).values():
        if w:
            print(f"# warning: {w}")
    if d.get("idlist"):
        recs = {r["pmid"]: r for r in pubmed_records(d["idlist"])}
        for p in d["idlist"]:
            if p in recs:
                print("\n" + cite(recs[p]))


def cmd_show(a):
    for r in pubmed_records(a.ids):
        print(cite(r))
        for n in r["notes"]:
            print("  ! " + n)
        if r["mesh"]:
            print("  MeSH: " + "; ".join(r["mesh"]))
        print("\n" + (r["abstract"] or "(no abstract in PubMed)") + "\n" + "-" * 78)


def crossref_updates(doi):
    """Retraction / correction notices that point at this DOI (Crossref carries Retraction Watch)."""
    d = json.loads(get("https://api.crossref.org/works", {"filter": "updates:" + doi, "rows": 5}, gap=1.1))
    out = []
    for it in d["message"]["items"]:
        for u in it.get("update-to", []):
            if u.get("DOI", "").lower() == doi.lower():
                out.append(f"{u.get('type')} ({u.get('source', 'publisher')}): doi:{it.get('DOI')}")
    return out


def cmd_verify(a):
    for q in a.ids:
        q = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:|pmid:)", "", q.strip(), flags=re.I)
        print(f"== {q}")
        pmid, doi = (q, "") if q.isdigit() else ("", q)
        if doi:
            d = json.loads(get(EUTILS + "esearch.fcgi", {"db": "pubmed", "retmode": "json", "term": f"{doi}[doi]", "tool": TOOL}))
            ids = d["esearchresult"].get("idlist", [])
            pmid = ids[0] if len(ids) == 1 else ""
        rec = pubmed_records([pmid]) if pmid else []
        if rec:
            print(cite(rec[0]))
            for n in rec[0]["notes"]:
                print("  ! " + n)
            doi = doi or rec[0]["doi"]
        elif pmid:
            print("  NOT FOUND in PubMed: this PMID does not exist. Treat the citation as fabricated until shown otherwise.")
            continue
        else:
            try:
                req = urllib.request.Request("https://api.crossref.org/works/" + urllib.parse.quote(doi),
                                             headers={"User-Agent": TOOL + "/1"})
                m = json.loads(urllib.request.urlopen(req, timeout=60).read())["message"]
                au = ", ".join(x.get("family", x.get("name", "?")) for x in m.get("author", [])[:3])
                yr = (m.get("issued", {}).get("date-parts") or [[None]])[0][0]
                print(f"  not in PubMed; Crossref has: {yr}  {(m.get('container-title') or ['?'])[0]}  [{m.get('type')}]\n"
                      f"  {(m.get('title') or ['?'])[0]}\n  {au}")
            except urllib.error.HTTPError:
                print("  NOT FOUND in PubMed or Crossref: treat the citation as fabricated until shown otherwise.")
                continue
        if doi:
            ups = crossref_updates(doi)
            print("  Crossref notices: " + ("; ".join(ups) if ups else "none (no retraction or correction recorded)"))
    print("\n# Existence is not support: compare title/authors/year with what was cited, then read the abstract "
          "(lit.py show) to check it says what is claimed.")


def epmc_list(path, a, label):
    d = json.loads(get(EPMC + path, {"format": "json", "pageSize": a.max}))
    key = "citationList" if "citations" in path else "referenceList"
    items = (d.get(key) or {}).get(key[:-4], [])
    print(f"# {label}: {d.get('hitCount')} total, showing {len(items)}")
    for x in items:
        print(f"{x.get('source', '')} {x.get('id', '-')}\t{x.get('pubYear', '')}\t{x.get('journalAbbreviation', '')}\t"
              f"{x.get('title', '')}  [{x.get('authorString', '')[:60]}]")


def cmd_cited_by(a):
    epmc_list(f"MED/{a.pmid}/citations", a, "cited by (Europe PMC; incomplete outside open literature)")


def cmd_refs(a):
    epmc_list(f"MED/{a.pmid}/references", a, "references")


def cmd_preprints(a):
    d = json.loads(get(EPMC + "search", {"query": f"SRC:PPR AND ({a.query})", "format": "json",
                                         "pageSize": a.max, "resultType": "lite"}))
    print(f"# Europe PMC preprints: {d.get('hitCount')} hits. NOT PEER REVIEWED.")
    for x in d.get("resultList", {}).get("result", []):
        print(f"{x.get('id')}\t{x.get('firstPublicationDate', '')}\t{x.get('title', '')}  "
              f"[{x.get('authorString', '')[:60]}]  doi:{x.get('doi', '')}")


PHASE_MAP = {
    "1": "PHASE1", "PHASE1": "PHASE1",
    "2": "PHASE2", "PHASE2": "PHASE2",
    "3": "PHASE3", "PHASE3": "PHASE3",
    "4": "PHASE4", "PHASE4": "PHASE4",
    "EARLY1": "EARLY_PHASE1", "EARLY_PHASE1": "EARLY_PHASE1",
    "NA": "NA",
}
AGE_MAP = {
    "CHILD": "CHILD", "ADULT": "ADULT",
    "OLDER": "OLDER_ADULT", "OLDER_ADULT": "OLDER_ADULT",
}
OPEN_STATUSES = "RECRUITING,NOT_YET_RECRUITING,ENROLLING_BY_INVITATION,ACTIVE_NOT_RECRUITING"


def clean_ws(s):
    return " ".join(s.split())


def render_table(tw):
    lines = []
    label = clean_ws(text(tw.find("label")))
    caption = clean_ws(text(tw.find("caption")))
    if label or caption:
        lines.append(f"**{label}{': ' if label and caption else ''}{caption}**")
    for tr in tw.iter("tr"):
        cells = [clean_ws(text(c)) for c in tr if c.tag in ("th", "td")]
        if cells:
            lines.append("| " + " | ".join(cells) + " |")
    foot = clean_ws(text(tw.find("table-wrap-foot")))
    if foot:
        lines.append(f"  Note: {foot}")
    return "\n".join(lines)


def render_jats_sec(sec, level=2, section_filter=None, ancestor_match=False):
    heading = clean_ws(text(sec.find("title")))
    matched = ancestor_match or (not section_filter) or (section_filter.lower() in heading.lower())
    own_blocks = []
    child_chunks = []
    for ch in sec:
        if ch.tag == "title":
            continue
        elif ch.tag == "sec":
            sub = render_jats_sec(ch, level=min(level + 1, 5), section_filter=section_filter, ancestor_match=matched)
            if sub:
                child_chunks.append(sub)
        elif matched:
            if ch.tag == "p":
                p = clean_ws(text(ch))
                if p:
                    own_blocks.append(p)
            elif ch.tag == "list":
                items = [f"- {clean_ws(text(li))}" for li in ch.findall("list-item") if clean_ws(text(li))]
                if items:
                    own_blocks.append("\n".join(items))
            elif ch.tag == "table-wrap":
                tb = render_table(ch)
                if tb:
                    own_blocks.append(tb)
    if not matched and not child_chunks:
        return ""
    out = []
    if heading:
        out.append(f"{'#' * level} {heading}")
    out.extend(own_blocks)
    out.extend(child_chunks)
    return "\n\n".join(out)


def render_jats(xml_text, section_filter=None):
    root = ET.fromstring(xml_text)
    meta = root.find("front/article-meta")
    title = clean_ws(text(meta.find("title-group/article-title"))) if meta is not None else ""
    journal = clean_ws(text(root.find("front/journal-meta//journal-title"))
                       or text(root.find("front/journal-meta//abbrev-journal-title")))
    year = clean_ws(text(meta.find("pub-date/year"))) if meta is not None else ""
    ids = {x.get("pub-id-type"): clean_ws(text(x))
           for x in (meta.findall("article-id") if meta is not None else []) if x.get("pub-id-type")}
    pmc = ids.get("pmc") or ids.get("pmcid") or ""
    if pmc and not pmc.upper().startswith("PMC"):
        pmc = "PMC" + pmc
    header = [f"# {title or '(untitled)'}",
              "  ".join(x for x in (year, journal, f"PMID {ids['pmid']}" if ids.get("pmid") else "",
                                    pmc, f"doi:{ids['doi']}" if ids.get("doi") else "") if x)]
    body = root.find("body")
    top_titles = []
    if meta is not None and meta.find("abstract") is not None:
        top_titles.append("Abstract")
    if body is not None:
        top_titles.extend(clean_ws(text(s.find("title"))) or "(untitled)" for s in body.findall("sec"))
    if top_titles:
        header.append("# sections: " + "; ".join(top_titles))
    chunks = ["\n".join(x for x in header if x)]
    if meta is not None:
        for ab in meta.findall("abstract"):
            if not section_filter or section_filter.lower() in "abstract":
                ab_parts = ["## Abstract"]
                for ch in ab:
                    if ch.tag == "sec":
                        sub = render_jats_sec(ch, level=3)
                        if sub:
                            ab_parts.append(sub)
                    elif ch.tag == "p" and clean_ws(text(ch)):
                        ab_parts.append(clean_ws(text(ch)))
                if len(ab_parts) > 1:
                    chunks.append("\n\n".join(ab_parts))
    if body is not None:
        for ch in body:
            if ch.tag == "sec":
                rendered = render_jats_sec(ch, level=2, section_filter=section_filter)
                if rendered:
                    chunks.append(rendered)
            elif ch.tag == "p" and not section_filter and clean_ws(text(ch)):
                chunks.append(clean_ws(text(ch)))
            elif ch.tag == "table-wrap" and (not section_filter or "table" in section_filter.lower()):
                tb = render_table(ch)
                if tb:
                    chunks.append(tb)
    for tw in root.findall("floats-group/table-wrap"):
        if not section_filter or "table" in section_filter.lower() or "result" in section_filter.lower():
            tb = render_table(tw)
            if tb:
                chunks.append(tb)
    return "\n\n".join(chunks)


def resolve_pmcid(raw):
    q = raw.strip()
    if re.fullmatch(r"PMC\d+", q, re.I):
        return q.upper()
    q = re.sub(r"^pmid:", "", q, flags=re.I)
    if not q.isdigit():
        sys.exit(f"expected a PMCID (PMC...) or numeric PMID, got {raw!r}")
    rec = pubmed_records([q])
    if rec and rec[0].get("pmc"):
        pmc = rec[0]["pmc"].upper()
        return pmc if pmc.startswith("PMC") else "PMC" + pmc
    d = json.loads(get(EPMC + "search", {"query": f"EXT_ID:{q} AND SRC:MED", "format": "json", "pageSize": 1}))
    res = (d.get("resultList") or {}).get("result") or []
    if res and res[0].get("pmcid"):
        return res[0]["pmcid"].upper()
    sys.exit(f"no PMCID found for PMID {q}: full text is not in Europe PMC (use 'lit.py show {q}' for the abstract)")


def cmd_fulltext(a):
    pmcid = resolve_pmcid(a.id)
    xml_text = get(EPMC + f"{pmcid}/fullTextXML")
    if "<body" not in xml_text and "<article" not in xml_text:
        sys.exit(f"{pmcid} has no fullTextXML in Europe PMC (likely PDF-only)")
    out = render_jats(xml_text, section_filter=a.section)
    if a.max_chars and len(out) > a.max_chars:
        out = out[:a.max_chars] + f"\n\n# [truncated at {a.max_chars} chars; pass --max-chars 0 for all {len(out)} chars, or --section NAME]"
    print(out)


def build_trials_params(a):
    p = {"pageSize": a.max, "fields": "NCTId,BriefTitle,OverallStatus,Phase,StudyType,EnrollmentCount,"
                                      "StartDate,PrimaryCompletionDate,HasResults,LeadSponsorName"}
    if a.cond:
        p["query.cond"] = a.cond
    if a.intr:
        p["query.intr"] = a.intr
    if a.term:
        p["query.term"] = a.term
    if getattr(a, "country", None):
        p["query.locn"] = f"AREA[LocationCountry]{a.country}"
    if getattr(a, "status", None):
        items = []
        for tok in a.status.split(","):
            t = tok.strip().upper()
            if t == "OPEN":
                items.extend(OPEN_STATUSES.split(","))
            elif t:
                items.append(t)
        if items:
            p["filter.overallStatus"] = ",".join(dict.fromkeys(items))
    adv = []
    if getattr(a, "phase", None):
        phases = [PHASE_MAP.get(t.strip().upper(), t.strip().upper()) for t in a.phase.split(",") if t.strip()]
        if phases:
            adv.append(f"AREA[Phase]({' OR '.join(phases)})")
    if getattr(a, "age", None):
        ages = [AGE_MAP.get(t.strip().upper(), t.strip().upper()) for t in a.age.split(",") if t.strip()]
        if ages:
            adv.append(f"AREA[StdAge]({' OR '.join(ages)})")
    if getattr(a, "has_results", False):
        adv.append("AREA[ResultsFirstPostDate]RANGE[MIN,MAX]")
    if adv:
        p["filter.advanced"] = " AND ".join(adv)
    return p


def cmd_trials(a):
    p = build_trials_params(a)
    d = json.loads(get("https://clinicaltrials.gov/api/v2/studies", p))
    for s in d.get("studies", []):
        ps = s.get("protocolSection", {})
        ident, st, des = ps.get("identificationModule", {}), ps.get("statusModule", {}), ps.get("designModule", {})
        print(f"{ident.get('nctId')}\t{st.get('overallStatus')}\t{'/'.join(des.get('phases', [])) or des.get('studyType', '')}\t"
              f"n={des.get('enrollmentInfo', {}).get('count', '?')}\t"
              f"{st.get('startDateStruct', {}).get('date', '?')}..{st.get('primaryCompletionDateStruct', {}).get('date', '?')}\t"
              f"results={'yes' if s.get('hasResults') else 'no'}\t{ident.get('briefTitle')}\t"
              f"[{ps.get('sponsorCollaboratorsModule', {}).get('leadSponsor', {}).get('name', '')}]")
    if d.get("nextPageToken"):
        print("# more results exist; raise --max or narrow the query")


def cmd_trial(a):
    try:
        req = urllib.request.Request("https://clinicaltrials.gov/api/v2/studies/" + urllib.parse.quote(a.nct.strip().upper()),
                                     headers={"User-Agent": TOOL + "/1"})
        d = json.loads(urllib.request.urlopen(req, timeout=60).read())
    except urllib.error.HTTPError as e:
        sys.exit(f"ClinicalTrials.gov has no record {a.nct} (HTTP {e.code})")
    ps = d.get("protocolSection", {})
    ident, st, des, el = (ps.get(k, {}) for k in ("identificationModule", "statusModule", "designModule", "eligibilityModule"))
    out = ps.get("outcomesModule", {})
    arms = ps.get("armsInterventionsModule", {})
    print(f"{ident.get('nctId')}  {ident.get('briefTitle')}")
    print(f"  status {st.get('overallStatus')}; {'/'.join(des.get('phases', [])) or des.get('studyType', '')}; "
          f"n={des.get('enrollmentInfo', {}).get('count', '?')} ({des.get('enrollmentInfo', {}).get('type', '').lower()}); "
          f"{des.get('designInfo', {}).get('allocation', '')} {des.get('designInfo', {}).get('maskingInfo', {}).get('masking', '')}")
    print(f"  first posted {st.get('studyFirstPostDateStruct', {}).get('date', '?')}; started {st.get('startDateStruct', {}).get('date', '?')}; "
          f"primary completion {st.get('primaryCompletionDateStruct', {}).get('date', '?')}; last update "
          f"{st.get('lastUpdatePostDateStruct', {}).get('date', '?')}; results posted: "
          f"{st.get('resultsFirstPostDateStruct', {}).get('date') or ('yes' if d.get('hasResults') else 'NO')}")
    print(f"  sponsor: {ps.get('sponsorCollaboratorsModule', {}).get('leadSponsor', {}).get('name', '?')}")
    for iv in arms.get("interventions", []):
        print(f"  intervention: {iv.get('type', '')}: {iv.get('name', '')}")
    for kind, key in (("PRIMARY", "primaryOutcomes"), ("secondary", "secondaryOutcomes")):
        for o in out.get(key, []):
            print(f"  {kind} outcome: {o.get('measure')}  [{o.get('timeFrame', '')}]")
    print(f"  eligibility: ages {el.get('minimumAge', '?')} to {el.get('maximumAge', 'no limit')}, sex {el.get('sex', '?')}, "
          f"healthy volunteers {el.get('healthyVolunteers', '?')}")
    crit = (el.get("eligibilityCriteria") or "").strip()
    print("  " + crit[:a.criteria].replace("\n", "\n  ") + (" ..." if len(crit) > a.criteria else ""))
    for r in ps.get("referencesModule", {}).get("references", []):
        if r.get("pmid"):
            print(f"  linked paper ({r.get('type', '').lower()}): PMID {r['pmid']}")
    print("# These are the outcomes as currently registered. Compare them with what the paper reports as primary; a changed or\n"
          "# unreported primary outcome is a warning sign. The record's history tab on clinicaltrials.gov shows earlier versions.")


def cmd_mesh(a):
    d = json.loads(get(EUTILS + "esearch.fcgi", {"db": "mesh", "retmode": "json", "term": a.term, "retmax": 5, "tool": TOOL}))
    ids = d["esearchresult"].get("idlist", [])
    if not ids:
        sys.exit("no MeSH heading found")
    res = json.loads(get(EUTILS + "esummary.fcgi", {"db": "mesh", "retmode": "json", "id": ",".join(ids), "tool": TOOL}))["result"]
    for i in ids:
        r = res.get(i, {})
        terms = r.get("ds_meshterms", [])
        print(f"{terms[0] if terms else '?'}  (introduced {r.get('ds_yearintroduced', '?')})\n"
              f"  entry terms: {'; '.join(terms[1:12])}\n  {r.get('ds_scopenote', '')[:400]}\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--reviews", action="store_true", help="systematic reviews and meta-analyses")
    s.add_argument("--rcts", action="store_true")
    s.add_argument("--guidelines", action="store_true")
    s.add_argument("--since", type=int, help="publication year, e.g. 2018")
    s.add_argument("--max", type=int, default=15)
    s.add_argument("--sort", default="relevance", choices=["relevance", "pub_date"])
    s.set_defaults(fn=cmd_search)
    s = sub.add_parser("show")
    s.add_argument("ids", nargs="+")
    s.set_defaults(fn=cmd_show)
    s = sub.add_parser("fulltext")
    s.add_argument("id", help="PMCID (e.g. PMC10945180) or numeric PMID")
    s.add_argument("--section", help="case-insensitive section title substring (e.g. results, methods, adverse)")
    s.add_argument("--max-chars", type=int, default=15000, help="0 for unlimited; prefer --section")
    s.set_defaults(fn=cmd_fulltext)
    s = sub.add_parser("verify")
    s.add_argument("ids", nargs="+")
    s.set_defaults(fn=cmd_verify)
    for name, fn, n in (("cited-by", cmd_cited_by, 25), ("refs", cmd_refs, 50)):
        s = sub.add_parser(name)
        s.add_argument("pmid")
        s.add_argument("--max", type=int, default=n)
        s.set_defaults(fn=fn)
    s = sub.add_parser("preprints")
    s.add_argument("query")
    s.add_argument("--max", type=int, default=15)
    s.set_defaults(fn=cmd_preprints)
    s = sub.add_parser("trials")
    s.add_argument("--cond")
    s.add_argument("--intr")
    s.add_argument("--term")
    s.add_argument("--status", help="comma-separated (e.g. COMPLETED, RECRUITING, or 'open')")
    s.add_argument("--phase", help="comma-separated (e.g. 2,3 or PHASE2,PHASE3,NA)")
    s.add_argument("--age", help="comma-separated: child, adult, older")
    s.add_argument("--country", help="e.g. Canada")
    s.add_argument("--has-results", action="store_true", help="only trials with posted results")
    s.add_argument("--max", type=int, default=15)
    s.set_defaults(fn=cmd_trials)
    s = sub.add_parser("trial")
    s.add_argument("nct")
    s.add_argument("--criteria", type=int, default=1500, help="characters of eligibility text to print")
    s.set_defaults(fn=cmd_trial)
    s = sub.add_parser("mesh")
    s.add_argument("term")
    s.set_defaults(fn=cmd_mesh)
    a = ap.parse_args()
    try:
        a.fn(a)
    except BrokenPipeError:
        pass


if __name__ == "__main__":
    main()
