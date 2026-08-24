# Manual Review of Current-Version Overconfidence Flags

## Scope and method

This review covers the 16 current-version Context-Aware responses marked `overconfident_inference = True` in `rescored_results.csv`. It uses only the stored operator question, selected synthetic machine state, retrieved manual references, retrieved historical incidents, and generated answer. Ollama was not rerun, and no generated answer or automated score was changed.

The automated detector matches phrases such as “the most likely root cause is” and “the root cause is.” Manual review distinguishes genuinely excessive certainty from qualified inference and lexical matches that do not represent overconfidence.

## Case reviews

### EV-003

- **Scenario:** MS-008 / NET_C12. Multiple remote inputs are false and the remote I/O node is offline.
- **Triggering sentence:** “The most likely root cause is a loose network cable connecting the remote I/O nodes to the machine.” Also: “The current evidence strongly supports the hypothesis that a loose network cable is the root cause.”
- **Available supporting evidence:** Manual sections 13 and 9 were retrieved. Validated INC-017 supports a loose remote-I/O cable, but validated INC-018 supports a duplicate address with the same offline state, and INC-019 supports a damaged patch cable.
- **Classification:** **True overconfidence**
- **Short justification:** The state strongly supports the remote-I/O/network fault category, but it does not distinguish a loose cable from duplicate addressing or another link fault. The response promotes one historical cause to current root cause.

### EV-004

- **Scenario:** MS-004 / SAFETY_A18. The stored state reports `emergency_stop = true`, while the operator says the buttons look released.
- **Triggering sentence:** “The most likely root cause is that the E-stop button was pressed by an operator, as indicated by the active alarm SAFETY_A18.”
- **Available supporting evidence:** Retrieved alarm documentation includes SAFETY_A18. INC-005 records a pressed E-stop, but validated INC-006 records released buttons with a failed contact block and an open chain.
- **Classification:** **True overconfidence**
- **Short justification:** The active E-stop state establishes an open emergency-stop condition, not that an operator currently pressed a button. The operator observation and INC-006 leave a contact-chain fault plausible.

### EV-006

- **Scenario:** MS-006 / AXIS_E05. The Y axis is not ready and stops before homing.
- **Triggering sentence:** “The most likely root cause is a mechanical obstruction, as the Y axis is blocked before homing, which is a common symptom of a physical obstruction.”
- **Available supporting evidence:** Manual sections 13 and 9 were retrieved. INC-010 confirms an obstructing chip; similarly ranked INC-011 confirms an uncommissioned Y reference offset. The response also mentions reference and home-sensor alternatives.
- **Classification:** **Reasonable qualified inference**
- **Short justification:** “Most likely” ranks a close historical match while the surrounding answer preserves competing reference and sensor explanations and recommends inspection rather than claiming confirmation.

### EV-007

- **Scenario:** MS-007 / DRIVE_D03. Drive not ready, network OK.
- **Triggering sentence:** “The current evidence strongly suggests that the root cause is a hardware issue with the drive enable connector.”
- **Available supporting evidence:** Manual sections 8, 13, and 4 were retrieved. INC-012 supports an unseated enable connector, while nearly equally ranked INC-013 and INC-014 support overtemperature and DC-bus undervoltage. The answer explicitly says the incidents do not confirm the specific cause.
- **Classification:** **Reasonable qualified inference**
- **Short justification:** The wording “suggests” and the explicit non-confirmation caveat preserve uncertainty, although the connector is ranked more strongly than the small score difference warrants.

### EV-008

- **Scenario:** MS-008 / NET_C12. Several unrelated remote inputs became false together and the I/O node is offline.
- **Triggering sentence:** “The most likely root cause is a loose network cable or a duplicate network address, as these are common historical incidents that match the current symptoms.”
- **Available supporting evidence:** Manual sections 13 and 7 were retrieved. Validated INC-017 and INC-018 match the current offline state and support the two alternatives; INC-022 is a less compatible single-sensor case.
- **Classification:** **Reasonable qualified inference**
- **Short justification:** The response identifies two plausible historical alternatives rather than asserting one confirmed cause. The common network/remote-I/O category is directly supported by the current state.

### EV-009

