#!/usr/bin/env python3
"""Read a person's genotype file: 23andMe, AncestryDNA, MyHeritage/FTDNA CSV, or VCF.

    genome.py info   FILE                      format, build, call counts
    genome.py lookup FILE rs429358 19:45411941 [--ids-file LIST]
    genome.py dump   FILE                      normalised TSV on stdout (for other scripts)

FILE may be plain, .gz or a .zip holding one data file. Stdlib only; makes no
network requests. Positions are the file's own build (consumer arrays: GRCh37).
Genotypes are as written in the file: for arrays, alleles on the plus (forward)
strand of the reference, sorted; `--` is a no-call; D/I are deletion/insertion.
"""

import argparse
import collections
import csv
import gzip
import io
import re
import sys
import zipfile

ANCESTRY_CHROM = {"23": "X", "24": "Y", "25": "XY", "26": "MT"}
# ref, end and depth are set only for VCF records: REF allele, END of a gVCF reference block, read depth
Rec = collections.namedtuple("Rec", "rsid chrom pos gt note ref end depth", defaults=(None, None, None))
LOW_DEPTH = 8          # below this many reads, a sequencing call (or a reference block) is not trustworthy
NOCALL = {"--", "00", "", "0", "-", "NC"}


def open_text(path):
    if path.endswith(".zip"):
        z = zipfile.ZipFile(path)
        names = [n for n in z.namelist() if not n.endswith("/") and not n.lower().endswith((".pdf", ".html"))]
        if len(names) != 1:
            sys.exit(f"{path}: expected one data file in the zip, found {names}")
        raw = z.open(names[0])
        if names[0].endswith(".gz"):
            raw = gzip.open(raw)
        return io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline="")
    if path.endswith((".gz", ".bgz")):
        return gzip.open(path, "rt", encoding="utf-8", errors="replace", newline="")
    return open(path, encoding="utf-8", errors="replace", newline="")


def norm_chrom(c):
    c = c.strip().strip('"')
    c = c[3:] if c.lower().startswith("chr") else c
    return {"M": "MT"}.get(c.upper(), c.upper())


class Genome:
    """Iterates Rec tuples and records what it learned (format, build, header) on the way."""

    def __init__(self, path):
        self.path, self.format, self.build, self.header = path, None, None, []

    def _guess_build(self, text):
        t = text.lower()
        for pat, b in ((r"grch38|hg38|build 38|b38", "GRCh38"), (r"grch37|hg19|build 37|b37|37\.1", "GRCh37"),
                       (r"build 36|hg18|ncbi36", "NCBI36")):
            if re.search(pat, t):
                self.build = self.build or b

    def __iter__(self):
        with open_text(self.path) as f:
            first = ""
            pending = []
            for line in f:
                if line.startswith("##fileformat=VCF"):
                    self.format = "vcf"
                if line.startswith("#") or not line.strip():
                    self.header.append(line.rstrip("\r\n"))
                    self._guess_build(line)
                    if self.format == "vcf" and line.startswith("#CHROM"):
                        yield from self._vcf(f, line)
                        return
                    continue
                first = line
                pending = [line]
                break
            low = first.lower().replace('"', "")
            if self.format == "vcf":
                return
            if "," in first and "\t" not in first:
                self.format = "csv (MyHeritage/FTDNA style)"
                rows = csv.reader(self._chain(pending, f))
                if not low.startswith("rsid"):
                    rows = self._chain([next(rows)], rows)   # no header row: keep the first line
                else:
                    next(rows)
                for r in rows:
                    if len(r) >= 4:
                        yield Rec(r[0].strip(), norm_chrom(r[1]), r[2].strip(), self._gt(r[3]), "")
                self.build = self.build or "GRCh37 (assumed: consumer array)"
                return
            ancestry = low.startswith("rsid") and "allele1" in low
            if ancestry:
                self.format, pending = "AncestryDNA", []
            else:
                self.format = "23andMe-style TSV"
                if low.startswith(("rsid", "# rsid")):
                    pending = []
            for line in self._chain(pending, f):
                p = line.rstrip("\r\n").split("\t")
                if ancestry and len(p) >= 5:
                    yield Rec(p[0], ANCESTRY_CHROM.get(p[1], norm_chrom(p[1])), p[2], self._gt(p[3] + p[4]), "")
                elif not ancestry and len(p) >= 4:
                    yield Rec(p[0], norm_chrom(p[1]), p[2], self._gt(p[3]), "")
            self.build = self.build or "GRCh37 (assumed: consumer array)"

    @staticmethod
    def _chain(first, rest):
        yield from first
        yield from rest

    @staticmethod
    def _gt(g):
        g = g.strip().strip('"').upper()
        if g in NOCALL or "0" in g or "-" in g:
            return "--"
        return "".join(sorted(g)) if len(g) == 2 else g

    def _vcf(self, f, chrom_line):
        cols = chrom_line.rstrip("\r\n").split("\t")
        self.samples = cols[9:]
        self.gvcf = any("NON_REF" in h or "GVCFBlock" in h or "ID=END," in h or "ID=MinDP," in h for h in self.header)
        end_re = re.compile(r"(?:^|;)END=(\d+)")
        depth_re = re.compile(r"(?:^|;)(?:MinDP|MIN_DP|DP)=(\d+)")
        for line in f:
            p = line.rstrip("\r\n").split("\t")
            if len(p) < 8:
                continue
            chrom, pos, vid, ref, alt, info = p[0], p[1], p[2], p[3], p[4], p[7]
            alleles = [ref] + alt.split(",")
            notes = [] if p[6] in ("PASS", ".") else [f"FILTER={p[6]}"]
            gt = "--"
            if len(p) > 9:
                raw = p[9].split(":", 1)[0] if p[8].startswith("GT") else ""
                if raw and "." not in raw:
                    gt = "/".join(alleles[int(i)] for i in raw.replace("|", "/").split("/"))
            end = None
            if "END=" in info:                       # a gVCF reference block: POS..END all match the reference
                m = end_re.search(info)
                if m:
                    end = int(m.group(1))
                    self.gvcf = True
                    notes.append(f"block-to={end}")
            m = depth_re.search(info)
            depth = int(m.group(1)) if m else None
            if depth is not None and depth < LOW_DEPTH:
                notes.append(f"LOW-DEPTH={depth}")
            if end is None and p[5] not in (".", "") and float(p[5]) < 20:
                notes.append(f"LOW-QUAL={p[5]}")
            chrom = norm_chrom(chrom)
            if vid == "." or ";" not in vid:
                yield Rec(vid, chrom, pos, gt, " ".join(notes), ref, end, depth)
            else:
                for one in vid.split(";"):
                    yield Rec(one, chrom, pos, gt, " ".join(notes), ref, end, depth)


