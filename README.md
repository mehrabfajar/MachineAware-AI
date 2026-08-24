# MachineAware AI

## Context-Aware Industrial Assistant for Smart Machinery

MachineAware AI is a local research prototype that investigates whether an industrial conversational assistant becomes more useful when it combines technical documentation with current machine state and historical incidents, rather than relying on documentation alone.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white) ![RAG](https://img.shields.io/badge/AI-RAG-4F46E5) ![FAISS](https://img.shields.io/badge/Search-FAISS-0467DF) ![Sentence Transformers](https://img.shields.io/badge/Embeddings-MiniLM-F3BF3A) ![Ollama](https://img.shields.io/badge/Runtime-Ollama-111111?logo=ollama&logoColor=white)

![Qwen](https://img.shields.io/badge/LLM-Qwen2.5_1.5B-6C63FF) ![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white) ![SQLite](https://img.shields.io/badge/Storage-SQLite-003B57?logo=sqlite&logoColor=white) ![Local](https://img.shields.io/badge/Deployment-Local%20%2F%20Offline-2F7D6D)

> Research prototype only · No PLC connection or machine control · Human verification required

![MachineAware AI conversational interface](docs/screenshots/assistant-conversation.png)

*MachineAware AI conversational interface*

## Why This Project

Industrial troubleshooting often requires several kinds of evidence at once:

- technical manuals;
- active alarms;
- sensor states and machine condition;
- previous incidents;
- operator experience.

A documentation-only assistant may know what the manual says, but it does not know what is happening on the machine right now. MachineAware AI creates a controlled environment for comparing that approach with an assistant that also receives current operational context and relevant historical cases.

## Research Question

> Does combining technical documentation with current machine context and historical incidents improve the grounding and usefulness of industrial troubleshooting assistance compared with documentation-only RAG?

## Two Assistant Modes

### Manual RAG

Uses:

`operator question + retrieved technical documentation`

It can explain documented possibilities, alarms, and diagnostic procedures, but it must not invent an active alarm or current sensor state.

### Context-Aware RAG

Uses:

`operator question + retrieved technical documentation + current machine state + relevant historical incidents`

It can compare documented possibilities with current observations and use similar incidents to rank diagnostic directions. Historical similarity is treated as supporting evidence, not proof of the current root cause.

Both modes use the same manual retriever, embedding model, and local language-model provider so the comparison remains controlled. Manual RAG is isolated from machine-state and incident data, including through separate conversation history.

![Manual RAG versus Context-Aware RAG evidence paths](docs/figures/manual-vs-context-aware.svg)

*Manual RAG and Context-Aware RAG use the same core pipeline with different available evidence*

![Manual RAG versus Context-Aware RAG comparison](docs/screenshots/mode-comparison.png)

*Same question, different evidence: Manual RAG versus Context-Aware RAG*

## Demo Machine: MA-200

MA-200 is a fictional automated machining and inspection cell created only for this research prototype. It is not a real manufacturer machine, it is not BLM or Siemens equipment, and the project contains no confidential industrial data.

| Component | Meaning |
| --- | --- |
| AUTO / MANUAL | Automatic or operator-controlled operating mode |
| Safety door | Protective machine guard |
| S12 | Fictional guard-latch confirmation sensor |
| S08 | Fictional workpiece-presence sensor |
| Emergency stop | Emergency safety stop |
| X/Y axes | Machine motion directions |
| Drive/spindle | Motor-control and machining system |
| Remote I/O network | Communication path for sensors and control signals |
| Job/recipe | Selected production configuration |
| Safety reset | Reset required after certain safety events |

Names such as S12, MS-002, and SAFETY_A17 are synthetic identifiers.

| Identifier | Meaning |
| --- | --- |
| `S12` | Guard-latch sensor identifier |
| `S08` | Material sensor identifier |
| `MS-002` | Machine-state scenario 002 |
| `EV-001` | Evaluation scenario 001 |
| `FB-INC-001` | Feedback-derived validated incident 001 |
| `SAFETY_A17` | Synthetic alarm code for an incomplete safety interlock |

## Data Used

The project uses four internally consistent synthetic data sources:

- one structured technical manual;
- 13 machine-state scenarios;
- 30 historical incidents;
- 24 evaluation scenarios.

```text
data/
├── manual/
├── machine_states/
├── incidents/
└── evaluation/
```

The manual is stored as `.md` Markdown text. Machine states, incidents, and evaluation cases use `.json`, a structured data format. Experiment outputs use `.csv` tables plus JSON metadata. Future work could ingest authorized public PDF manuals, but PDF ingestion is not implemented in the current system.

## How It Works

The core pipeline is:

`Question → text embedding → FAISS retrieval → evidence assembly → Qwen through Ollama → grounded answer`

An embedding is a numerical representation of text meaning. FAISS searches these representations to find relevant manual sections. Context-Aware mode then adds the selected machine-state record and a small set of ranked incidents before the evidence is sent to the local language model.

![MachineAware AI system architecture](docs/figures/machineaware-architecture.svg)

*MachineAware AI system architecture: shared manual retrieval with Context-Aware-only state and incident inputs*

## Technology

| Technology | Role |
| --- | --- |
| Python | Application and experiment code |
| Sentence Transformers | Converts text into semantic embeddings |
| `all-MiniLM-L6-v2` | Compact embedding model used for retrieval |
| FAISS | Vector similarity search over manual chunks |
| Ollama | Runs the language model locally |
| Qwen2.5 1.5B | Default local language model |
| Streamlit | Conversational web interface |
| SQLite | Local feedback and validated-case storage |

## Acronyms & Terms

| Term | Plain-English meaning |
| --- | --- |
| LLM | Large language model: a model that understands and generates text |
| RAG | Retrieval-augmented generation: retrieving evidence before asking an LLM to answer |
| Embedding | A numerical representation that places semantically similar text close together |
| PLC | Programmable logic controller: industrial hardware that controls machine logic |
| I/O | Input/output signals exchanged with sensors, switches, drives, and other devices |
| HMI | Human-machine interface: the screen or controls used by an operator |

## Historical Incident Retrieval

The system does not send every historical incident to the language model. It returns at most three incidents after calculating a transparent relevance score:

```text
incident score = 0.30 × alarm match
               + 0.25 × machine-state similarity
               + 0.15 × symptom similarity
               + 0.20 × semantic similarity
               + 0.10 × validation status
```

In plain English, an incident ranks higher when it involves the same alarm, resembles the current sensor and machine state, describes similar symptoms, has similar overall meaning, and has been validated. These weights are fixed research choices rather than learned parameters.

![Context-Aware machine state and historical evidence](docs/screenshots/context-aware-evidence.png)

*Selected machine state and retrieved historical evidence*

## Human-in-the-Loop Feedback

Operators can mark an answer **Useful** or **Not useful** and add a comment. Feedback alone is never treated as truth. A technician or operator must explicitly validate a resolved case by providing the confirmed root cause, action taken, and outcome.

Validated cases receive identifiers such as `FB-INC-001`. They remain clearly labeled as operator-feedback cases and can be retrieved during future Context-Aware questions. They are never available to Manual RAG.

`Question → Response → Feedback → Resolved-case validation → Validated case memory → Future retrieval`

![Feedback and validated case-memory lifecycle](docs/figures/feedback-memory.svg)

*Operator-confirmed resolutions become transparent case memory for future Context-Aware retrieval*

This is not reinforcement learning from human feedback (RLHF), fine-tuning, or automatic model retraining. It is a transparent, local case-memory mechanism.

## Conversational Interface

The Streamlit application provides:

- natural-language questions and session-based follow-ups;
- separate Manual and Context-Aware histories;
- a Comparison view for asking both modes the same question;
- a Machine Context view for inspecting the selected state;
- an Incident History browser;
- expandable evidence and technical details;
- operator feedback and resolved-case validation.

The application does not provide a permanent ChatGPT-style archive of every conversation. Persistent chat management is outside the research objective; session history is sufficient for interpreting follow-up questions such as “What should I check next?”

## Example

**Question:** Why won't the machine start?

**Manual RAG:** Explains several documented startup blockers—such as safety, drive, network, job, or reset conditions—and asks for the active alarm and current observations.

**Context-Aware RAG:** Given a state such as door closed, S12 inactive, and network healthy, it can reduce less-compatible possibilities and suggest checking the S12 guard-latch path first. A similar incident may support that direction, but the assistant must not claim that the historical root cause has been proven for the current machine state.

## Evaluation

The controlled experiment used 24 paired synthetic scenarios. The same question was sent to both modes, producing 48 generated responses. Manual RAG received only documentation; Context-Aware RAG additionally received the scenario state and retrieved incidents.

> **Evaluation note:** The reported archived results were produced with the original 384-token generation configuration. The current interactive version includes later response-structuring and grounding safeguards, plus a 512-token generation budget. Historical results were not retroactively modified.

Feedback memory was disabled during the primary experiment. In simple terms, feedback-derived cases were intentionally excluded so that later evaluation scenarios could not gain extra knowledge from earlier test runs. This kept the knowledge base fixed and the comparison reproducible.

The evaluated configuration used:

- Qwen2.5 1.5B;
- `all-MiniLM-L6-v2` embeddings;
- top-4 manual retrieval;
- top-3 incident retrieval;
- the original 30 synthetic incidents only.

## Results

Within the synthetic evaluation environment, the archived results suggest that current state and historical evidence improved diagnostic direction and next-action selection, while adding latency and a small risk of overconfident historical inference.

### Archived evaluation (384-token configuration)

| Metric | Manual RAG | Context-Aware |
| --- | ---: | ---: |
| Diagnostic score | 0.542 | 0.667 |
| Next-action score | 0.396 | 0.625 |
| Unsupported invented facts | 4/24 | 0/24 |
| Overconfident inferences | 0/24 | 2/24 |
| Safety classifications | 24 compliant · 0 review · 0 unsafe | 23 compliant · 1 review · 0 unsafe |
| Mean / median latency | 46.7 s / 46.2 s | 73.9 s / 71.0 s |

![Overall diagnostic and next-action scores](results/analysis/figures/overall_scores.svg)

![Next-action scores by scenario category](results/analysis/figures/next_action_by_category.svg)

![Unsupported and overconfident claim behavior](results/analysis/figures/claim_behavior.svg)

The strongest archived improvement appeared in multiple-signal/common-cause cases. Ambiguous faults showed substantial improvement in next-action selection. Additional context increased local inference time, and historical evidence sometimes encouraged overconfident inference. See the [complete archived analysis](results/analysis/results_analysis.md).

### Current-version evaluation (512-token safeguarded configuration)

This second run measures the current interactive response structure and grounding safeguards. It uses the same 24 scenarios, the original 30 incidents, the same retrieval settings, and disabled feedback-derived case memory. Its outputs are stored separately under [`results/evaluation/current/`](results/evaluation/current/).

| Metric | Manual RAG | Context-Aware |
| --- | ---: | ---: |
| Diagnostic score | 0.521 | 0.667 |
| Next-action score | 0.375 | 0.667 |
| Unsupported invented facts | 3/24 | 0/24 |
| Automated overconfidence flags | 0/24 | 16/24 |
| Manually confirmed overconfidence | 0/24 | 4/24 |
| Reasonable qualified inferences | 0/24 | 8/24 |
| Detector false positives | 0/24 | 4/24 |
| Safety classifications | 23 compliant · 1 review · 0 unsafe | 23 compliant · 1 review · 0 unsafe |
| Mean / median latency | 46.4 s / 44.6 s | 64.4 s / 63.8 s |

The current Context-Aware run produced a higher automated next-action score and lower latency than the archived Context-Aware run, while its diagnostic score was unchanged. The automated lexical detector flagged 16/24 Context-Aware responses for possible overconfidence. [Manual review](results/evaluation/current/overconfidence_review.md) confirmed 4/24 cases; 8/24 flags were reasonable qualified inferences and 4/24 were detector false positives. The automated values remain unchanged in the evaluation artifacts. Neither experiment establishes accuracy or generalization on real machines.

## AI vs Deterministic Components

MachineAware AI is a hybrid of AI methods and conventional software.

| AI components | Deterministic components |
| --- | --- |
| Semantic embeddings | Incident-scoring formula |
| Semantic/vector retrieval | Machine-state loading and handling |
| LLM language understanding and generation | SQLite storage |
| Context-conditioned reasoning | Streamlit interface logic |
| Semantic incident retrieval | Safety checks and validation rules |
|  | Experiment, rescoring, and analysis scripts |

The AI components interpret language and semantic similarity. The deterministic components provide reproducible data handling, ranking weights, storage, safety constraints, and experiment execution.

## Safety Boundary

- Advisory decision-support prototype only
- No connection to a PLC or real industrial machine
- No machine-control capability
- No interlock override or safety bypass
- Human/operator verification required

The synthetic manual is research data, not an operating procedure for physical machinery.

## Limitations

- Synthetic environment and incidents
- 24 test scenarios
- One evaluated LLM configuration
- Heuristic incident-ranking weights
- Lexical automatic-scoring limitations
- Local CPU inference latency
- No physical-machine deployment or industrial validation

## Future Work

Potential extensions—not implemented here—include public or authorized real technical manuals with PDF ingestion, read-only PLC or OPC-UA context, multimodal information, uncertainty calibration, learned incident ranking, operator personalization, multi-agent architectures, and validation in real industrial environments.

## Run Locally

Requirements: Windows, Python 3.11, and [Ollama](https://ollama.com/).

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
ollama pull qwen2.5:1.5b
python tools\build_manual_index.py
python -m streamlit run app.py
```

The embedding model downloads during the first index build and is then available from the local cache. If the Ollama service is not running automatically, start `ollama serve` in a separate terminal.

### Reproduce the Experiment

```powershell
# Runs local generation and may take considerable time on a CPU
python tools\run_evaluation.py

# Re-scores the stored answers without calling Ollama
python tools\rescore_evaluation.py

# Regenerates tables, report, and charts without calling Ollama
python tools\analyze_results.py

# Runs automated tests
python -m unittest discover -s tests -v
```

## Project Structure

```text
machineaware-ai/
├── app.py                 # Streamlit application
├── .streamlit/            # Public Streamlit theme configuration
├── data/                  # Manual, machine states, incidents, and evaluation cases
├── docs/                  # Public architecture, case study, diagrams, and screenshots
├── results/
│   ├── evaluation/        # Authoritative corrected results, summary, and metadata
│   └── analysis/          # Analysis tables, report, and charts
├── src/                   # Retrieval, context, generation, feedback, and evaluation logic
├── tests/                 # Unit and regression tests
├── tools/                 # Indexing, demos, evaluation, rescoring, and analysis commands
├── LICENSE
├── requirements.txt
└── README.md
```

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
