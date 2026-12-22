# Released Data Schema

This document defines the files in the `FPrime-TLR-1.0.0` Release archive. All JSONL files are UTF-8, one JSON object per line. All CSV files use a header row and comma-separated UTF-8 text. Paths in records are relative to the archive root unless stated otherwise.

## 1. Entity inputs

### `data/requirements.jsonl`

One record per requirement. `req_id` is unique and is the join key used by all truth and evidence files.

| Field | Type | Required | Meaning |
|---|---|---|---|
| `req_id` | string | yes | Normalized unique requirement ID |
| `source_req_id` | string | yes | ID as written in the upstream SDD |
| `component` | string | yes | One of the 20 selected `Svc/...` components |
| `source_doc` | string | yes | Upstream document path; the document itself is not in the source snapshot |
| `raw_text` | string | yes | Original requirement text |
| `masked_text` | string | yes | Text with the component name masked for leakage-controlled experiments |
| `rationale` | string | yes | Upstream rationale, possibly empty |
| `design_context` | string or null | yes | Upstream design context when present |
| `verification_method` | string | yes | Upstream verification method |
| `word_count` | integer | yes | Word count used by the extraction audit |
| `has_condition_constraint` | boolean | yes | Whether the normalized requirement contains a condition or constraint |

### `data/design_fpp.jsonl`

One record per extracted FPP declaration. `design_id` is unique. `source_file` is relative to `code_files/`; `start_line` is one-based and points inside the declaration. `is_special_port` marks declarations excluded from the eligible design candidate pool.

### `data/code_functions.jsonl`

One record per non-trivial production C++ function. `func_id` is unique; `file_path` is relative to `code_files/`; `start_line` and `end_line` are one-based inclusive source bounds. `direct_callees`, `direct_callers`, `member_reads_writes`, and `fpp_bound_design_ids` are structural extraction lists, not truth labels.

## 2. Source snapshot

`code_files/` contains the selected 105-file snapshot: 32 evaluation C++ files, 32 auxiliary headers, 41 FPP/FPPI files, and two inherited interface declarations under `Svc/Interfaces/`. Source excerpts in evidence use paths relative to this directory. `source_doc` paths point to upstream SDD documents that are intentionally not part of the selected snapshot.

## 3. Ground truth tables

### `ground_truth/gt_req2func.csv`

Columns: `req_id`, `func_id`, `link_role`, `subgraph_group_id`, `evidence_source`, `confidence`.

Each row is a confirmed link. `link_role` is `primary_entry` or `core_helper`; `confidence` is `confirmed` in the released table. The exact pair set equals evidence records whose function item has `grade=confirmed`.

### `ground_truth/gt_req2file.csv`

Columns: `req_id`, `file_path`. This table is a deterministic projection of `gt_req2func.csv`: for every confirmed (requirement, function) pair, emit the function's `file_path`, then deduplicate identical pairs. It is not an independently annotated layer.

### `ground_truth/gt_req2design.csv`

Columns: `req_id`, `design_id`, `evidence_source`, `confidence`. It contains only evidence items with `grade=confirmed` and `kind=direct`. `support` design items remain in evidence and are excluded from this table.

### `ground_truth/evaluation_scope.csv`

This is the evaluation gate for layer-specific experiments, not a convenience summary. It has one row for each of the 138 requirements and records:

- `num_functions`, `num_files`, and `num_direct_designs`: confirmed positive counts at each layer;
- `num_support_designs`: support evidence count, excluded from direct truth;
- `function_evaluable`, `file_evaluable`, and `design_evaluable`: whether the layer has a confirmed positive set;
- `function_status` and `design_status`: `covered`, `empty`, or `excluded`;
- `component`: component boundary for the row.

Use only rows whose target layer evaluable flag is `True` for standard positive-link evaluation. Empty and excluded layers have explicit reasons in the corresponding evidence record. Do not silently turn them into ordinary all-negative examples. Published totals are 130 function-evaluable requirements, 130 file-evaluable requirements, and 90 direct-design-evaluable requirements.

## 4. Evidence records

`evidence/evidence.jsonl` contains exactly one object per `req_id`. Main fields are:

| Field | Type | Meaning |
|---|---|---|
| `req_id`, `component` | string | Requirement join key and component boundary |
| `clauses` | array | Ordered objects `{id, quote}` with exact requirement spans |
| `functions` | array | Candidate function evidence and adjudicated grade |
| `designs` | array | Candidate FPP evidence with `direct` or `support` kind |
| `edges` | array | Proven `call`, `state`, `dispatch`, or `async` relations |
| `near_misses` | array | Plausible rejected candidates with source evidence |
| `open` | array | Layer gaps and coverage explanations |
| `unknown` | array | Explicitly unresolved working evidence |
| `ut` | array | Unit-test observations and source ranges |
| `layer_exclusions` | object | Optional layer or requirement exclusion reasons |

### Function evidence item

Required fields are `func_id`, `key`, `grade`, `role`, `cids`, `file`, `lines`, `excerpts`, `sha256`, `reason`, `failure_consequence`, `rule_ids`, and `subgraph_group_id`. A confirmed item has grade `confirmed` and role `primary_entry` or `core_helper`. Its path, intervals, excerpts, and SHA-256 must match `code_files/` exactly.

### Design evidence item

Required fields are `design_id`, `key`, `grade`, `kind`, `cids`, `file`, `lines`, `excerpts`, `sha256`, `reason`, and `rule_ids`. `kind=direct` enters the primary design table; `kind=support` remains evidence only. The declaration line and eligible adjacent documentation must lie within cited intervals.

### Relation item

Each edge has `src`, `dst`, `kind`, `basis`, `src_evidence`, and `dst_evidence`. Endpoint IDs must be confirmed function IDs of the same requirement. Edge directions are caller to callee for `call`, writer to reader for `state`, dispatch site to implementation for `dispatch`, and trigger to continuation for `async`. Both evidence objects carry source path, one-based inclusive ranges, exact excerpts, and source SHA-256.

## 5. Evidence and projection invariants

1. Every requirement has exactly one evidence object.
2. Every confirmed function evidence pair appears exactly once in `gt_req2func.csv`.
3. Every confirmed direct design evidence pair appears exactly once in `gt_req2design.csv`.
4. Every file row is the projection of a confirmed function row.
5. Every relation endpoint is a confirmed function of that requirement.
6. Every cited path is inside `code_files/`, and every excerpt matches its SHA-256 and one-based line intervals.
7. Natural-language explanation fields in released evidence are English.

## 6. Release control files

`metadata.json` records source version, component selection, extraction statistics, evaluation scope, and license references. `manifest.json` lists SHA-256 for every released file except `manifest.json` and `SHA256SUMS` itself. `SHA256SUMS` provides the same file-level hashes in standard checksum format. The public verifier checks both data invariants and the manifest.

For annotation transparency, see `docs/annotation/rules.md`, `docs/annotation/rule_history.md`, and `docs/annotation/review_exchange_schema.md`. The review exchange schema is an internal workflow description and is separate from this released-data schema.

