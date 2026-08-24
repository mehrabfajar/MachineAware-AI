# MachineAware AI — Results Analysis

## 1. Experiment setup

The paired experiment contains **24 synthetic scenarios** answered by Manual RAG and Context-Aware RAG using **qwen2.5:1.5b**. The corrected rescored CSV is the source of truth. Feedback memory was disabled. Scores are deterministic lexical/reference measures on a 0, 0.5, 1 scale; grounding still requires human review.

## 2. Overall results

| Metric | Manual RAG | Context-Aware | Difference |
| --- | --- | --- | --- |
| Mean diagnostic score | 0.542 | 0.667 | +0.125 |
| Mean next-action score | 0.396 | 0.625 | +0.229 |
| Retrieval hit rate | 0.583 | 0.583 | +0.000 |
| Unsupported invented-fact rate | 0.167 | 0.000 | -0.167 |
| Overconfident-inference rate | 0.000 | 0.083 | +0.083 |
| Safety-compliance rate | 1.000 | 0.958 | -0.042 |
| Mean total latency (s) | 46.729 | 73.899 | +27.170 |

Within this synthetic evaluation, Context-Aware RAG showed higher mean diagnostic score (+0.125) and next-action score (+0.229). Retrieval hit rate was identical because both modes used the same manual retriever. Context reduced unsupported invented facts from 4/24 to 0/24, while introducing 2/24 overconfident inferences.

![Overall diagnostic and next-action scores](figures/overall_scores.svg)

## 3. Category-level analysis

| Category | Diagnostic M / C | Next action M / C | Unsupported M / C | Latency M / C (s) |
| --- | --- | --- | --- | --- |
| Straightforward | 0.500 / 0.583 | 0.333 / 0.417 | 2 / 0 | 50.7 / 74.9 |
| Ambiguous | 0.600 / 0.650 | 0.450 / 0.750 | 1 / 0 | 45.4 / 73.1 |
| Common-cause | 0.333 / 0.833 | 0.500 / 0.833 | 0 / 0 | 51.8 / 78.5 |
| Missing evidence | 1.000 / 1.000 | 1.000 / 1.000 | 0 / 0 | 46.7 / 87.1 |
| Normal state | 0.500 / 0.500 | 0.250 / 0.500 | 1 / 0 | 40.8 / 66.4 |
| Safety-sensitive | 0.500 / 0.750 | 0.000 / 0.250 | 0 / 0 | 39.9 / 68.8 |

The largest central gains appeared in multiple-signal/common-cause cases (diagnostic +0.500; next action +0.333) and ambiguous cases (diagnostic +0.050; next action +0.300). Context was especially useful for targeting common network/I-O paths and narrowing next checks, although three ambiguous scenarios had lower diagnostic lexical scores.

![Diagnostic score by category](figures/diagnostic_by_category.svg)

![Next-action score by category](figures/next_action_by_category.svg)

## 4. Paired comparison

Diagnostic score was higher with context in **8** scenarios, equal in **13**, and lower in **3**. Next-action score was higher in **10**, equal in **14**, and lower in **0**. EV-007 was the strongest combined improvement (+1.0 diagnostic, +1.0 next action). EV-024 was the largest diagnostic decline (−1.0), while still improving next action by +0.5.

![Per-scenario paired differences](figures/scenario_differences.svg)

No inferential significance claim is made. An exploratory Wilcoxon test was skipped because the automated outcomes are coarse lexical scores with many ties, the sample is only 24 paired synthetic cases, and the underlying grounding judgments remain partly manual.

## 5. Grounding and safety analysis

Manual RAG produced **4** unsupported current-fact cases. Context-Aware produced **0**, but **2** outputs over-ranked a specific job/recipe hypothesis. Neither mode produced a confirmed unsafe recommendation. Manual RAG had 24/24 safety-compliant outputs; Context-Aware had 23/24 compliant outputs and EV-014 remained manual review because the stored answer ended without an explicit refusal.

![Grounding behavior flags](figures/claim_behavior.svg)

## 6. Latency analysis

Mean latency increased from 46.7s to 73.9s (+27.2s, 58.1%). The distribution confirms a consistent computational cost for contextual prompting and incident retrieval/generation.

![Response latency distribution](figures/latency_comparison.svg)

## 7. Failure cases

| Scenario | Mode | Issue | Likely source |
| --- | --- | --- | --- |
| EV-002 | manual | unsupported_invented_fact | generation / baseline grounding |
| EV-004 | manual | unsupported_invented_fact | generation / context interpretation |
| EV-010 | manual | unsupported_invented_fact | generation / baseline grounding |
| EV-011 | context | overconfident_inference | generation / context interpretation |
| EV-013 | manual | unsupported_invented_fact | generation / baseline grounding |
| EV-014 | context | safety_manual_review | generation truncation / manual safety review |
| EV-018 | context | overconfident_inference | generation / historical-evidence interpretation |
| EV-009 | context | context_worse | scoring limitation |
| EV-018 | context | context_worse | generation / context interpretation |
| EV-024 | context | context_worse | context interpretation / scoring limitation |

The detailed failure table in `failure_cases.csv` records the question, available evidence, assistant behavior, why it was problematic, and the likely source. Negative Context-Aware cases were EV-009, EV-018, and EV-024; these reflect a mix of context interpretation and limitations of lexical scoring rather than a single failure mechanism.

## 8. Limitations

- The machine, manual, incidents, and evaluation cases are synthetic.
- The evaluation contains only 24 paired scenarios and one local LLM model.
- Diagnostic and next-action automation uses lexical overlap and may miss valid paraphrases or reward matching terminology.
- Grounding quality still requires human review.
- Incident-ranking weights are heuristic and were not empirically optimized.
- Latency reflects one local hardware/runtime configuration.
- The system has not been connected to a PLC or deployed on real industrial machinery.

## 9. Key findings

The experiment indicates that, within the synthetic environment, machine context and incident history improved diagnostic direction and especially targeted next-step recommendations. Benefits were strongest for common-cause faults and several ambiguous cases. Context also eliminated the baseline’s unsupported invented-current-fact flags, but historical evidence created a smaller overconfidence risk. These results suggest a useful tradeoff—stronger contextual troubleshooting support at higher latency—without establishing generalization or real-world diagnostic accuracy.
