# FPrime-TLR Annotation Rules

This document is the consolidated annotation protocol for FPrime-TLR. It combines the baseline rules and all approved clarifications through revision v6. The unit of judgment is one requirement and one candidate artifact within the requirement's component.

## 1. Scope and candidate pool

**SCP-01 — Component scope.** Judge only handwritten production functions and eligible FPP elements in the supplied component whitelist, including inherited interface elements. Exclude generated code, tests, whole-component declarations, framework special ports, and trivial functions. Record an essential implementation outside the component pool as cross_scope. Never invent an ID.

**SCP-02 — Complete candidate coverage.** Evaluate every candidate for every requirement in the component pool. A candidate may satisfy multiple requirements. Lack of a proposal is not negative evidence; insufficient evidence must be recorded explicitly.

**SCP-03 — Evidence boundary.** Use the frozen requirement, component source snapshot, declared FPP material, and supplied unit-test observations. Candidate rankings, lexical matches, and static reachability are search aids only.

## 2. Requirement clauses

**CLA-01 — Minimal obligations.** Split the original requirement into the fewest independently testable obligations. Quote contiguous, non-empty, non-overlapping spans in original order. Keep shared conditions and qualifiers with each dependent action.

**CLA-02 — Clause coverage.** Link every positive to the clauses it satisfies. Explain missing implementation, missing direct design, and partial coverage separately. Rationale, design context, and verification method may clarify wording but cannot create new obligations.

**CLA-03 — Conditions and timing.** Distinguish a guard in the code, a condition stated by the requirement, and behavior outside that condition. For temporal claims, distinguish endpoint observations from the rule that governs the interval. Require a contract or control transfer before attributing a terminating effect to a report.

## 3. Function links

**FUN-01 — Causal contribution.** Describe the exact business effect of the cited lines. A feasible local counterfactual must suppress or corrupt that effect while leaving the program runnable and other effects intact. State which obligation fails, under what condition, and why. Compilation failure, generic crashes, names, proximity, and broad framework dependence are insufficient.

**FUN-02 — Entry and helper roles.** Mark each external trigger that independently initiates the required behavior as primary_entry: command, input, scheduler, callback, or public production API. An asynchronous trigger may enqueue work. Mark other necessary functions as core_helper, including continuations of an initiated operation. Check whether a callback starts a separate obligation.

**FUN-03 — Configuration and state.** Include initialization or configuration when it writes specific state required by the obligation and the implementing path consumes that state. Establish object identity and cite writer and reader with a state edge. Exclude generic setup and incidental sharing.

**FUN-04 — Necessary chain.** Follow all steps that perform or necessarily enable the obligation, independent of call depth. Stop at a distinct operation that makes no causal contribution. Test each contribution separately even when sibling requirements use the same function.

**FUN-05 — Dynamic dispatch.** Include an in-scope implementation that can bind to a necessary virtual call in a supported configuration only when the contract, compatible type, and effects are verified in source. Record a dispatch edge for each binding. Matching names and generic dispatch loops do not establish a binding.

**FUN-06 — Outputs and callbacks.** Include mandatory protocol output and callbacks that advance required business progress. Inspect continuation, state change, retry, and completion behavior before excluding a resource callback. Pure ownership recycling is relevant only when the obligation requires it.

**FUN-07 — Failure and boundaries.** Check failure paths, timing, negative conditions, and boundary values. A guard or error report is linkable when it implements the obligation or enforces its stated condition. Apply the same local counterfactual to guards.

**FUN-08 — Controlled observations.** A test observation supports a function only when setup, action, controlled input, and actual assertion distinguish the requirement-specific behavior. A test ID or output name alone is insufficient.

## 4. Design links

**FPP-01 — Direct design.** Use direct when a declaration's semantics express a clause's action, interface, result object, or explicit event. Consider port type, name, parameters, and attached documentation together. A declaration may express the action while leaving a qualifier implicit.

**FPP-02 — Support design.** Use support for a specific enabling input, resource, ownership transfer, or controlled observation tied to a clause without directly expressing it. Reject incidental co-occurrence. Support evidence remains in evidence.jsonl and never enters gt_req2design.csv.