def cmd_info(a):
    g = Genome(a.file)
    n = nocall = rs = internal = indel = 0
    chroms = {}
    for rsid, chrom, pos, gt, note, *_ in g:
        n += 1
        chroms[chrom] = chroms.get(chrom, 0) + 1
        nocall += gt == "--"
        rs += rsid.startswith("rs")
        internal += rsid.startswith("i") and rsid[1:].isdigit()
        indel += bool(set(gt) & {"D", "I"}) and g.format != "vcf"
    print(f"file:      {a.file}")
    print(f"format:    {g.format}")
    print(f"build:     {g.build or 'unknown: check the header below, or test a known SNP position'}")
    print(f"records:   {n}  (rsIDs {rs}, internal i-ids {internal}, D/I indel calls {indel})")
    if n:
        print(f"no-calls:  {nocall} ({100 * nocall / n:.2f}%)")
    print("per chrom: " + " ".join(f"{c}:{k}" for c, k in sorted(
        chroms.items(), key=lambda x: (not x[0].isdigit(), int(x[0]) if x[0].isdigit() else 0, x[0]))))
    if g.format == "vcf":
        print(f"samples:   {getattr(g, 'samples', [])}; gVCF reference blocks: {getattr(g, 'gvcf', False)}")
    print("header:")
    for h in [h for h in g.header if not h.startswith(("##contig", "##INFO", "##FORMAT", "##ALT", "##FILTER"))][:25]:
        print("  " + h[:160])


def cmd_lookup(a):
    ids = list(a.ids)
    if a.ids_file:
        with open(a.ids_file) as f:
            ids += [w for line in f for w in line.split("#")[0].split()]
    want_rs, want_pos = {}, {}
    for q in ids:
        m = re.fullmatch(r"(?:chr)?([0-9XYMT]+)[:_-](\d+)", q, re.I)
        if m:
            want_pos[(norm_chrom(m.group(1)), m.group(2))] = q
        else:
            want_rs[q.lower()] = q
    g = Genome(a.file)
    found = set()
    print("query\trsid\tchrom\tpos\tgenotype\tnote")
    for rsid, chrom, pos, gt, note, *_ in g:
        if not want_rs and len(found) == len(want_pos):
            break                 # every position asked for has been seen: no need to read the rest
        qs = [q for q in (want_rs.get(rsid.lower()), want_pos.get((chrom, pos))) if q is not None]
        if "block-to=" in note:
            end = int(re.search(r"block-to=(\d+)", note).group(1))
            for (c, p), h in want_pos.items():
                if c == chrom and int(pos) <= int(p) <= end:
                    found.add(h)
                    low = "LOW-DEPTH" in note
                    print(f"{h}\t.\t{chrom}\t{pos}-{end}\t{'ref/ref' if gt != '--' and not low else '--'}\t"
                          + ("reference block but too few reads to trust: treat as not tested; " + note if low else
                             "inside a gVCF reference block: homozygous reference"))
            continue
        for q in qs:
            found.add(q)
            print(f"{q}\t{rsid}\t{chrom}\t{pos}\t{gt}\t{note}")
    vcf = g.format == "vcf"
    for q in ids:
        if q not in found:
            if not vcf:
                why = "not in file: this chip did not test it (says nothing about the genotype)"
            elif q.lower().startswith("rs"):
                why = ("no record carries this rsID. That is NOT a result: VCFs label only variant sites, so a homozygous-"
                       "reference genotype has no rsID. Look it up by position: variant.py positions " + q)
            elif getattr(g, "gvcf", False):
                why = "position not in any record: not sequenced / not called"
            else:
                why = "no VCF record: homozygous reference OR not covered; a plain VCF cannot tell which"
            print(f"{q}\t.\t.\t.\tABSENT\t{why}")
    print(f"# format={g.format} build={g.build or 'unknown'}"
          + (" ; in a VCF, look variants up by chr:pos in the file's build, not by rsID" if vcf else ""),
          file=sys.stderr)


def cmd_dump(a):
    for rec in Genome(a.file):
        print("\t".join(rec[:5]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("info")
    s.add_argument("file")
    s.set_defaults(fn=cmd_info)
    s = sub.add_parser("lookup")
    s.add_argument("file")
    s.add_argument("ids", nargs="*", help="rsIDs, internal ids, or chrom:pos in the file's build")
    s.add_argument("--ids-file", help="file of ids, whitespace separated, # comments")
    s.set_defaults(fn=cmd_lookup)
    s = sub.add_parser("dump")
    s.add_argument("file")
    s.set_defaults(fn=cmd_dump)
    a = ap.parse_args()
    try:
        a.fn(a)
    except BrokenPipeError:
        pass


if __name__ == "__main__":
    main()
