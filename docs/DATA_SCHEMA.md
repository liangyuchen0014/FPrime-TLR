# Data schema

## Inputs

- data/requirements.jsonl: one normalized requirement per line. Important fields are req_id, component, raw_text, masked_text, source_doc, verification_method, and has_condition_constraint.
- data/design_fpp.jsonl: one FPP element per line, with design_id, component, source_file, start_line, element_kind, name, signature, is_special_port, and inherited_from.
- data/code_functions.jsonl: one non-trivial production C++ function per line, including source bounds, calls, callers, member accesses, and FPP bindings.
- code_files/: the selected production files plus two inherited interface declarations under Svc/Interfaces/.

## Ground truth

- ground_truth/gt_req2func.csv: req_id,func_id,link_role,subgraph_group_id,evidence_source,confidence.
- ground_truth/gt_req2file.csv: req_id,file_path. This table is the exact projection of the function table.
- ground_truth/gt_req2design.csv: req_id,design_id,evidence_source,confidence. It contains direct design links only.
- ground_truth/evaluation_scope.csv: layer-specific evaluability, positive counts, and documented empty or excluded layers.

Function roles are primary_entry and core_helper. Design evidence may be direct or support; support evidence is not projected into the primary design table.

## Evidence

evidence/evidence.jsonl has one object per requirement. It stores clause decomposition, confirmed function and design evidence, source excerpts, line ranges, SHA-256 values, graph edges, unit-test observations, near misses, and layer_exclusions. Every positive function includes a plain-English reason and failure_consequence.

## Source paths

Paths are relative to code_files/. source_doc values retain the original F Prime documentation path even though SDD documents are not included in the selected source snapshot. The source version is fixed by metadata.json and the upstream commit recorded in third_party/fprime/.
