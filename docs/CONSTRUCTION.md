# Construction and reproducibility

## Source lock

The dataset is derived from NASA F Prime v4.4.2, commit f22ce8f2f2943e641d454e9daa7f129e6c878d32. The source is public and Apache-2.0 licensed.

## Deterministic stages

1. Stage 0 audits the selected F Prime components and records the quality gate.
2. Stage 1 parses requirements, FPP declarations, C++ functions, call relations, member accesses, and unit-test clues without model calls.
3. The released evidence and truth tables are checked independently with scripts/verify_dataset.py.

Run the build scripts against a clean checkout of the locked upstream source. Use a dataset output directory outside the repository so extraction cannot overwrite release files.

## Semantic annotation disclosure

The final evidence was produced through independent review, peer comparison, adjudication, candidate auditing, targeted amendments, and human batch acceptance. Public rules and prompt templates describe the protocol. Raw model packets, routing logs, and intermediate adjudications remain in the internal research archive and are intentionally excluded from the public repository and release package.

The files under annotation/prompts/ are protocol templates for documenting the review method. They refer to internal packet files such as exchange.json and targets.json and are not standalone execution entry points. The released dataset can be consumed and verified without those internal packets or semantic-review orchestration code.
