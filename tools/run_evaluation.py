"""Run the fixed paired evaluation with real local RAG and Ollama."""
from __future__ import annotations

import argparse,json,sys,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from src.assistant import ManualOnlyAssistant
from src.config import EMBEDDING_MODEL,INCIDENTS_PATH,OLLAMA_BASE_URL,OLLAMA_MODEL,OLLAMA_NUM_CTX,OLLAMA_NUM_PREDICT,OLLAMA_TIMEOUT,ROOT,VECTOR_INDEX_DIR
from src.context_aware import ContextAwareAssistant
from src.embeddings import SentenceTransformerEmbedder
from src.evaluation import EvaluationConfig,EvaluationRunner,TimedCall,load_evaluation_data,read_csv_rows,run_metadata,summarize_rows,write_csv_rows
from src.incident_retrieval import IncidentRetriever,WEIGHTS,load_incidents
from src.llm import OllamaProvider
from src.retrieval import ManualFaissIndex

DATASET=ROOT/"data/evaluation/evaluation_scenarios.json"

def parser():
    value=argparse.ArgumentParser(description="Run the MachineAware AI paired evaluation")
    value.add_argument("--scenario",action="append",help="Evaluation ID such as EV-001; repeatable")
    value.add_argument("--category",help="Run one case category")
    value.add_argument("--mode",choices=("both","manual","context"),default="both")
    value.add_argument("--output",type=Path,default=ROOT/"results/evaluation/generated_results.csv")
    value.add_argument("--overwrite",action="store_true",help="Replace an existing result file")
    value.add_argument("--model",default=OLLAMA_MODEL)
    return value

def ollama_version():
    try:
        with urllib.request.urlopen(f"{OLLAMA_BASE_URL.rstrip('/')}/api/version",timeout=3) as response:return json.loads(response.read().decode("utf-8")).get("version","unknown")
    except Exception:return "unavailable"

def main(argv=None):
    args=parser().parse_args(argv);cases=load_evaluation_data(DATASET)
    if args.scenario:cases=[x for x in cases if x["scenario_id"] in set(args.scenario)]
    if args.category:cases=[x for x in cases if x["category"]==args.category]
    if not cases:raise SystemExit("No evaluation scenarios matched the filters.")
    modes=["manual","context"] if args.mode=="both" else [args.mode]
    config=EvaluationConfig(args.model,EMBEDDING_MODEL,4,3,0.1,OLLAMA_NUM_PREDICT,OLLAMA_NUM_CTX,False,dict(WEIGHTS))
    embedder=SentenceTransformerEmbedder(EMBEDDING_MODEL);index=ManualFaissIndex(embedder);index.load(VECTOR_INDEX_DIR)
    manual_timer=TimedCall(index,"search");incident_timer=TimedCall(IncidentRetriever(load_incidents(INCIDENTS_PATH),embedder),"search")
    llm_timer=TimedCall(OllamaProvider(args.model,OLLAMA_BASE_URL,OLLAMA_TIMEOUT,OLLAMA_NUM_PREDICT,OLLAMA_NUM_CTX),"generate")
    runner=EvaluationRunner(ManualOnlyAssistant(manual_timer,llm_timer,4),ContextAwareAssistant(manual_timer,incident_timer,llm_timer,4,3),config,manual_timer,incident_timer,llm_timer)
    rows=[] if args.overwrite else read_csv_rows(args.output);done={(x["scenario_id"],x["assistant_mode"]) for x in rows}
    metadata_path=args.output.with_suffix(".metadata.json")
    current_meta=run_metadata(config,DATASET);current_meta["ollama_version"]=ollama_version();current_meta["python_version"]=sys.version
    if metadata_path.exists() and not args.overwrite:
        previous=json.loads(metadata_path.read_text(encoding="utf-8"))
        if previous.get("configuration")!=current_meta["configuration"]:raise SystemExit("Existing output uses a different configuration. Choose another --output or use --overwrite.")
        current_meta=previous
    else:
        metadata_path.parent.mkdir(parents=True,exist_ok=True);metadata_path.write_text(json.dumps(current_meta,indent=2),encoding="utf-8")
    def persist(row):
        key=(row["scenario_id"],row["assistant_mode"])
        if key in done:return
        rows.append({**row,"run_timestamp":current_meta["run_timestamp"],"model_name":config.model_name,"embedding_model":config.embedding_model,"manual_top_k":config.manual_top_k,"incident_top_k":config.incident_top_k,"temperature":config.temperature,"num_predict":config.num_predict,"num_ctx":config.num_ctx,"feedback_memory_enabled":False})
        done.add(key);write_csv_rows(args.output,rows);write_csv_rows(args.output.with_name(args.output.stem+"_summary.csv"),summarize_rows(rows));print(f"saved {key[0]} {key[1]}")
    runner.run(cases,modes,persist)
    print(f"Evaluation complete: {args.output}")

if __name__=="__main__":main()