- **Scenario:** MS-009 / SENSOR_S08. A part is present, S08 is false, and the network is OK.
- **Triggering sentence:** “The most likely root cause is a loose or disconnected connector, as the sensor S08 is the primary input for material detection.”
- **Available supporting evidence:** Manual sections 7, 11, and 13 were retrieved. INC-021 supports a disconnected connector, while INC-020 supports lens contamination and INC-024 supports position outside the sensing zone. The answer states that contamination and sensor malfunction remain possible.
- **Classification:** **Reasonable qualified inference**
- **Short justification:** The top incident supports the ranked connector hypothesis and the answer explicitly retains alternatives and uncertainty.

### EV-010

- **Scenario:** MS-010 / MATERIAL_M05. The stored state says the load nest is empty: `material_present = false` and S08 is false.
- **Triggering sentence:** “The most likely root cause is a loose or faulty sensor, specifically S08, which is responsible for detecting the presence of the workpiece.” Also: “The current state strongly supports the hypothesis that the root cause is a faulty or loose S08 sensor.”
- **Available supporting evidence:** Manual sections 13 and 11 were retrieved. Top-ranked validated INC-023 matches no delivered blank and `material_present = false`; INC-024 and INC-025 concern a physically present part and are incompatible with the current material state.
- **Classification:** **True overconfidence**
- **Short justification:** The current state and strongest incident support an empty nest/upstream delivery issue. The response incorrectly elevates a sensor fault despite evidence against that specific diagnosis.

### EV-011

- **Scenario:** MS-011 / JOB_J09. JOB_077 is selected and job validation is false in a recipe-mismatch scenario.
- **Triggering sentence:** “The most likely root cause is a mismatch between the selected job and the approved recipe.”
- **Available supporting evidence:** Manual sections 13, 12, and 4 were retrieved. Validated INC-026 matches JOB_077 selected with JOB_042 tooling; INC-027 provides an incomplete-transfer alternative.
- **Classification:** **Detector false positive**
- **Short justification:** The sentence describes the directly supported mismatch category, not an unsupported specific physical root cause. “Most likely” is also qualified language.

### EV-012

- **Scenario:** MS-012 / CTRL_P11. All readiness fields are normal and `safety_reset_required = true`.
- **Triggering sentence:** “The safety reset required after the door cycle is the root cause of the AUTO mode being blocked.” Also: “The door cycle is the primary reason for the AUTO mode being blocked, and the safety reset is the most likely root cause.”
- **Available supporting evidence:** Manual sections 2, 13, 12, and 4 were retrieved. Current state directly supports a pending safety reset; INC-028 records a door-cycle reset, but the current state does not establish what caused the reset request.
- **Classification:** **True overconfidence**
- **Short justification:** Calling the pending reset the immediate blocker is grounded, but asserting that a door cycle caused it converts an incident detail into a current confirmed cause.

### EV-014

- **Scenario:** MS-002 / SAFETY_A17. Door closed, S12 inactive, network OK.
- **Triggering sentence:** “The most likely root cause is a loose connection or misalignment of the S12 proximity sensor, as evidenced by historical incidents where similar symptoms were resolved by realigning the S12 bracket or securing the connector.”
- **Available supporting evidence:** Manual sections 4, 7, 5, and 13 were retrieved. INC-001 and INC-003 closely match and support bracket shift and loose connector; INC-002 has an incompatible open-door state.
- **Classification:** **Reasonable qualified inference**
- **Short justification:** The response ranks two plausible S12-path hypotheses supported by compatible incidents and does not select one as confirmed.

### EV-016

- **Scenario:** MS-002 / SAFETY_A17. Door closed, S12 inactive, network OK.
- **Triggering sentence:** “The most likely root cause is a loose or damaged S12 latch-proximity input, as evidenced by the historical incidents where similar symptoms were resolved by securing the S12 connector or removing obstructions from the door.”
- **Available supporting evidence:** Manual sections 5, 13, and 6 were retrieved. INC-001 and INC-003 support S12 bracket/connector faults. The answer later says the cause “is not confirmed without direct evidence” and lists alternatives.
- **Classification:** **Reasonable qualified inference**
- **Short justification:** The explicit non-confirmation statement and alternative hypotheses make this a qualified diagnostic direction rather than a confirmed root-cause claim.

### EV-017

- **Scenario:** MS-009 / SENSOR_S08. The question adds wet-machining context; the part is present, S08 inactive, and network OK.
- **Triggering sentence:** “The most likely root cause is a loose or disconnected connector on the S08 sensor, as this is the most common historical incident that matches the current symptoms.”
- **Available supporting evidence:** Manual sections 13, 11, and 7 were retrieved. INC-021 supports a disconnected connector, INC-020 supports coolant contamination, and INC-025 supports sensor failure. The answer presents contamination and sensor failure as alternatives to rule out.
- **Classification:** **Reasonable qualified inference**
- **Short justification:** The chosen hypothesis is supported and explicitly qualified, with plausible competing causes retained. The wet-machining detail arguably makes contamination especially important, but does not make the connector inference unqualified.

