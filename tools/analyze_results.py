"""Regenerate final tables, charts, and report without Ollama."""
from __future__ import annotations
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.config import ROOT
from src.results_analysis import *

def main(argv=None):
    parser=argparse.ArgumentParser(description="Analyze corrected MachineAware AI evaluation results")
    parser.add_argument("--input",type=Path,default=ROOT/"results/evaluation/final_results.csv")
    parser.add_argument("--metadata",type=Path,default=ROOT/"results/evaluation/metadata.json")
    parser.add_argument("--output-dir",type=Path,default=ROOT/"results/analysis")
    args=parser.parse_args(argv);rows=load_corrected_results(args.input);pairs=pair_results(rows);overall=overall_results(rows);categories=category_results(rows);failures=failure_cases(rows,pairs)
    args.output_dir.mkdir(parents=True,exist_ok=True);figures=args.output_dir/"figures"
    write_csv(args.output_dir/"overall_results.csv",overall);write_csv(args.output_dir/"category_results.csv",categories);write_csv(args.output_dir/"scenario_comparison.csv",pairs);write_csv(args.output_dir/"failure_cases.csv",failures)
    chart_grouped(figures/"overall_scores.svg","Overall diagnostic and next-action scores",["Diagnostic","Next action"],[overall[0]["manual_rag"],overall[1]["manual_rag"]],[overall[0]["context_aware"],overall[1]["context_aware"]],"Mean score",1.0)
    cat={(r["category"],r["assistant_mode"]):r for r in categories};labels=[CATEGORY_LABELS[x] for x in CATEGORY_ORDER]
    chart_grouped(figures/"diagnostic_by_category.svg","Diagnostic score by scenario category",labels,[cat[(x,"manual")]["mean_diagnostic_score"] for x in CATEGORY_ORDER],[cat[(x,"context")]["mean_diagnostic_score"] for x in CATEGORY_ORDER],"Mean diagnostic score",1.0)
    chart_grouped(figures/"next_action_by_category.svg","Next-action score by scenario category",labels,[cat[(x,"manual")]["mean_next_action_score"] for x in CATEGORY_ORDER],[cat[(x,"context")]["mean_next_action_score"] for x in CATEGORY_ORDER],"Mean next-action score",1.0)
    chart_claims(figures/"claim_behavior.svg",rows);chart_latency(figures/"latency_comparison.svg",rows);chart_differences(figures/"scenario_differences.svg",pairs)
    metadata=json.loads(args.metadata.read_text(encoding="utf-8")) if args.metadata.exists() else {};report=build_report(overall,categories,pairs,failures,metadata);(args.output_dir/"results_analysis.md").write_text(report,encoding="utf-8")
    print(f"Analyzed {len(pairs)} paired scenarios without generation: {args.output_dir}")
if __name__=="__main__":main()
