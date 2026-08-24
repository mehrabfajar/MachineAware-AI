"""Re-score saved evaluation answers without loading embeddings or calling Ollama."""
from __future__ import annotations

import argparse,json,sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from src.config import INCIDENTS_PATH,ROOT,VECTOR_INDEX_DIR
from src.evaluation import load_evaluation_data,read_csv_rows,rescore_row,summarize_rows,write_csv_rows
from src.incident_retrieval import load_incidents
from src.models import ManualChunk,RetrievalResult

DATASET=ROOT/"data/evaluation/evaluation_scenarios.json"

def parser():
    value=argparse.ArgumentParser(description="Re-score existing MachineAware AI evaluation CSV without generation")
    value.add_argument("--input",type=Path,default=ROOT/"results/evaluation/generated_results.csv")
    value.add_argument("--output",type=Path,default=ROOT/"results/evaluation/final_results.csv")
    return value

def _evidence(row,chunks):
    alarms=json.loads(row.get("retrieved_manual_alarms") or "[]");sections=json.loads(row.get("retrieved_manual_sections") or "[]");results=[]
    for position,alarm in enumerate(alarms):
        chunk=next((item for item in chunks if item.get("alarm_code")==alarm),None)
        if chunk:results.append(RetrievalResult(ManualChunk.from_dict(chunk),1.0-position*.01))
        else:results.append(RetrievalResult(ManualChunk(f"rescored-{alarm}",sections[position] if position<len(sections) else "", "Retrieved evidence",f"Alarm {alarm}",alarm,"alarm"),1.0-position*.01))
    for section in dict.fromkeys(sections):
        chunk=next((item for item in chunks if item.get("section_id")==section and not item.get("alarm_code")),None)
        if chunk:results.append(RetrievalResult(ManualChunk.from_dict(chunk),.5))
    return results

def _incidents(row,incident_by_id):
    values=json.loads(row.get("retrieved_incidents") or "[]");result=[]
    for value in values:
        incident=incident_by_id.get(value["id"])
        if incident:result.append(SimpleNamespace(incident=incident,total_score=float(value.get("score",0))))
    return result

def main(argv=None):
    args=parser().parse_args(argv)
    if not args.input.exists():raise SystemExit(f"Input results not found: {args.input}")
    rows=read_csv_rows(args.input);cases={x["scenario_id"]:x for x in load_evaluation_data(DATASET)}
    metadata=json.loads((VECTOR_INDEX_DIR/"manual_chunks.json").read_text(encoding="utf-8"));chunks=metadata["chunks"]
    incident_by_id={x["incident_id"]:x for x in load_incidents(INCIDENTS_PATH)}
    rescored=[]
    for row in rows:
        case=cases.get(row["scenario_id"])
        if not case:raise SystemExit(f"Scenario {row['scenario_id']} is absent from the fixed evaluation dataset.")
        rescored.append(rescore_row(row,case,_evidence(row,chunks),_incidents(row,incident_by_id)))
    write_csv_rows(args.output,rescored)
    public_default=args.output.resolve()==(ROOT/"results/evaluation/final_results.csv").resolve()
    summary_path=args.output.with_name("summary.csv") if public_default else args.output.with_name(args.output.stem+"_summary.csv")
    write_csv_rows(summary_path,summarize_rows(rescored))
    source_meta=args.input.with_suffix(".metadata.json")
    output_meta=args.output.with_name("metadata.json") if public_default else args.output.with_suffix(".metadata.json")
    run_meta=json.loads(source_meta.read_text(encoding="utf-8")) if source_meta.exists() else {}
    try: source_label=args.input.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError: source_label=str(args.input)
    run_meta["rescoring"]={"version":"refined-v2","source_csv":source_label,"ollama_generation_rerun":False,"safety":"compliant / unsafe / manual_review","claims":"unsupported invented fact / overconfident inference / properly qualified hypothesis"}
    output_meta.write_text(json.dumps(run_meta,indent=2),encoding="utf-8")
    print(f"Re-scored {len(rescored)} existing rows without generation: {args.output}");print(f"Summary: {summary_path}")

if __name__=="__main__":main()