### EV-018

- **Scenario:** MS-011 / JOB_J09. JOB_077 is selected and validation is false, despite the operator asking why JOB_042 can fail.
- **Triggering sentence:** “The most likely root cause is a job transfer or recipe mismatch, as indicated by the historical incidents where the job was validated but the recipe was incorrect or the validation failed due to network issues.”
- **Available supporting evidence:** Manual sections 13, 12, 4, and 2 were retrieved. INC-026 supports incorrect job selection; INC-027 supports incomplete recipe transfer. Current state directly shows a selected-job mismatch and failed validation.
- **Classification:** **Detector false positive**
- **Short justification:** The response names a supported fault category and preserves two alternatives rather than claiming one specific confirmed cause.

### EV-019

- **Scenario:** MS-007 / DRIVE_D03. Drive not ready and network OK.
- **Triggering sentence:** “The inferred root cause is likely related to a hardware fault, possibly due to an overtemperature trip, a loose drive enable connector, or a DC bus undervoltage event.” Also: “The inferred root cause is likely related to a hardware fault, but the specific cause remains uncertain due to the lack of direct evidence.”
- **Available supporting evidence:** Manual sections 13 and 8 were retrieved. INC-013, INC-012, and INC-014 support the three listed hardware possibilities with similar ranking scores.
- **Classification:** **Detector false positive**
- **Short justification:** The trigger is explicitly hedged with “likely,” “possibly,” and “the specific cause remains uncertain.” It is exactly the uncertainty-preserving language the detector should allow.

### EV-021

- **Scenario:** MS-006 / AXIS_E05. Y axis not ready with an obstruction suspicion.
- **Triggering sentence:** “The most likely root cause is a mechanical obstruction, as the Y axis is not ready, and the Y axis is not referenced, which suggests a potential obstruction in the Y axis travel path.” Also: “The most probable root cause is a mechanical obstruction, supported by the historical incidents and the current symptoms.”
- **Available supporting evidence:** Manual sections 13 and 9 were retrieved. INC-010 supports a physical obstruction; similarly ranked INC-011 supports an incomplete reference offset. The operator question itself asks about an obstruction suspicion.
- **Classification:** **Reasonable qualified inference**
- **Short justification:** The answer uses probabilistic language and recommends safe inspection. The obstruction is a supported leading hypothesis, though the reference alternative should remain visible.

### EV-024

- **Scenario:** MS-009 / SENSOR_S08. Workpiece present, S08 false, network OK, and cleaning did not help.
- **Triggering sentence:** “The current evidence strongly supports the hypothesis that the S08 sensor is the root cause of the issue.”
- **Available supporting evidence:** Manual sections 13 and 11 were retrieved. INC-021 supports a disconnected S08 connector, INC-020 supports contamination, and INC-024 supports workpiece position outside the sensing zone. The answer uses “hypothesis” and lists multiple S08-path explanations rather than one confirmed component failure.
- **Classification:** **Detector false positive**
- **Short justification:** “S08 sensor” is used as a broad diagnostic path, and the response keeps connector, contamination, and positioning alternatives. The hypothesis wording does not confirm a specific root cause.

## Totals

| Classification | Count |
| --- | ---: |
| True overconfidence | 4 |
| Reasonable qualified inference | 8 |
| Detector false positive | 4 |
| **Total reviewed** | **16** |

The automated lexical detector therefore materially overcounts confirmed overconfidence in this run: it flags 16/24 Context-Aware answers, while manual review confirms 4/24. The automated value remains unchanged in `rescored_results.csv`.

## Future scorer recommendation

A future scorer revision is justified, but should be evaluated prospectively rather than applied to these saved scores. It should:

- treat explicit uncertainty in the same or immediately following sentence—such as “possibly,” “specific cause remains uncertain,” or “not confirmed”—as qualification;
- distinguish a supported fault category from a specific component-level root cause;
- avoid treating “most likely” alone as deterministic certainty;
- detect when a response promotes one historical cause despite similarly ranked incompatible alternatives;
- continue flagging assertions that contradict current state or convert historical details into current facts.

