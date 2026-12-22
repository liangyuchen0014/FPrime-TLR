# FPrime-TLR annotation rules v3

Initial protocol for independent component review. The unit of judgment is one requirement and one candidate within its component. Apply the same rules to both formats of evidence and both review directions.

## Scope and clauses

- **SCP-01** Use only the supplied component whitelist. Handwritten production functions and eligible FPP elements, including inherited interface elements, are targets. Generated code, tests, declarations of whole components and framework special ports are outside the pool. Record essential work outside the pool as `cross_scope`. Never invent a missing ID.
- **SCP-02** Evaluate every candidate for every requirement. A function or design may satisfy multiple requirements. Record insufficient evidence explicitly. Lack of a proposal alone supplies no negative evidence.
- **CLA-01** Split the original requirement into the fewest independently testable obligations. Quote contiguous, nonempty, non-overlapping spans in original order. Keep shared conditions and qualifiers in scope for each dependent action. Rationale, design context and verification method may clarify wording but cannot create obligations.
- **CLA-02** Link each positive to its relevant clauses. Explain missing implementation, missing direct design and partial coverage separately, including constraints left implicit by a declaration. Distinguish a known absence from unresolved interpretation.

## Production functions

- **FUN-01** Describe the exact business effect of the cited lines. In a feasible scenario, suppress or corrupt only this effect while keeping the program runnable and the other effects intact. State which obligation would fail, how, and under which conditions. Compilation failure, generic crashes and broad dependency on a framework are insufficient.
- **FUN-02** Select as `primary_entry` each external trigger that independently initiates the required behavior, including a command, input, scheduler or public production API. An asynchronous trigger can enqueue work. Check every applicable entry and its operating conditions. Use `core_helper` for other necessary functions, including continuations of an already initiated operation. Check whether a callback starts an independent obligation.
- **FUN-03** Include configuration or initialization when it writes specific state necessary to the obligation and the implementing path consumes that state. Establish object identity and cite the writer and reader with a `state` edge. Exclude generic setup and incidental sharing.
- **FUN-04** Follow the chain to all steps that perform or necessarily enable this obligation, independent of depth. Stop at a distinct operation that makes no causal contribution to this obligation. Test each contribution separately even if a sibling requirement covers another part of the same function. File proximity, names, reachability and shared members alone are insufficient.
- **FUN-05** Include each in-scope implementation that can actually bind to a necessary virtual call in a supported component configuration. Establish the contract, compatible type and effects in code. Record a `dispatch` edge for each. The reference covers the component's configurations. Flag speculative bindings.
- **FUN-06** Include mandatory protocol output and callbacks that advance required business progress. Inspect continuation, state change, retry and completion behavior before excluding a resource callback. Pure ownership recycling is relevant only when required by an obligation.
- **FUN-07** Check failure paths, timing, negative conditions and boundary values. An error report or guard merits a link when it implements the obligation or enforces its stated condition. Apply the same local counterfactual to guards.

## Design and relations

- **FPP-01** Use `direct` when the declaration's semantics express a clause's action, interface or result object. Use the port type, name, parameters and attached documentation together. A command, event or telemetry channel can be direct when the obligation requires that interface or report. A declaration can express the action while leaving a qualifier implicit.
- **FPP-02** Use `support` for a specific enabling input, resource, ownership transfer or observation tied to the clause without directly expressing it. Reject incidental co-occurrence. Only direct designs enter the primary design table.
- **FPP-03** If no eligible declaration directly expresses a clause, report `no_design` with a reason. Do not upgrade support to satisfy coverage.
- **REL-01** Connect selected functions only. Orient `call` from caller to callee, `state` from writer to reader, `dispatch` from dispatch site to implementation and `async` from trigger to continuation. Cite both sites and the mechanism. Distinguish actual transfer from a static name match.
- **REL-02** Explain disconnected paths and missing bridges. Independent paths are allowed. Group IDs are computed from the undirected projection of proven edges. Never add a link to force connectivity.

## Evidence and adjudication

- **EVD-01** Use exact whitelist IDs or their unique package keys. Cite short, one-based inclusive source intervals inside the definition or FPP declaration. Adjacent preceding FPP documentation is eligible. Quote source programmatically from the frozen snapshot.
- **EVD-02** A test ID links a test to an obligation. Inspect the setup, action and actual assertions before citing its observation. Treat lexical similarity, candidate ranks and static edges as search hints. Production source is required for positive implementation links.
- **EVD-03** Justify plausible near misses. Use `uncertain` when evidence cannot resolve a candidate. For an unjudgeable layer or requirement, state the affected scope and reason. `no_design` can coexist with confirmed function links.
- **ADJ-01** Preserve both independent judgments and one simultaneous exchange of objections. Resolve every material difference using the original requirement, source and applicable rule IDs. For gaps, give a case ruling and propose a general rule when likely to recur. Only approved changes become effective.
- **ADJ-02** Check common findings for conflicting evidence. Any proposed reversal of consensus or newly discovered link requires independent verification. Use `confirmed` for sufficiently evidenced, verified positives, `weak` for substantive residual ambiguity and `unknown` for insufficient evidence. Only confirmed positives enter primary tables. Evidence grades describe the adjudicated record.
- **ADJ-03** Record requirement and layer exclusions with reasons. An unresolved case needs a final disposition or documented exclusion before release. Report initial agent agreement separately from adjudicated outcomes and human approvals.
