# MachineAware AI

## Context-Aware Industrial Assistant for Smart Machinery

## Overview

MachineAware AI is a local conversational research prototype for industrial troubleshooting. It compares a documentation-only assistant with one that can also consider the machine’s current condition and relevant historical incidents.

The aim was not to automate machinery. It was to test whether better evidence produces more useful, better-grounded advisory answers.

## The Problem

Technical manuals describe alarms, components, and procedures, but troubleshooting rarely happens in isolation. An operator also needs to know what the machine is doing now: Is the safety door closed? Which sensor is inactive? Is the drive ready? Did several signals disappear together? Has a similar event happened before?

A manual-only assistant can retrieve correct documentation and still struggle to choose between several documented causes. That gap motivated the project.

## The Idea

| Manual RAG | Context-Aware RAG |
| --- | --- |
| Question | Same question |
| + retrieved manual sections | + the same retrieved manual sections |
|  | + current machine state |
|  | + top-ranked historical incidents |
| **Broad documented possibilities** | **More targeted, evidence-qualified direction** |

Both modes share the same manual retriever. This makes the comparison about added context rather than a different document-search system.

## What I Built

- A local conversational assistant using Streamlit and Ollama/Qwen
- A synthetic MA-200 machining and inspection environment
- A structured technical manual and metadata-preserving FAISS retrieval
- Thirteen simulated current machine states
- Thirty synthetic historical incidents with validation status
- Transparent incident ranking using alarm, state, symptoms, semantics, and validation
- Mode-isolated follow-up conversation history
- Human feedback and explicit resolved-case validation
- Validated case memory for future Context-Aware retrieval
- A reproducible paired evaluation and offline analysis workflow

## System Architecture

```mermaid
flowchart LR
    Q[Operator question] --> R[Manual retrieval<br/>MiniLM + FAISS]
    R --> E[Evidence assembly]
    S[Current MA-200 state] -. Context-Aware .-> E
    Q --> I[Incident ranking]
    S --> I
    H[(Historical incidents)] --> I
    I -. Context-Aware .-> E
    E --> L[Local Qwen model<br/>through Ollama]
    L --> A[Grounded advisory answer]
    A --> F[Operator feedback]
    F --> V{Resolved case validated?}
    V -->|Yes| M[(Validated case memory)]
    M -. Future Context-Aware search .-> I
```

The application has no PLC connection and cannot control or override a machine.

## Demo Environment

MA-200 is a fictional automated machining and inspection cell built only for this study. It does not represent BLM, Siemens, or another manufacturer, and no confidential industrial data is used.

| State | Example meaning |
| --- | --- |
| Mode | AUTO or MANUAL operation |
| Active alarm | Synthetic alarm such as `SAFETY_A17` |
| Safety door / S12 | Physical guard condition and fictional latch confirmation |
| S08 / material | Workpiece-sensor signal and physical material presence |
| X/Y axes and drive | Motion and machining readiness |
| Network | Remote sensor and control-signal communication |
| Job and safety reset | Production configuration and reset readiness |

## Example Interaction

**Operator question**

> Why won't the machine start?

**Manual RAG**

The assistant presents several documented startup blockers—safety interlocks, emergency stop, axes, drive, network, material, job validation, or reset state—and requests current observations. It does not invent an active fault.

**Context-Aware RAG**

For a scenario where the door is closed, S12 is inactive, and the network is healthy, the assistant can make inspection of the guard-latch path a stronger next step. A validated similar incident can support that direction, but it cannot prove the same physical root cause is present now.

## Human Feedback

An operator can mark a response Useful or Not useful, but a rating is not accepted as diagnostic truth. A resolved case enters memory only after explicit validation with a confirmed root cause, action, and outcome.

`Question → Response → Feedback → Resolved-case validation → Validated case memory → Future retrieval`

Validated cases receive IDs such as `FB-INC-001` and remain distinct from the original incident dataset. This is case-based memory, not RLHF, fine-tuning, or autonomous learning.

## Evaluation

I ran a controlled experiment using 24 synthetic scenarios. Each question was asked once in Manual RAG and once in Context-Aware RAG, producing 48 responses. Feedback-derived memory was disabled so every case used the same fixed knowledge base.

| Metric | Manual RAG | Context-Aware |
| --- | ---: | ---: |
| Diagnostic score | 0.542 | 0.667 |
| Next-action score | 0.396 | 0.625 |
| Unsupported invented facts | 4/24 | 0/24 |
| Overconfident inferences | 0/24 | 2/24 |
| Mean latency | 46.7 s | 73.9 s |

![Overall comparison](../results/analysis/figures/overall_scores.svg)

![Next-action results by category](../results/analysis/figures/next_action_by_category.svg)

## Key Results

- Mean diagnostic score increased from **0.542 to 0.667**.
- Mean next-action score increased from **0.396 to 0.625**.
- The strongest improvement appeared in multiple-signal/common-cause faults.
- Context-Aware responses had **0/24 unsupported invented facts** after corrected scoring.
- Mean local response latency increased from **46.7 to 73.9 seconds**.
- Two Context-Aware responses still made overconfident inferences from historical evidence.

Within this synthetic environment, context improved several troubleshooting measures, but it also introduced clear cost and reasoning trade-offs.

## What I Learned

1. Current machine context can help narrow broad manual possibilities into a more useful diagnostic direction.
2. Context was particularly valuable when selecting the next safe check for ambiguous faults.
3. Historical incidents must be framed as evidence, not proof, because similar cases can encourage overconfidence.
4. Richer prompts and evidence increased local inference latency.
5. Clear separation between observed facts, documentation, history, and hypotheses is essential for a trustworthy interface.

## Tech Stack

`Python` · `Sentence Transformers` · `all-MiniLM-L6-v2` · `FAISS` · `Ollama` · `Qwen2.5 1.5B` · `Streamlit` · `SQLite`

## Limitations

The environment, manual, machine states, and incidents are synthetic. The study uses 24 scenarios and one LLM configuration, with heuristic incident-ranking weights and partly lexical scoring. Local CPU generation is slow, and the system has not been connected to or validated on a physical machine.

## Future Direction

Natural next steps include authorized real technical documentation, PDF ingestion, read-only PLC/OPC-UA context, multimodal evidence, calibrated uncertainty, learned incident ranking, operator personalization, proactive assistance, multi-agent architectures, and evaluation in real industrial workflows.

## Links

- **GitHub:** `[Add repository URL]`
- **Demo video:** `[Add video URL]`
- **Live demo:** Local application; `[add hosted page only if one is created]`
- **Screenshots:** `[Add portfolio image gallery URL or local image paths]`

## Suggested Portfolio Visuals

1. Hero screenshot of the conversational Assistant page
2. Context-Aware answer with machine state and incident evidence expanded
3. Same-question Manual versus Context-Aware comparison
4. Compact architecture diagram
5. Machine Context page showing normal and abnormal states
6. Incident History view with a validated incident
7. Feedback and resolved-case validation workflow
8. Overall and next-action evaluation charts

Use a consistent browser size and theme. Avoid personal file paths, private feedback, or screenshots that imply real PLC connectivity.
