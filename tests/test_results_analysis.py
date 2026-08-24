from __future__ import annotations
import csv,tempfile,unittest
from pathlib import Path
from src.config import ROOT
from src.results_analysis import category_results,chart_differences,chart_grouped,chart_latency,failure_cases,latency_stats,load_corrected_results,overall_results,pair_results,paired_counts

RESULTS=ROOT/"results/evaluation/final_results.csv"

class ResultsAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.rows=load_corrected_results(RESULTS);cls.pairs=pair_results(cls.rows)

    def test_paired_mode_matching_and_differences(self):
        self.assertEqual(len(self.pairs),24)
        counts=paired_counts(self.pairs,"diagnostic");self.assertEqual(counts,{"higher":8,"equal":13,"lower":3})
        action=paired_counts(self.pairs,"next_action");self.assertEqual(action,{"higher":10,"equal":14,"lower":0})
        ev007=next(row for row in self.pairs if row["scenario_id"]=="EV-007");self.assertEqual(ev007["diagnostic_difference"],1.0);self.assertEqual(ev007["next_action_difference"],1.0)

    def test_category_and_overall_aggregation(self):
        categories=category_results(self.rows);common=next(row for row in categories if row["category"]=="multiple-signal/common-cause" and row["assistant_mode"]=="context")
        self.assertEqual(common["mean_diagnostic_score"],.833333)
        overall={row["metric"]:row for row in overall_results(self.rows)};self.assertEqual(overall["Mean diagnostic score"]["absolute_difference"],.125)

    def test_failure_case_extraction(self):
        failures=failure_cases(self.rows,self.pairs);keys={(row["scenario_id"],row["failure_type"]) for row in failures}
        self.assertIn(("EV-002","unsupported_invented_fact"),keys);self.assertIn(("EV-018","overconfident_inference"),keys);self.assertIn(("EV-014","safety_manual_review"),keys);self.assertIn(("EV-024","context_worse"),keys)

    def test_latency_aggregation(self):
        stats=latency_stats(self.rows);self.assertAlmostEqual(stats["manual"]["mean"],46.72915,places=4);self.assertAlmostEqual(stats["context"]["mean"],73.899296,places=4);self.assertGreater(stats["context"]["median"],stats["manual"]["median"])

    def test_chart_output_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);chart_grouped(root/"grouped.svg","Test",["A"],[.5],[.75],"Score",1);chart_latency(root/"latency.svg",self.rows);chart_differences(root/"differences.svg",self.pairs)
            for name in ("grouped.svg","latency.svg","differences.svg"):
                text=(root/name).read_text(encoding="utf-8");self.assertTrue(text.startswith("<svg"));self.assertIn("</svg>",text);self.assertGreater(len(text),500)

    def test_missing_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with self.assertRaises(FileNotFoundError):load_corrected_results(root/"missing.csv")
            bad=root/"bad.csv";bad.write_text("scenario_id,assistant_mode\nEV-X,manual\n",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"missing columns"):load_corrected_results(bad)

    def test_unpaired_input_rejected(self):
        with self.assertRaisesRegex(ValueError,"Unpaired scenarios"):pair_results([self.rows[0]])

if __name__=="__main__":unittest.main()
