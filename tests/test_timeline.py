"""Offline test of fh.py's timeline link rewriting."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import fh  # noqa: E402

BASE = "people/Ann"
SRC = "people/Ann/symptoms/pain.md"


class RebaseLinks(unittest.TestCase):
    def test_sibling_and_parent_links(self):
        self.assertEqual(fh.rebase_links("see [x](other.md) and [y](../conditions/c.md)", SRC, BASE),
                         "see [x](symptoms/other.md) and [y](conditions/c.md)")

    def test_link_out_of_person_folder(self):
        self.assertEqual(fh.rebase_links("[k](../../../knowledge/k.md)", SRC, BASE), "[k](../../knowledge/k.md)")

    def test_fragment_kept(self):
        self.assertEqual(fh.rebase_links("[x](../a.md#top)", SRC, BASE), "[x](a.md#top)")

    def test_urls_and_anchors_untouched(self):
        text = "[a](https://example.org/x) [b](#here) [c](mailto:a@b.c)"
        self.assertEqual(fh.rebase_links(text, SRC, BASE), text)

    def test_file_at_person_root(self):
        self.assertEqual(fh.rebase_links("[x](symptoms/a.md)", "people/Ann/info.md", BASE), "[x](symptoms/a.md)")


class TherapiesAndTreatments(unittest.TestCase):
    def setUp(self):
        import shutil
        import tempfile
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        shutil.copytree(os.path.join(ROOT, "docs"), os.path.join(self.root, "docs"))
        shutil.copytree(os.path.join(ROOT, "knowledge"), os.path.join(self.root, "knowledge"))
        for name in ("AGENTS.md", "DATA.md"):
            self.write(name, "stub\n")
        old = fh.ROOT
        fh.ROOT = self.root
        self.addCleanup(setattr, fh, "ROOT", old)

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_therapies_and_treatments_check_and_build(self):
        self.write("people/Ann/info.md", "---\nname: Ann\ndob: 2000-01-01\n---\n")
        self.write("people/Ann/symptoms/pain.md", "---\nname: Wrist pain\nstatus: active\n---\n")
        self.write("people/Ann/therapies/wrist-splint.md",
                   "---\nname: Wrist splint\nstatus: active\nkind: support\n"
                   "schedule: Nightly\npurpose: Rest the wrist\n"
                   "treats: [symptoms/pain.md]\n---\n\n- Helps by morning.\n\n"
                   "## Questions for clinicians\n\n- Should it be worn all day?\n\n"
                   "## History\n\n- 2026-01-10: Started.\n")
        self.write("people/Ann/therapies/old-tens.md",
                   "---\nname: TENS unit\nstatus: stopped\nkind: device\n---\n\n"
                   "## Questions for clinicians\n\n- Old stopped question.\n")
        self.write("people/Ann/research/hypotheses/muscle-guarding.md",
                   "---\nname: Muscle guarding\nstatus: open\nexplains: [symptoms/pain.md]\n---\n\n"
                   "## Evidence for\n\n- Tight.\n\n## Evidence against\n\n- None.\n\n## Next steps\n\n- Ask.\n")
        self.write("people/Ann/research/treatments/walking-program.md",
                   "---\nname: Walking program\nstatus: supported\nkind: physical\n"
                   "route: either\ntargets: [symptoms/pain.md, research/hypotheses/muscle-guarding.md]\n---\n\n"
                   "## Evidence for\n\n- Helpful.\n\n## Evidence against\n\n- Small trials.\n\n"
                   "## Fit and safety\n\n- Safe.\n\n## Next steps\n\n- Try twice weekly.\n\n"
                   "## Questions for clinicians\n\n- Any distance limits?\n")
        self.write("people/Ann/research/treatments/bogus-device.md",
                   "---\nname: Unproven gadget\nstatus: ruled-out\nkind: device\n---\n\n"
                   "## Evidence for\n\n- None.\n\n## Evidence against\n\n- Marketing only.\n\n"
                   "## Fit and safety\n\n- Unknown.\n\n## Next steps\n\n- None.\n\n"
                   "## Questions for clinicians\n\n- Should not appear in summary.\n")
        self.write("people/Ann/research/treatments/weak-drug.md",
                   "---\nname: Weak off-label drug\nstatus: weakened\nkind: medication\n---\n\n"
                   "## Evidence for\n\n- Pilot.\n\n## Evidence against\n\n- Null RCTs.\n\n"
                   "## Fit and safety\n\n- Watch liver.\n\n## Next steps\n\n- Ask MD.\n\n"
                   "## Questions for clinicians\n\n- Detailed weak-drug question omitted inline.\n")
        self.write("people/Ann/research/inbox.md",
                   "Findings awaiting review.\n\n## Clinical and treatment items\n\n- 2026-01-10: Item.\n")
        self.write("people/Ann/research/queue.md",
                   "Open questions.\n\n## Active\n\n- Does walking help?\n")
        self.write("people/Ann/research/watchlist.md",
                   "Topics to re-check.\n\n- **Trial NCT00000001** (last checked 2026-01-10): awaiting results.\n")
        for rel, content in fh.generated_files().items():
            self.write(rel, content)
        errors = []
        fh.check(errors)
        self.assertEqual(errors, [])
        summary = fh.read("people/Ann/summary.md")
        self.assertIn("## Therapies and supports", summary)
        self.assertIn("[Wrist splint](therapies/wrist-splint.md): Nightly. Rest the wrist", summary)
        self.assertNotIn("[TENS unit]", summary)
        self.assertIn("Should it be worn all day?", summary)
        self.assertIn("Any distance limits?", summary)
        self.assertNotIn("Old stopped question.", summary)
        self.assertNotIn("Should not appear in summary.", summary)
        self.assertNotIn("Detailed weak-drug question omitted inline.", summary)
        self.assertIn("Questions on weakened candidates (on their pages): "
                      "[Weak off-label drug](research/treatments/weak-drug.md).", summary)
        timeline = fh.read("people/Ann/timeline.md")
        self.assertIn("2026-01-10: [Wrist splint](therapies/wrist-splint.md): Started.", timeline)

    def test_allowed_sections_rejects_unsectioned_bullets_and_bad_headings(self):
        self.write("people/Ann/info.md", "---\nname: Ann\ndob: 2000-01-01\n---\n")
        self.write("people/Ann/research/inbox.md", "Inbox.\n\n- 2026-01-01: Loose bullet.\n\n## Misc\n\n- Bad.\n")
        for rel, content in fh.generated_files().items():
            self.write(rel, content)
        errors = []
        fh.check(errors)
        self.assertEqual(len(errors), 2, errors)
        self.assertIn("unknown section '## Misc'", errors[0])
        self.assertIn("bullets must sit under a '## ' section", errors[1])


if __name__ == "__main__":
    unittest.main()
