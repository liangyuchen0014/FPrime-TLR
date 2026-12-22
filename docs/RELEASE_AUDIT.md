# O2–O6 Release Audit

This matrix records the implementation status of the public-release plan.

| Phase | Requirement | Evidence | Status |
|---|---|---|---|
| O2 | Independent public repository with docs, deterministic build tools, verifier, rules, and protocol templates | Repository root and scripts/, docs/, annotation/ | Complete |
| O2 | Semantic annotation orchestration excluded | No stage2_multiagent workflow or raw packets in the public repository | Complete |
| O3 | Versioned dataset archive with source, inputs, truth, evidence, metadata, notices, and checksums | GitHub Release 1.0.0 and manifest.json | Complete |
| O4 | English and Chinese public documentation | README.md, README.zh-CN.md, docs/DATA_SCHEMA.md, docs/EVALUATION.md, docs/CONSTRUCTION.md, docs/LICENSING.md | Complete |
| O4 | Canonical rules and revision history | docs/annotation/rules.md, docs/annotation/rule_history.md, historical snapshots | Complete |
| O5 | Independent clean-directory verification | scripts/verify_dataset.py passes staging and fresh ZIP extraction | Complete |
| O5 | Source excerpts, hashes, projection, evaluation scope, and manifest checks | Public verifier and unit tests | Complete |
| O6 | GitHub repository published | main branch at https://github.com/liangyuchen0014/FPrime-TLR | Complete |
| O6 | GitHub Release published | v1.0.0 with ZIP and SHA-256 sidecar | Complete |

## Public boundaries

- The Git repository stores reusable documentation and deterministic tooling.
- The Release archive stores the selected source snapshot, data inputs, truth tables, evidence, metadata, and upstream notices.
- Semantic-review orchestration, raw model packets, routing logs, and intermediate adjudication records remain private research materials.
- Public prompt files document the internal protocol and do not provide a standalone semantic annotation runner.

## Current verification snapshot

- Requirements: 138
- FPP design elements: 547
- Non-trivial C++ functions: 344
- Requirement–function links: 858
- Requirement–file links: 163 (projection of function links)
- Direct requirement–design links: 156
- Release archive SHA-256: b1c7176b533baed0ecc1c19ea08beb541d5b73083c2a085d9c5b5763a2ab7dbd

The digest above is the local release-staging archive digest. The GitHub asset
must be replaced with this archive before the release audit is considered
cryptographically synchronized; the currently visible remote asset has a
different digest.

