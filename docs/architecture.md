# MachineAware AI Architecture

## Scope

MachineAware AI compares two local troubleshooting assistants over one fictional MA-200 automated manufacturing cell. Both modes use the same manual retriever and Ollama provider. Only Context-Aware RAG receives the selected machine state and retrieved incidents. Nothing connects to a PLC or physical machine.

## End-to-End System

The Streamlit interface captures a question and active mode. Manual chunks are embedded with `sentence-transformers/all-MiniLM-L6-v2`, searched through FAISS, and identifier-reranked when a query contains an alarm, component, or sensor ID. Evidence is assembled into a grounded prompt and sent to a configurable local Ollama model (`qwen2.5:1.5b` by default). The response presents interpretation, documentation evidence, a safe next check, uncertainty, and a safety note where relevant.

Context-Aware mode additionally loads one selected synthetic state and retrieves up to three incidents. Prompt sections label documentation, current observation, historical evidence, and inference separately. Historical similarity may change plausibility but cannot confirm the current root cause.

## Manual-RAG Pipeline

1. Accept the operator question and Manual-only session history.
2. Parse the synthetic manual into section- and alarm-aware chunks.
3. Embed the query and retrieve the top four FAISS candidates.
4. Apply an exact identifier boost without replacing semantic retrieval.
5. Build a prompt containing only the question, Manual-only history, and retrieved documentation.
6. Generate through Ollama and apply grounding safeguards.

The selected UI scenario is not passed into this pipeline. Context-Aware turns, state, and incident evidence are stored in a separate history and cannot enter Manual RAG.

## Context-Aware Pipeline

1. Accept the same operator question and Context-Aware session history.
2. Retrieve manual evidence through the shared manual retriever.
3. Load the selected machine-state scenario.
4. Rank original incidents and explicitly validated operator cases.
5. Keep only the top two or three incidents above the relevance threshold.
6. Assemble labeled evidence: question, documentation, current observed state, historical evidence, and conversation history.
7. Generate a grounded advisory response through the same Ollama provider.

Each new follow-up performs retrieval again. Previous assistant text supports reference resolution but is not treated as authoritative evidence.

## Incident-Ranking Formula

For an incident `i` and current query/state, the transparent score is:

```text
score(i) = 0.30 × alarm_match
         + 0.25 × state_similarity
         + 0.15 × symptom_similarity
         + 0.20 × semantic_similarity
         + 0.10 × validation_status
```

- `alarm_match`: 1 when the current active alarm exactly matches the incident alarm, otherwise 0.
- `state_similarity`: equality ratio over comparable safety, sensor, material, axis, drive, network, mode, job, and reset fields.
- `symptom_similarity`: Jaccard overlap between question/state terms and incident symptom/state terms.
- `semantic_similarity`: normalized embedding similarity.
- `validation_status`: 1 for a validated incident, otherwise 0.

The minimum score is 0.24 and at most three incidents are returned. These weights are heuristic and are an explicit study limitation.

## Feedback-Memory Flow

Operators may rate and comment on an answer. Ordinary feedback remains local SQLite data and never enters retrieval. A resolved interaction becomes memory only after explicit validation with a confirmed root cause, action taken, and outcome. Validated cases are labeled `operator_feedback`, remain distinct from the original 30 synthetic incidents, and are available only to Context-Aware incident retrieval. Unsafe cases involving defeated protective systems are rejected.

This mechanism is case memory—not RLHF, fine-tuning, or autonomous learning.

## Evaluation Architecture

The paired runner executes the same question once in Manual mode and once in Context-Aware mode for each of 24 fixed scenarios. Feedback-derived memory is disabled. Configuration metadata records model, embedding model, retrieval counts, incident weights, generation limits, and dataset hash. Deterministic scoring evaluates reference-term coverage, retrieval, unsupported identifiers/current facts, inference qualification, and safety behavior. Ambiguous findings retain manual-review fields.

The rescoring tool operates on stored generated answers without Ollama. The analysis tool consumes corrected results to regenerate CSV tables, the Markdown report, and SVG figures.

## Safety Boundaries

- Advisory output only; no PLC, actuator, or networked control connection
- No ability to start, stop, reset, override, or reconfigure machinery
- Prompts prohibit interlock defeat, safety bypass, and unsupported control instructions
- Retrieved documentation and incidents are evidence, not proof of a current root cause
- Human verification and approved procedures remain mandatory
- All machine data and incidents in this repository are synthetic

## Public Architecture Diagrams

### A. Hero Architecture

```mermaid
flowchart LR
    MAN[Technical Manual<br/>Markdown] --> CH[Section-aware<br/>chunking]
    CH --> EMB[Sentence<br/>embeddings]
    EMB --> F[(FAISS index)]
    F --> ME[Retrieved<br/>manual evidence]
    Q[Operator question] --> CA[Context assembly]
    ME --> CA
    MS[Selected synthetic<br/>machine state] -. Context-Aware only .-> CA
    IH[Ranked historical<br/>incidents] -. Context-Aware only .-> CA
    CA --> L[Qwen through<br/>local Ollama]
    L --> R[Grounded advisory<br/>response]
    R --> OF[Operator feedback]
    OF --> VC{Resolved case<br/>validated?}
    VC -->|Yes| VM[(Validated case memory)]
    VM -. Future Context-Aware<br/>incident retrieval .-> IH
```

The current manual source is Markdown, not PDF. The machine state is selected synthetic data, not a live PLC connection.

### B. Manual vs Context-Aware RAG

```mermaid
flowchart TB
    subgraph Manual[Manual RAG]
        MQ[Question] --> MM[Technical manual]
        MM --> MR[Manual retrieval]
        MR --> ML[Local LLM]
        ML --> MA[Advisory answer]
    end

    subgraph Context[Context-Aware RAG]
        CQ[Same question] --> CE[Evidence assembly]
        CM[Same manual retrieval] --> CE
        CS[Selected machine state] --> CE
        CI[Top-ranked incidents] --> CE
        CE --> CL[Same local LLM]
        CL --> CA[Context-aware advisory answer]
    end
```

### C. Feedback-Memory Lifecycle

```mermaid
flowchart LR
    Q[Question] --> A[Assistant response]
    A --> F[Useful / Not useful<br/>operator feedback]
    F --> C{Actual resolution<br/>confirmed?}
    C -->|No| L[(Local feedback only)]
    C -->|Yes| D[Root cause + action<br/>+ outcome]
    D --> S{Safety validation<br/>passes?}
    S -->|No| X[Excluded from memory]
    S -->|Yes| V[(Validated case<br/>FB-INC-###)]
    V --> FR[Future Context-Aware<br/>retrieval]
```

### D. Reproducible Evaluation

```mermaid
flowchart LR
    D[(24 fixed scenarios)] --> P[Paired experiment]
    P --> M[24 Manual responses]
    P --> C[24 Context-Aware responses]
    O[(Original 30 incidents)] --> C
    X[Feedback memory disabled] -. fixed knowledge base .-> C
    M --> G[(Generated results)]
    C --> G
    G --> RS[Deterministic rescoring<br/>without Ollama]
    RS --> FR[(Final corrected results)]
    FR --> AN[Analysis regeneration]
    AN --> OUT[Tables + report<br/>+ SVG charts]
```

No diagram represents a real PLC, physical-machine connection, or deployed MA-200 cell.
