"""Offline unit tests for lit.py's JATS full-text parser and ClinicalTrials.gov filter builder."""
import argparse
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, ".agents", "skills", "health-research"))
import lit  # noqa: E402

SAMPLE_JATS = """<?xml version="1.0" encoding="UTF-8"?>
<article>
  <front>
    <journal-meta>
      <journal-title-group><journal-title>Test Pain Journal</journal-title></journal-title-group>
    </journal-meta>
    <article-meta>
      <article-id pub-id-type="pmid">12345678</article-id>
      <article-id pub-id-type="pmc">9999999</article-id>
      <article-id pub-id-type="doi">10.1000/test.1</article-id>
      <title-group><article-title>Graded Walking in Adults</article-title></title-group>
      <pub-date><year>2026</year></pub-date>
      <abstract>
        <sec><title>Background</title><p>Pain in migraine lacks trials.</p></sec>
        <sec><title>Conclusion</title><p>Walking reduced pain.</p></sec>
      </abstract>
    </article-meta>
  </front>
  <body>
    <sec>
      <title>Methods</title>
      <p>Participants aged 40 to 60 were randomised to walking or waitlist.</p>
    </sec>
    <sec>
      <title>Results</title>
      <p>Mean pain fell by 2.1 points.</p>
      <sec>
        <title>Adverse events</title>
        <p>Mild transient soreness occurred in 3 participants.</p>
      </sec>
      <table-wrap>
        <label>Table 1</label>
        <caption><p>Primary outcomes at 12 weeks</p></caption>
        <table>
          <thead><tr><th>Group</th><th>n</th><th>Pain change</th></tr></thead>
          <tbody>
            <tr><td>Walking</td><td>40</td><td>-2.1</td></tr>
            <tr><td>Control</td><td>40</td><td>-0.4</td></tr>
          </tbody>
        </table>
      </table-wrap>
    </sec>
  </body>
</article>
"""


class FullText(unittest.TestCase):
    def test_renders_headings_paragraphs_and_tables(self):
        out = lit.render_jats(SAMPLE_JATS)
        self.assertIn("# Graded Walking in Adults", out)
        self.assertIn("PMID 12345678", out)
        self.assertIn("PMC9999999", out)
        self.assertIn("# sections: Abstract; Methods; Results", out)
        self.assertIn("## Abstract", out)
        self.assertIn("## Methods", out)
        self.assertIn("### Adverse events", out)
        self.assertIn("**Table 1: Primary outcomes at 12 weeks**", out)
        self.assertIn("| Walking | 40 | -2.1 |", out)

    def test_section_filter_selects_matching_subsections(self):
        out = lit.render_jats(SAMPLE_JATS, section_filter="adverse")
        self.assertNotIn("Participants aged 40 to 60", out)
        self.assertIn("### Adverse events", out)
        self.assertIn("Mild transient soreness", out)


class TrialsParams(unittest.TestCase):
    def test_builds_status_phase_age_country_and_results_filters(self):
        args = argparse.Namespace(
            cond="migraine", intr="exercise", term=None,
            status="open,completed", phase="2,3", age="child,adult",
            country="Canada", has_results=True, max=10,
        )
        p = lit.build_trials_params(args)
        self.assertEqual(p["query.cond"], "migraine")
        self.assertEqual(p["query.intr"], "exercise")
        self.assertEqual(p["query.locn"], "AREA[LocationCountry]Canada")
        self.assertEqual(
            p["filter.overallStatus"],
            "RECRUITING,NOT_YET_RECRUITING,ENROLLING_BY_INVITATION,ACTIVE_NOT_RECRUITING,COMPLETED",
        )
        self.assertEqual(
            p["filter.advanced"],
            "AREA[Phase](PHASE2 OR PHASE3) AND AREA[StdAge](CHILD OR ADULT) AND AREA[ResultsFirstPostDate]RANGE[MIN,MAX]",
        )


if __name__ == "__main__":
    unittest.main()
