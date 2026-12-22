# FPrime-TLR annotation rules v5

This document inherits every rule in `annotation_rules_v4.md`. The additions below govern the accepted P6/P7 clarifications and the final review of batch 3 and all later batches.

## **P-06**: verified template calls

When an in-scope component function reaches an external template container, record a `call` relation to an in-scope operator only when the instantiated type, each forwarding step, and the operator expression are all verified in the supplied source. External framework functions remain outside the candidate pool and serve only as cited bridge evidence. A container name, matching method name, or generic library knowledge is insufficient.

## **P-07**: controlled observations for ordering

An output may support an ordering clause only when the evidence fixes the admitted item set and input order, isolates the ordering field or tie-break field, and observes an output that changes the relative order under that controlled change. Counts, duplicate warnings, or membership changes alone establish admission or equality, not ordering.

## Final adjudication

- **FINAL-01 — One final decision.** The final adjudicator is the last semantic authority for the batch. Its complete record replaces earlier arbitration for every candidate. No later semantic appeal is performed.
- **FINAL-02 — Burden of proof.** A positive function or design link requires a requirement-specific causal contribution or a controlled observation tied to the clause. The party proposing the link bears the burden of proof.
- **FINAL-03 — Insufficient evidence means exclusion.** If the source leaves two plausible causes, routes, phases, or interpretations and the supplied test or declaration cannot distinguish them, record `rejected` with the most specific exclusion reason. Do not use `uncertain` for an unresolved candidate link in a final record. Absence of proof is absence of a link.
- **FINAL-04 — No downstream projection.** A shared event, warning, counter, or callback supports a candidate only when its guard, arguments, and causal path distinguish the requirement-specific behavior. A downstream observation cannot by itself prove every upstream function or port on the path.
- **FINAL-05 — Support remains non-direct.** `support` is permitted for a specific enabling input, resource, ownership transfer, or controlled observation. It never repairs a missing `direct` declaration and never enters the direct-design table.
- **FINAL-06 — Complete final record.** The final adjudicator must resolve every candidate, provide a reason and rule IDs, provide a local failure consequence for every selected function, and provide final edges and open-layer explanations consistent with the selected set. The record is immutable after sealing.