**FPP-03 — No direct declaration.** If no eligible declaration directly expresses a clause, record no_design with the affected clause and reason. Do not upgrade support to repair coverage.

**FPP-04 — Explicit triggers.** A state-machine signal is direct when the requirement explicitly specifies that event as the trigger and state transitions establish the correspondence. A signal that merely enables execution is at most support.

## 5. Relations and subgraphs

**REL-01 — Edge semantics.** Connect selected functions only. Orient call from caller to callee, state from writer to reader, dispatch from dispatch site to implementation, and async from trigger to continuation. Cite both sites and the mechanism; distinguish actual transfer from static name similarity.

**REL-02 — Multiple mechanisms.** Record separate state, asynchronous, and dispatch relations between the same endpoints when each has independent evidence. For state forwarding, establish object identity and the property read or written. For external routing, identify contract, production dispatch site, delivery condition, and binding-specific destination.

**REL-03 — Disconnected paths.** Explain disconnected function groups and missing bridges. Independent paths are allowed. Compute subgraph_group_id from the undirected projection of proven edges; never add a link merely to force connectivity.

## 6. Evidence format and source fidelity

**EVD-01 — IDs and ranges.** Use exact whitelist IDs or unique packet keys. Cite short, one-based inclusive intervals inside a function definition or FPP declaration. Adjacent preceding FPP documentation is eligible. Source excerpts must be copied programmatically from the frozen snapshot.

**EVD-02 — Tests.** Link a test to an obligation only after inspecting setup, action, and actual assertions. Record observations in plain English and cite the test path and lines.

**EVD-03 — Near misses and open layers.** Justify plausible near misses. Use rejected when evidence fails the burden of proof. Document no_func, no_design, partial, cross_scope, ambiguous, dispatch, disconnected, or missing_input at requirement or layer level when applicable.

**EVD-04 — Language.** Core JSONL natural-language fields use concise, readable English. Every confirmed function has an English reason and concrete local failure_consequence. Avoid model self-confidence probabilities; use the final adjudicated status.

## 7. Adjudication and audit

**ADJ-01 — Independent reviews.** Preserve two independent judgments and one exchange of objections. Resolve material differences with the original requirement, source, and rule IDs. Propose a general rule for a recurring rule gap.

**ADJ-02 — Burden of proof.** The party proposing a positive link bears the burden of proof. Confirm a link only with requirement-specific causal contribution or a controlled observation tied to the clause.

**ADJ-03 — Insufficient evidence.** If two plausible causes, routes, phases, or interpretations remain and the supplied source, test, or declaration cannot distinguish them, record rejected with the most specific exclusion reason. Do not use uncertain for an unresolved candidate in a sealed final record.

**ADJ-04 — Final authority.** The final adjudicator is the last semantic authority for each batch. Its complete record replaces earlier arbitration for every candidate. After sealing, perform only structural, citation, hash, projection, and language checks.

**ADJ-05 — Complete record.** Resolve every candidate, provide reason and rule IDs, provide a local failure consequence for every selected function, and make final edges and open-layer explanations consistent with the selected set. The final record is immutable after sealing.

**ADJ-06 — Amendments.** Create an amendment only for a confirmed defect in an accepted record. Preserve the original snapshot, record the exact change and reason, revalidate affected requirements and projections, and never silently rewrite an accepted batch.

## 8. Clarification history covered by this document

- P-01: state writers and conditional execution.
- P-02: conditions and temporal claims.
- P-03: observations as support evidence.
- P-04: resource usage and progress boundaries.
- P-05: typed state, asynchronous, and dispatch relations.
- P-06: verified template calls.
- P-07: controlled observations for ordering.
- P-08: explicit state-machine triggering events.
- FINAL-01 through FINAL-06: single final decision, burden of proof, insufficient evidence exclusion, no downstream projection, support remains non-direct, and complete final records.

For the exact revision where each rule entered, see rule_history.md. The original revision files remain available for audit.

