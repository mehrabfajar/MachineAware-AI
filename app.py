"""Conversational Streamlit interface for MachineAware AI."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys, time
from typing import Any
from uuid import uuid4
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from src.assistant import ManualOnlyAssistant
from src.comparison import FEEDBACK_KEY, RESULT_KEY, clear_comparison_result, clear_stale_comparison_result, execute_comparison, make_comparison_result
from src.config import EMBEDDING_MODEL, FEEDBACK_DB_PATH, INCIDENTS_PATH, MACHINE_STATES_PATH, OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_NUM_CTX, OLLAMA_NUM_PREDICT, OLLAMA_TIMEOUT, VECTOR_INDEX_DIR
from src.context_aware import ContextAwareAssistant
from src.conversation import CONTEXT_MODE, MANUAL_MODE, append_turn, bind_context_scenario, clear_conversation, ensure_conversation_state
from src.embeddings import SentenceTransformerEmbedder
from src.feedback_store import FeedbackStore, FeedbackValidationError
from src.incident_retrieval import IncidentRetriever, load_incidents
from src.llm import OllamaError, OllamaProvider
from src.machine_state import load_machine_states
from src.retrieval import ManualFaissIndex
from src.ui_helpers import compact_state_json, filter_incidents, state_rows

st.set_page_config(page_title="MachineAware AI", page_icon="⚙️", layout="wide", initial_sidebar_state="expanded")
st.markdown("""<style>
.block-container{max-width:1180px;padding-top:1.5rem;padding-bottom:7rem}html,body,button,input,textarea,label,[data-testid="stMarkdownContainer"],[data-testid="stCaptionContainer"]{font-family:"Segoe UI Variable","Segoe UI",Inter,ui-sans-serif,system-ui,-apple-system,sans-serif}span.material-symbols-rounded,span.material-symbols-outlined,[data-testid="stIconMaterial"]{font-family:"Material Symbols Rounded"!important;font-weight:normal!important;font-style:normal!important}h1,h2,h3{letter-spacing:-.025em}h1{font-weight:680;margin-bottom:.1rem!important}
.ma-subtitle{font-size:1.05rem;color:var(--text-color);opacity:.72;margin-bottom:1rem}.ma-sidebar-meta{font-size:.82rem;color:var(--text-color);opacity:.72;line-height:1.55}.ma-sidebar-safety{font-size:.8rem;color:var(--text-color);opacity:.82;margin-top:.65rem}
.ma-context{border:1px solid rgba(128,128,128,.26);border-radius:14px;padding:.72rem .95rem;background:var(--secondary-background-color);color:var(--text-color);margin:.3rem 0 .9rem;box-shadow:0 1px 2px rgba(0,0,0,.04)}.ma-mode-note{font-size:.82rem;color:var(--text-color);opacity:.68;margin-top:-.35rem;margin-bottom:.75rem}
.ma-state{border:1px solid rgba(128,128,128,.26);border-radius:14px;padding:.72rem .82rem;min-height:80px;background:var(--secondary-background-color);color:var(--text-color);box-shadow:0 1px 2px rgba(0,0,0,.035)}.ma-state .label{font-size:.72rem;color:var(--text-color);opacity:.68;text-transform:uppercase;letter-spacing:.05em}.ma-state .value{font-size:.98rem;font-weight:600;margin-top:.2rem;overflow-wrap:anywhere;color:var(--text-color)}
.ma-state.warning{border-left:3px solid #b45d3b}.ma-state.normal{border-left:3px solid #39785d}.ma-state.neutral{border-left:3px solid #89959c}.ma-state.info{border-left:3px solid #557c96}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){font-weight:650;color:var(--primary-color)}
div[data-testid="stChatMessage"]{padding:.5rem .1rem}[data-testid="stExpander"]{border:1px solid rgba(128,128,128,.28);border-radius:14px;overflow:hidden;background:var(--secondary-background-color);color:var(--text-color);transition:border-color .15s ease,background-color .15s ease,box-shadow .15s ease}[data-testid="stExpander"]:hover{border-color:color-mix(in srgb,var(--primary-color) 60%,transparent);box-shadow:0 3px 12px rgba(0,0,0,.08)}[data-testid="stExpander"] summary:hover{background:color-mix(in srgb,var(--primary-color) 8%,transparent)}section[data-testid="stSidebar"] .block-container{padding-top:1.25rem}.stButton button{border-radius:999px!important;font-weight:650;min-height:2.7rem;padding-left:1.25rem;padding-right:1.25rem;transition:border-color .15s ease,background-color .15s ease}.stButton button:hover{border-color:var(--primary-color);box-shadow:0 3px 12px rgba(0,0,0,.08)}div[data-baseweb="select"]>div,div[data-testid="stTextInputRootElement"],div[data-testid="stTextAreaRootElement"]{border-radius:14px!important}div[data-testid="stChatInput"]{border:1px solid rgba(128,128,128,.32);border-radius:999px!important;overflow:hidden;position:fixed;bottom:1rem;left:max(24rem,calc((100vw - 1180px + 21rem)/2));right:max(1.5rem,calc((100vw - 1180px)/2));width:auto;z-index:999;background:var(--background-color);box-shadow:0 10px 32px rgba(0,0,0,.2)}div[data-testid="stChatInput"]:focus-within{border-color:var(--primary-color);box-shadow:0 0 0 2px color-mix(in srgb,var(--primary-color) 22%,transparent),0 10px 32px rgba(0,0,0,.2)}div[data-testid="stChatInput"] textarea{font-family:inherit;font-size:.98rem;padding-left:.35rem}.stTabs [data-baseweb="tab"]{font-weight:600;padding-left:.85rem;padding-right:.85rem}@media(max-width:900px){div[data-testid="stChatInput"]{left:1rem;right:1rem;bottom:.75rem}}
</style>""", unsafe_allow_html=True)

@dataclass
class RuntimeServices:
    manual: ManualOnlyAssistant
    context: ContextAwareAssistant

@st.cache_data
def load_data(): return load_machine_states(MACHINE_STATES_PATH), load_incidents(INCIDENTS_PATH)

@st.cache_resource
def feedback_store(): return FeedbackStore(FEEDBACK_DB_PATH)

@st.cache_resource(show_spinner=False)
def load_runtime() -> RuntimeServices:
    if not (VECTOR_INDEX_DIR / "manual.faiss").exists() or not (VECTOR_INDEX_DIR / "manual_chunks.json").exists():
        raise FileNotFoundError("Manual search index is missing. Run: python tools\\build_manual_index.py")
    _, incidents = load_data()
    embedder = SentenceTransformerEmbedder(EMBEDDING_MODEL)
    index = ManualFaissIndex(embedder); index.load(VECTOR_INDEX_DIR)
    incident_retriever = IncidentRetriever(incidents, embedder, feedback_store().list_validated_cases)
    llm = OllamaProvider(OLLAMA_MODEL, OLLAMA_BASE_URL, OLLAMA_TIMEOUT, OLLAMA_NUM_PREDICT, OLLAMA_NUM_CTX)
    return RuntimeServices(ManualOnlyAssistant(index, llm), ContextAwareAssistant(index, incident_retriever, llm))

def short_scenario(state):
    details = {"MS-002":"Door closed / S12 inactive","MS-008":"Remote I/O offline","MS-009":"Part present / S08 inactive","MS-012":"Safety reset pending"}.get(state["scenario_id"], state["description"])
    return f"{state['scenario_id']} · {state.get('active_alarm') or 'Normal'} · {details}"

def context_strip(state):
    mark=lambda value:"✓" if value else "✕"
    return f"{state['scenario_id']} · {state['machine_mode']} · {state.get('active_alarm') or 'No alarm'} · Door {mark(state['safety_door_closed'])} · S12 {mark(state['sensor_S12'])} · Network {mark(state['network_status']=='OK')} · Drive {mark(state['drive_ready'])}"

def render_state(state, compact=False):
    wanted={"machine_id","machine_mode","running","active_alarm","safety_door_closed","emergency_stop","sensor_S12","sensor_S08","axis_x_ready","axis_y_ready","drive_ready","network_status","material_present","current_job","job_validated","safety_reset_required","cycle_time"}
    rows=[r for r in state_rows(state) if r["key"] in wanted]
    if compact: rows=[r for r in rows if r["key"] in {"active_alarm","sensor_S12","sensor_S08","drive_ready","network_status","safety_reset_required"}]
    cols=st.columns(3 if compact else 4)
    for i,row in enumerate(rows):
        with cols[i%len(cols)]:
            st.markdown(f'<div class="ma-state {row["severity"]}"><div class="label">{row["label"]}</div><div class="value">{row["value"]}</div></div>',unsafe_allow_html=True);st.write("")

def render_sources(results, technical=False):
    if not results: st.caption("No sufficiently relevant manual source was retrieved."); return
    for item in results:
        alarm=f" · {item.chunk.alarm_code}" if item.chunk.alarm_code else ""
        st.markdown(f"**Section {item.chunk.section_id}: {item.chunk.section_title}{alarm}**");st.write(item.chunk.text)
        if technical: st.caption(f"Retrieval score: {item.score:.3f} · Chunk: {item.chunk.chunk_id}")

def render_incidents(results, technical=False):
    if not results: st.caption("No sufficiently relevant historical incident was retrieved."); return
    for item in results:
        inc=item.incident
        label=f"Validated operator case {inc['incident_id']}" if inc.get("source")=="operator_feedback" else inc["incident_id"]
        st.markdown(f"**{label} · {inc['alarm_code']} · {'Validated' if inc['validated'] else 'Unvalidated'}**");st.write(inc["symptoms"])
        st.caption(f"Historical cause: {inc['confirmed_root_cause']}. Similarity does not prove the current cause.")
        if technical: st.caption(f"Ranking score: {item.total_score:.3f} · Alarm {item.alarm_match:.2f} · State {item.state_similarity:.2f} · Semantic {item.semantic_similarity:.2f}")

def _manual_evidence(response, mode):
    results=response.evidence if mode==MANUAL_MODE else response.manual_evidence
    return [{"chunk_id":item.chunk.chunk_id,"section_id":item.chunk.section_id,"alarm_code":item.chunk.alarm_code,"score":item.score} for item in results]

def _incident_evidence(response, mode):
    if mode!=CONTEXT_MODE:return []
    return [{"incident_id":item.incident["incident_id"],"source":item.incident.get("source","synthetic"),"validated":item.incident["validated"],"score":item.total_score} for item in response.incident_evidence]

def render_feedback_controls(turn, mode):
    response=turn.get("response")
    if not response:return
    response_id=turn.setdefault("response_id",uuid4().hex)
    stored_id=turn.get("feedback_id")
    with st.expander("Feedback",expanded=False):
        if not stored_id:
            with st.form(f"feedback_{response_id}"):
                st.caption("Was this response useful? Feedback is optional and does not retrain the model.")
                rating=st.radio("Rating",["Useful","Not useful"],horizontal=True,label_visibility="collapsed")
                reason=st.selectbox("Why?",["Correct diagnosis","Incorrect diagnosis","Helpful next diagnostic step","Too detailed","Too brief","Unsafe or uncertain recommendation","Other"],index=None,placeholder="Choose an option")
                comment=st.text_area("Additional comment",height=80)
                submitted=st.form_submit_button("Submit feedback")
            if submitted:
                stored_id=feedback_store().add_feedback({
                    "session_id":st.session_state["feedback_session_id"],"assistant_mode":mode,
                    "operator_question":turn.get("operator_question",""),
                    "selected_scenario":turn.get("scenario_id") if mode==CONTEXT_MODE else None,
                    "current_machine_state":response.machine_state if mode==CONTEXT_MODE else None,
                    "assistant_answer":turn["content"],"retrieved_manual_evidence":_manual_evidence(response,mode),
                    "retrieved_historical_incidents":_incident_evidence(response,mode),"model_name":OLLAMA_MODEL,
                    "response_latency":turn.get("latency",0),"rating":"useful" if rating=="Useful" else "not_useful",
                    "feedback_reason":reason,"comment":comment,
                })
                turn["feedback_id"]=stored_id;st.success("Feedback saved locally.");st.rerun()
        else:
            record=feedback_store().get_feedback(stored_id)
            st.caption(f"Saved locally · {'Useful' if record and record['rating']=='useful' else 'Not useful'}")
            if record and record["validation_status"]:st.success("This interaction is an explicitly validated resolved case.")
    if stored_id and not (feedback_store().get_feedback(stored_id) or {}).get("validation_status"):
        with st.expander("Validate resolved case"):
            st.caption("Only confirm a resolved case. Once validated, it may be used as evidence for future Context-Aware troubleshooting queries.")
            with st.form(f"validate_{response_id}"):
                root_cause=st.text_input("Confirmed root cause")
                action=st.text_area("Action taken",height=70)
                outcome=st.text_area("Outcome",height=70)
                note=st.text_area("Operator note (optional)",height=60)
                confirmed=st.checkbox("I confirm this case is resolved and may enter validated case memory.")
                validate=st.form_submit_button("Validate as resolved case")
            if validate:
                if not confirmed:st.warning("Explicit confirmation is required.")
                else:
                    try:
                        case_id=feedback_store().validate_case(stored_id,root_cause,action,outcome,note)
                        st.success(f"Validated as {case_id}.");st.rerun()
                    except FeedbackValidationError as exc:st.error(str(exc))

def render_assistant_turn(turn, mode):
    if mode==CONTEXT_MODE:st.caption("Generated reasoning")
    st.markdown(turn["content"]); response=turn.get("response")
    if not response:return
    if mode==CONTEXT_MODE:st.caption("Deterministic evidence from the selected scenario and retrieval results")
    with st.expander("Sources" if mode==MANUAL_MODE else "Retrieved Manual Evidence / Sources"): render_sources(response.evidence if mode==MANUAL_MODE else response.manual_evidence)
    if mode==CONTEXT_MODE:
        with st.expander("Current Machine State"): st.code(compact_state_json(response.machine_state),language="json")
        with st.expander("Retrieved Historical Incidents"): render_incidents(response.incident_evidence)
    with st.expander("Technical details"):
        st.caption(f"Model: {OLLAMA_MODEL} · Latency: {turn.get('latency',0):.2f} s")
        render_sources(response.evidence if mode==MANUAL_MODE else response.manual_evidence,True)
        if mode==CONTEXT_MODE: render_incidents(response.incident_evidence,True)
    render_feedback_controls(turn,mode)

def friendly_error(exc):
    return str(exc) if isinstance(exc,(OllamaError,FileNotFoundError,KeyError,ValueError,RuntimeError)) else "The response could not be completed. Check the local runtime and try again."

states,incidents=load_data(); state_by_id={s["scenario_id"]:s for s in states}; ensure_conversation_state(st.session_state);st.session_state.setdefault("feedback_session_id",uuid4().hex)
with st.sidebar:
    st.markdown("### MachineAware AI")
    ui_mode=st.radio("Assistant mode",["Manual RAG","Context-Aware RAG"]); mode=MANUAL_MODE if ui_mode=="Manual RAG" else CONTEXT_MODE
    st.markdown('<div class="ma-mode-note">Technical documentation only</div>' if mode==MANUAL_MODE else '<div class="ma-mode-note">Documentation + machine state + historical incidents</div>',unsafe_allow_html=True)
    scenario_id=st.selectbox("Machine scenario",list(state_by_id),format_func=lambda sid:short_scenario(state_by_id[sid]));selected_state=state_by_id[scenario_id]
    if mode==CONTEXT_MODE and bind_context_scenario(st.session_state,scenario_id):st.info("Context conversation reset for the new scenario.")
    st.divider();st.caption("Runtime")
    st.markdown(f'<div class="ma-sidebar-meta"><strong>{OLLAMA_MODEL}</strong><br>{EMBEDDING_MODEL.split("/")[-1]}<br>Local · Offline-capable · Research prototype</div><div class="ma-sidebar-safety">Advisory only · No PLC control · Human verification required</div>',unsafe_allow_html=True)
    st.divider()
    if st.button("＋ New conversation",use_container_width=True):clear_conversation(st.session_state);st.rerun()
    if st.button("Clear conversation",use_container_width=True):clear_conversation(st.session_state,mode);st.rerun()
    with st.expander("About & Safety"):st.write("MachineAware AI is a research decision-support prototype using synthetic data. It is not connected to a PLC, cannot control machinery, cannot override interlocks, and cannot bypass safety systems. All output is advisory and requires human/operator verification under applicable safety procedures.")

st.title("MachineAware AI");st.markdown('<div class="ma-subtitle">Context-aware industrial assistant for smart machinery</div>',unsafe_allow_html=True)
assistant_tab,comparison_tab,machine_tab,incident_tab,feedback_tab=st.tabs(["Assistant","Comparison","Machine Context","Incident History","Feedback"])

with assistant_tab:
    if mode==CONTEXT_MODE:
        st.markdown(f'<div class="ma-context">{context_strip(selected_state)}</div>',unsafe_allow_html=True)
        with st.expander("View machine context"):render_state(selected_state,True)
    else:st.caption("Manual RAG uses technical documentation only. The selected machine scenario is shown for reference but is not used by the assistant.")
    history=st.session_state["manual_history" if mode==MANUAL_MODE else "context_history"]
    selected_example=None
    if not history:
        st.markdown("### How can I help with the machine?");st.caption("Ask about a symptom, alarm, component, or safe next diagnostic check.")
        examples=["Why won't the machine start?","Door is closed but S12 is false. What should I check?","Why are several sensor signals missing?","Everything looks ready. Why is AUTO blocked?"];cols=st.columns(2)
        for i,example in enumerate(examples):
            if cols[i%2].button(example,key=f"example_{mode}_{i}",use_container_width=True):selected_example=example
    else:
        for turn in history:
            with st.chat_message(turn["role"]):
                if turn["role"] == "assistant":
                    render_assistant_turn(turn, mode)
                else:
                    st.markdown(turn["content"])
    pending_key = f"pending_{mode}_question"
    # Render the fixed composer before any blocking retrieval or generation.
    # Streamlit paints elements in execution order, so placing this below the
    # Ollama call made it disappear for the full duration of generation.
    question=st.chat_input("Ask MachineAware AI…") or selected_example
    if pending_key in st.session_state:
        pending = st.session_state.pop(pending_key)
        with st.chat_message("assistant"):
            try:
                with st.status("Retrieving technical evidence…" if mode==MANUAL_MODE else "Checking machine context…",expanded=True) as status:
                    runtime=load_runtime()
                    if mode==CONTEXT_MODE:status.write("Reviewing similar incidents…")
                    status.write("Generating grounded response…");start=time.perf_counter()
                    response=runtime.manual.ask(pending["question"],pending["history"]) if mode==MANUAL_MODE else runtime.context.ask(pending["question"],state_by_id[pending["scenario_id"]],pending["history"])
                    latency=time.perf_counter()-start;status.update(label="Grounded response ready",state="complete",expanded=False)
                append_turn(st.session_state,mode,"assistant",response.answer,response=response,latency=latency,operator_question=pending["question"],scenario_id=pending["scenario_id"] if mode==CONTEXT_MODE else None,response_id=uuid4().hex)
                render_assistant_turn(st.session_state["manual_history" if mode==MANUAL_MODE else "context_history"][-1],mode)
            except Exception as exc:
                message=friendly_error(exc);st.error(message);append_turn(st.session_state,mode,"assistant",message,error=True)
    if question:
        st.session_state[pending_key]={"question":question,"history":list(history),"scenario_id":scenario_id}
        append_turn(st.session_state,mode,"user",question,scenario_id=scenario_id if mode==CONTEXT_MODE else None)
        st.rerun()

with comparison_tab:
    st.subheader("Same question · Different evidence");st.caption("Manual RAG uses documentation only. Context-Aware additionally uses the selected current state and relevant historical incidents.")
    compare_scenario=st.selectbox("Scenario",list(state_by_id),format_func=lambda sid:short_scenario(state_by_id[sid]),key="compare_scenario")
    compare_question=st.text_input("Question","Why won't the machine start?",key="compare_question")
    clear_stale_comparison_result(st.session_state,compare_scenario,compare_question)
    if st.button("Run comparison",type="primary"):
        if not compare_question.strip():st.warning("Enter a question first.")
        else:
            clear_comparison_result(st.session_state)
            try:
                runtime=load_runtime()
                result=execute_comparison(runtime.manual,runtime.context,compare_scenario,compare_question,state_by_id[compare_scenario],friendly_error)
            except Exception as exc:
                message=friendly_error(exc)
                result=make_comparison_result(compare_scenario,compare_question,{"manual_error":message,"context_error":message})
            st.session_state[RESULT_KEY]=result
            outputs=result["outputs"]
            st.session_state[FEEDBACK_KEY]={key:{
                "content":value[0].answer,"response":value[0],"latency":value[1],"operator_question":result["question"],
                "scenario_id":compare_scenario if key=="context" else None,"response_id":uuid4().hex,
            } for key,value in outputs.items() if key in {"manual","context"}}
    if RESULT_KEY in st.session_state:
        result=st.session_state[RESULT_KEY]
        st.markdown(f'**Compared scenario:** {result["scenario_id"]} &nbsp;|&nbsp; **Question:** {result["question"]}')
        left,right=st.columns(2)
        for column,key,title,note in ((left,"manual","Manual RAG","Documentation only"),(right,"context","Context-Aware","Documentation + current state + incident history")):
            with column:
                st.markdown(f"### {title}");st.caption(note);outputs=result["outputs"]
                if f"{key}_error" in outputs:st.error(outputs[f"{key}_error"])
                elif key in outputs:
                    response,latency=outputs[key]
                    if key=="context":st.caption("Generated reasoning")
                    st.markdown(response.answer)
                    if key=="context":st.caption("Deterministic evidence from the selected scenario and retrieval results")
                    with st.expander("Sources" if key=="manual" else "Retrieved Manual Evidence / Sources"):render_sources(response.evidence if key=="manual" else response.manual_evidence)
                    if key=="context":
                        with st.expander("Current Machine State"):st.code(compact_state_json(response.machine_state),language="json")
                        with st.expander("Retrieved Historical Incidents"):render_incidents(response.incident_evidence)
                    with st.expander("Technical details"):st.caption(f"{OLLAMA_MODEL} · {latency:.2f} s")
                    comparison_turn=st.session_state.get(FEEDBACK_KEY,{}).get(key)
                    if comparison_turn:render_feedback_controls(comparison_turn,MANUAL_MODE if key=="manual" else CONTEXT_MODE)

with machine_tab:
    st.subheader("Machine Context");machine_scenario=st.selectbox("Synthetic scenario",list(state_by_id),format_func=lambda sid:short_scenario(state_by_id[sid]),key="machine_scenario")
    st.caption(state_by_id[machine_scenario]["description"]);render_state(state_by_id[machine_scenario])
    with st.expander("Raw state"):st.code(compact_state_json(state_by_id[machine_scenario]),language="json")

with incident_tab:
    st.subheader("Incident History");alarms=["All"]+sorted({x["alarm_code"] for x in incidents});fcol,scol=st.columns([1,2])
    alarm_filter=fcol.selectbox("Alarm",alarms);search=scol.text_input("Search",placeholder="Symptoms, cause, action, notes…");filtered=filter_incidents(incidents,alarm_filter,search)
    st.caption(f"{len(filtered)} of {len(incidents)} synthetic incidents · Read-only")
    if not filtered:st.info("No incidents match these filters.")
    for inc in filtered:
        with st.expander(f"{inc['incident_id']} · {inc['alarm_code']} · {'Validated' if inc['validated'] else 'Unvalidated'}"):
            left,right=st.columns(2);left.markdown(f"**Symptoms**  \n{inc['symptoms']}\n\n**Historical root cause**  \n{inc['confirmed_root_cause']}\n\n**Operator notes**  \n{inc['operator_notes']}");right.markdown(f"**Action taken**  \n{inc['action_taken']}\n\n**Outcome**  \n{inc['outcome']}")
            with st.expander("Relevant historical state"):st.code(compact_state_json(inc["relevant_machine_state"]),language="json")

with feedback_tab:
    st.subheader("Human Feedback");st.caption("Read-only local feedback records. Useful ratings are not treated as confirmed diagnoses.")
    f1,f2,f3=st.columns(3)
    mode_filter=f1.selectbox("Assistant mode",["All","Manual RAG","Context-Aware RAG"],key="feedback_mode")
    rating_filter=f2.selectbox("Usefulness",["All","Useful","Not useful"],key="feedback_rating")
    validation_filter=f3.selectbox("Validation",["All","Validated","Not validated"],key="feedback_validation")
    mode_value={"Manual RAG":MANUAL_MODE,"Context-Aware RAG":CONTEXT_MODE}.get(mode_filter)
    rating_value={"Useful":"useful","Not useful":"not_useful"}.get(rating_filter)
    validation_value={"Validated":True,"Not validated":False}.get(validation_filter)
    feedback_rows=feedback_store().list_feedback(mode_value,rating_value,validation_value)
    st.caption(f"{len(feedback_rows)} feedback record{'s' if len(feedback_rows)!=1 else ''} · Stored locally")
    if not feedback_rows:st.info("No feedback matches these filters.")
    for item in feedback_rows:
        status="Validated" if item["validation_status"] else "Not validated"
        label="Useful" if item["rating"]=="useful" else "Not useful"
        with st.expander(f"{item['timestamp'][:19]} · {item['assistant_mode'].title()} · {label} · {status}"):
            st.markdown(f"**Question**  \n{item['operator_question']}\n\n**Reason**  \n{item['feedback_reason'] or 'Not provided'}\n\n**Comment**  \n{item['comment'] or 'Not provided'}")
