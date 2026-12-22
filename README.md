# FPrime-TLR

[![Dataset release](https://img.shields.io/github/v/release/liangyuchen0014/FPrime-TLR?label=dataset)](https://github.com/liangyuchen0014/FPrime-TLR/releases/tag/1.0.0)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Validation](https://img.shields.io/badge/validation-passed-brightgreen.svg)](scripts/verify_dataset.py)

FPrime-TLR is a multi-granularity requirements traceability dataset for open-source aerospace flight software. It links requirements to FPP design elements, production C++ functions, and implementation files, with source-bound evidence for every confirmed link.

[中文 README](README.zh-CN.md) · [Release v1.0.0](https://github.com/liangyuchen0014/FPrime-TLR/releases/tag/1.0.0) · [Citation](CITATION.cff)

## Overview

FPrime-TLR is built from 20 selected components in NASA F´ v4.4.2 at commit f22ce8f2f2943e641d454e9daa7f129e6c878d32. It is an independent research dataset and does not imply NASA, JPL, or Caltech endorsement.

To our knowledge, FPrime-TLR is the first publicly released dataset focused on multi-granularity requirements traceability for open-source aerospace flight software. This description refers to the combination of aerospace flight-software requirements, FPP design declarations, production C++ implementations, and auditable cross-layer evidence in one release.

The release uses the term reference traceability links for audited reference annotations. The links provide a reproducible benchmark reference and do not claim that every interpretation of a requirement is uniquely determined.

## Dataset at a glance

| Metric | Value |
|---|---:|
| Flight-software components | 20 |
| Requirements | 138 |
| FPP design elements | 547 |
| Eligible design elements | 413 |
| Evaluation C++ files | 32 |
| Total selected snapshot files | 105 |
| Non-trivial C++ functions | 344 |
| C++ NCLOC | 6,286 |
| Requirement–function links | 858 |
| Requirement–file links | 163 |
| Direct requirement–design links | 156 |
| Multi-function requirements | 113 |
| Cross-file requirements | 22 |
| Same-component candidate pairs | 5,506 |

## Supported tasks

- Requirement-to-function traceability link recovery.
- Requirement-to-file retrieval through the exact projection of function links.
- Direct requirement-to-FPP-design link recovery.
- Joint function-and-design analysis on requirements covered by both layers.
- Lexical, semantic, graph-based, retrieval-augmented, and agent-based TLR studies.
- Evidence-grounded explanations, multi-function implementations, and coverage-boundary analysis.

Function truth distinguishes primary_entry and core_helper roles. Design truth contains direct links; support design evidence remains in the evidence records and is not projected into the direct-design table.

## Download

The Git repository contains documentation, deterministic extraction tools, the public verifier, annotation rules, and protocol templates. The dataset files and selected source snapshot are distributed through the Release archive.

Download [FPrime-TLR-1.0.0.zip](https://github.com/liangyuchen0014/FPrime-TLR/releases/download/1.0.0/FPrime-TLR-1.0.0.zip) and its [SHA-256 file](https://github.com/liangyuchen0014/FPrime-TLR/releases/download/1.0.0/FPrime-TLR-1.0.0.zip.sha256).

The archive contains:

    FPrime-TLR-1.0.0/
    ├── data/
    ├── code_files/
    ├── ground_truth/
    ├── evidence/
    ├── third_party/fprime/
    ├── metadata.json
    ├── manifest.json
    └── SHA256SUMS

## Verify a download

The public verifier uses only the Python standard library and accepts any dataset directory supplied with --dataset-dir:

    python3 scripts/verify_dataset.py --dataset-dir /path/to/FPrime-TLR-1.0.0

It checks dataset identity, entity counts and IDs, CSV schemas, evidence coverage and uniqueness, component boundaries, source paths and line ranges, source excerpts and hashes, graph endpoints, evaluation-scope rows, direct-link projections, English explanatory fields, and the release manifest.

A successful run prints a JSON object containing status passed and the verified counts. The same command has been run against the staging directory and a fresh extraction of the v1.0.0 ZIP.

## Quick start

Load requirements, function links, and the evaluation scope with the Python standard library:

    import csv
    import json
    from pathlib import Path

    root = Path("FPrime-TLR-1.0.0")
    with (root / "data/requirements.jsonl").open(encoding="utf-8") as stream:
        requirements = [json.loads(line) for line in stream if line.strip()]
    with (root / "ground_truth/gt_req2func.csv").open(newline="", encoding="utf-8") as stream:
        function_links = list(csv.DictReader(stream))
    with (root / "ground_truth/evaluation_scope.csv").open(newline="", encoding="utf-8") as stream:
        scope = list(csv.DictReader(stream))
    function_queries = {row["req_id"] for row in scope if row["function_evaluable"] == "True"}
    selected_links = [row for row in function_links if row["req_id"] in function_queries]
    print(len(requirements), len(function_links), len(selected_links))

Use evaluation_scope.csv before training, tuning, or evaluation. Keep ground_truth and evidence outside a retrieval or prediction system's inputs to prevent label leakage.

## Repository and release layout

- data/requirements.jsonl contains normalized requirement records, source-document locations, raw and masked text, verification methods, and condition flags.
- data/design_fpp.jsonl contains FPP design elements with component, source file, declaration line, kind, name, signature, documentation, and inheritance metadata.
- data/code_functions.jsonl contains non-trivial production C++ functions with source bounds, calls, callers, member accesses, and FPP bindings.
- code_files/ contains the selected production snapshot, including C++, headers, FPP/FPPI declarations, and two inherited interface declarations.
- ground_truth/gt_req2func.csv contains confirmed requirement-to-function links and function roles.
- ground_truth/gt_req2file.csv is the exact projection of confirmed function links to implementation files.
- ground_truth/gt_req2design.csv contains direct requirement-to-design links only.
- ground_truth/evaluation_scope.csv records layer evaluability, positive counts, empty layers, and documented exclusions.
- evidence/evidence.jsonl contains one complete evidence object per requirement.
- metadata.json records source provenance, selection protocol, aggregate counts, evaluation scope, and license references.
- manifest.json and SHA256SUMS bind Release contents to SHA-256 digests.

Read docs/DATA_SCHEMA.md for field definitions, projections, evidence semantics, and leakage controls.

## Annotation methodology

The dataset combines deterministic static extraction with multi-agent semantic review.

1. A deterministic audit selects the 20-component scope and records the source lock.
2. Static extraction identifies requirements, FPP declarations, production functions, source bounds, structural relations, and unit-test clues.
3. Two independent review agents examine each component requirement against the same component-scoped candidate pool.
4. An adjudicator resolves disagreements using the frozen requirement, source evidence, and rule identifiers.
5. An independent audit checks every candidate pair in accepted batch snapshots.
6. A final adjudicator issues the last semantic decision for each batch; sealed records receive no later semantic appeal.
7. Human review supervises the rule set and accepts completed batches.
8. Targeted amendments are created only for confirmed defects; original accepted snapshots remain immutable.

The public repository includes the complete consolidated rules, rule history, protocol templates, and output schema. Prompt files are internal protocol templates, not standalone annotation programs. Raw model packets, routing logs, and intermediate exchanges remain outside the public release.

Initial same-component agent agreement was Cohen's kappa 0.8913 for function votes over 2,474 candidate pairs and 0.9132 for binary direct-design votes over 3,020 candidate pairs. These figures measure initial review-agent agreement, not annotation accuracy or human inter-rater reliability.

Every confirmed function has an English reason and a concrete local failure consequence. Every direct design link is separated from support evidence. The final rules apply a burden of proof: insufficient evidence is excluded from the confirmed link set.

## Cross-file example

Requirement SVC-FRAME-ACCUMULATOR-002 states: “Svc::FrameAccumulator shall detect once the accumulated buffers form a full frame and emit said frame.” Its final record spans three implementation files:

    Requirement: SVC-FRAME-ACCUMULATOR-002
        ├── FPP design (direct)
        │   └── dataOut
        └── implementation functions
            ├── FrameAccumulator.cpp
            │   ├── configure
            │   ├── dataIn_handler
            │   ├── processBuffer
            │   └── processRing
            ├── FrameDetector/CcsdsTcFrameDetector.cpp
            │   └── CcsdsTcFrameDetector::detect
            └── FrameDetector/FprimeFrameDetector.cpp
                └── FprimeFrameDetector::detect

This example shows the three core properties of the dataset: requirements, design, and code are linked together; one requirement can require multiple functions; and the implementation can cross file boundaries. dataIn and bufferAllocate remain support evidence, while dataOut is the direct design link.

## Evaluation protocol

The layer-specific evaluation sets are defined by ground_truth/evaluation_scope.csv:

| Layer | Evaluated requirements | Positive links |
|---|---:|---:|
| Requirement to function | 130 | 858 |
| Requirement to file | 130 | 163 |
| Requirement to direct design | 90 | 156 |
| Joint function and direct design | 89 | — |

All 138 requirements remain in the archive. Seven requirements have no positive link in either primary layer. One function layer and four design layers have documented exclusions; these records are coverage boundaries rather than ordinary all-negative examples.

The released candidate pool contains 2,486 same-component function candidates and 3,020 eligible design candidates. Cross-component implementations were not treated as confirmed negatives. Full-repository experiments must state how they handle unjudged cross-component pairs.

Report micro and macro Precision, Recall, F1, F2, AP/MAP, MRR, and Recall@K. Report function, file, and direct-design layers separately and state whether raw_text or masked_text was used.

## Reproducibility

A consumer can reproduce integrity checks from the archive and rerun deterministic extraction and quality checks against a clean checkout of the pinned F´ commit. Semantic annotation orchestration and raw model runs are not required to consume or verify the release and remain outside the public repository.

The release is self-contained for dataset use: it includes the selected source snapshot, normalized inputs, truth tables, evidence, metadata, upstream notices, and checksums. Build scripts are provided for researchers who want to inspect deterministic extraction.

## Limitations

- The dataset covers 20 selected F´ components rather than the complete F´ repository.
- The candidate pool is component-scoped; cross-component implementations remain unjudged unless explicitly documented as cross_scope.
- Reference links are audited annotations and do not establish one uniquely correct decomposition for every requirement.
- Agreement statistics describe initial agent agreement and should not be reported as human annotation reliability or model accuracy.
- Seven requirements have no positive link in either primary layer, and layer exclusions are documented in evidence and evaluation_scope.csv.
- The selected source snapshot does not reproduce the entire upstream repository build environment.
- The release is a benchmark reference and does not claim NASA, JPL, or Caltech endorsement.

## Citation

Cite the exact dataset release used in your experiment:

    Liang, Yuchen. FPrime-TLR: A Multi-Granularity Traceability Link Recovery Dataset for Flight Software. Version 1.0.0, 2026.

See CITATION.cff. A DOI can be added after archival deposition. For the source framework, cite NASA F´ v4.4.2 using the upstream reference listed in CITATION.cff.

## License and attribution

FPrime-TLR annotations, metadata, documentation, and tools are released under Apache License 2.0. Selected F´ source files retain their upstream copyright headers, LICENSE, and NOTICE. See docs/LICENSING.md, LICENSE, and NOTICE.

## Contributing

Issues and pull requests are welcome for documentation corrections, verifier improvements, reproducibility notes, and clearly sourced annotation discussions. Do not upload proprietary, classified, or export-controlled flight-software material. Preserve upstream attribution and notices when redistributing the source snapshot.

Include the Release version, verifier output, and a minimal reproduction when reporting a data or validation issue.

