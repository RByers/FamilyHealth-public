"""Offline tests for the genotype reader and the matching logic built on it."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures")
for skill in ("snp-lookup", "genome-disease-screen"):
    sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", skill))
from genome import Genome  # noqa: E402
import screen  # noqa: E402


def load(name):
    g = Genome(os.path.join(FIX, name))
    return g, {r.rsid: r for r in g}, list(Genome(os.path.join(FIX, name)))


class Formats(unittest.TestCase):
    def test_23andme(self):
        g, by, recs = load("synthetic_23andme.txt")
        self.assertEqual((g.format, g.build), ("23andMe-style TSV", "GRCh37"))
        self.assertEqual(len(recs), 8)                       # header line is not a record
        self.assertEqual(by["rs429358"][1:4], ("19", "45411941", "CT"))
        self.assertEqual(by["rs1799853"].gt, "--")
        self.assertEqual(by["i3003137"].gt, "DI")
        self.assertEqual(by["rs2032597"].gt, "A")            # hemizygous Y call stays one letter

    def test_ancestry(self):
        g, by, recs = load("synthetic_ancestry.txt")
        self.assertEqual((g.format, g.build), ("AncestryDNA", "GRCh37"))
        self.assertEqual(by["rs429358"].gt, "CT")            # allele1 T + allele2 C, sorted
        self.assertEqual(by["rs1799853"].gt, "--")           # 0 0 is a no-call
        self.assertEqual(by["rs5982868"].chrom, "X")         # chromosome 23
        self.assertEqual(by["rs3928306"].chrom, "MT")        # chromosome 26

    def test_csv(self):
        g, by, recs = load("synthetic_myheritage.csv")
        self.assertEqual(len(recs), 3)
        self.assertEqual(by["rs429358"][1:4], ("19", "45411941", "CT"))

    def test_gvcf_gz(self):
        g, by, recs = load("synthetic_gvcf.vcf.gz")
        self.assertEqual((g.format, g.build, g.gvcf), ("vcf", "GRCh38", True))
        self.assertEqual((by["rs429358"].gt, by["rs429358"].ref), ("T/C", "T"))
        block = recs[0]
        self.assertEqual((block.pos, block.end), ("44908600", 44908683))
        self.assertIn("FILTER=LowQual", recs[2].note)
        self.assertIn("LOW-QUAL", recs[2].note)             # QUAL 9
        self.assertEqual(recs[3].gt, "--")                   # ./. is a no-call


class ScreenMatching(unittest.TestCase):
    snv = dict(ref="C", alt="T")
    deletion = dict(ref="CG", alt="C")
    insertion = dict(ref="G", alt="GC")

    def test_snv(self):
        self.assertEqual(screen.classify_array(self.snv, "CT")[0], "carried")
        self.assertIn("heterozygous", screen.classify_array(self.snv, "CT")[1])
        self.assertIn("homozygous", screen.classify_array(self.snv, "TT")[1])
        self.assertIn("hemizygous", screen.classify_array(self.snv, "T")[1])
        self.assertEqual(screen.classify_array(self.snv, "CC")[0], "clear")
        self.assertEqual(screen.classify_array(self.snv, "--")[0], "nocall")
        status, detail = screen.classify_array(self.snv, "AG")   # neither ref nor alt: not carried, but flagged
        self.assertEqual(status, "clear")
        self.assertIn("unexpected allele", detail)

    def test_trim(self):
        # sequencing callers pad indels with repeat context; ClinVar uses the shortest form
        self.assertEqual(screen.trim(100, "TTTTATTTATT", "TTTTATT"), (100, "TTTTA", "T"))
        self.assertEqual(screen.trim(100, "CAG", "CTG"), (101, "A", "T"))
        self.assertEqual(screen.trim(100, "C", "T"), (100, "C", "T"))
        self.assertEqual(screen.trim(100, "G", "GTT"), (100, "G", "GTT"))

    def test_gvcf_screen(self):
        import contextlib, io, types
        out = io.StringIO()
        targets = [dict(chrom="1", pos=45018684, ref="C", alt="T", id="1", sig="Pathogenic", stars=2, genes=["GENE1"], name="x", rs=[]),
                   dict(chrom="1", pos=45012500, ref="A", alt="G", id="2", sig="Pathogenic", stars=2, genes=["GENE1"], name="x", rs=[]),
                   dict(chrom="1", pos=45018705, ref="G", alt="C", id="3", sig="Pathogenic", stars=2, genes=["GENE1"], name="x", rs=[]),
                   dict(chrom="1", pos=5, ref="G", alt="C", id="4", sig="Pathogenic", stars=2, genes=["GENE1"], name="x", rs=[])]
        status = screen.match(os.path.join(FIX, "synthetic_screen_gvcf.vcf"), targets, True)
        self.assertEqual(status["1"][0], "carried")        # 0/1 at the site
        self.assertEqual(status["2"][0], "clear")          # inside a reference block
        self.assertEqual(status["3"][0], "clear")          # called 0/0 with another ALT listed
        self.assertNotIn("4", status)                      # not sequenced

    def test_indels(self):
        self.assertEqual(screen.classify_array(self.deletion, "DI")[0], "carried")
        self.assertEqual(screen.classify_array(self.deletion, "II")[0], "clear")
        self.assertEqual(screen.classify_array(self.insertion, "DD")[0], "clear")
        self.assertEqual(screen.classify_array(self.insertion, "DI")[0], "carried")
        self.assertEqual(screen.classify_array(dict(ref="CG", alt="TA"), "DI")[0], "manual")


if __name__ == "__main__":
    unittest.main()
