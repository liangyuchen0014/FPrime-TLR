# FPrime-TLR

FPrime-TLR is a multi-granularity requirements traceability dataset for NASA F Prime flight-software components. It links requirements to FPP design elements, production C++ functions, and implementation files, with source-bound evidence for every confirmed link.

[中文说明](README.zh-CN.md) | [Data schema](docs/DATA_SCHEMA.md) | [Evaluation](docs/EVALUATION.md) | [Construction](docs/CONSTRUCTION.md)

## Contents

- 20 F Prime components from release v4.4.2, commit f22ce8f2f2943e641d454e9daa7f129e6c878d32.
- 138 requirements, 547 FPP design elements, 344 non-trivial C++ functions, and 6,286 C++ NCLOC.
- 858 requirement-function links, 163 requirement-file links, and 156 direct requirement-design links.
- English, line-level evidence with clauses, function reasons, local failure consequences, design roles, graph relations, unit-test observations, and layer gaps.

The source snapshot is derived from NASA F Prime. FPrime-TLR is an independent research dataset and does not imply NASA, JPL, or Caltech endorsement.

## Download and verify

The Git repository contains documentation, deterministic build tools, validation tools, rules, and prompt templates. Download the versioned dataset archive from the Releases page:

https://github.com/liangyuchen0014/FPrime-TLR/releases

Verify a downloaded release with:

    python3 scripts/verify_dataset.py --dataset-dir FPrime-TLR-1.0.0

## Quick start

    import csv
    import json
    from pathlib import Path

    root = Path("FPrime-TLR-1.0.0")
    requirements = [json.loads(line) for line in (root / "data/requirements.jsonl").read_text().splitlines()]
    with (root / "ground_truth/gt_req2func.csv").open(newline="") as stream:
        links = list(csv.DictReader(stream))
    print(len(requirements), len(links))

Use ground_truth/evaluation_scope.csv to select requirements with a confirmed positive set at each layer. Do not expose ground_truth or evidence to a retrieval system during prediction.

## Evaluation scope

| Layer | Evaluated requirements | Positive links |
|---|---:|---:|
| Requirement to function | 130 | 858 |
| Requirement to file | 130 | 163 |
| Requirement to direct design | 90 | 156 |
| Joint function and direct design | 89 | — |

All 138 requirements remain in the release. Seven requirements have no positive link in either primary layer; their documented reasons remain in evidence/evidence.jsonl.

## Reproducibility

The public build tools reproduce the deterministic Stage 0 quality audit and Stage 1 extraction from a local F Prime v4.4.2 checkout. Semantic annotation orchestration and raw model runs remain in the authors' internal research archive and are not required to consume the released dataset.

## License and citation

FPrime-TLR is released under Apache License 2.0. The selected F Prime source and inherited declarations retain their original notices. See docs/LICENSING.md and CITATION.cff.

The first public dataset release is 1.0.0. Later corrections will use a new version and checksum manifest.
