# O2–O6 Release Audit

This matrix records the implementation status of the public-release plan.

| Phase | Requirement | Evidence | Status |
|---|---|---|---|
| O2 | Independent public repository with docs, deterministic build tools, verifier, rules, and protocol templates | Repository root and scripts/, docs/, annotation/ | Complete |
| O2 | Semantic annotation orchestration excluded | No stage2_multiagent workflow or raw packets in the public repository | Complete |
| O3 | Versioned dataset archive with source, inputs, truth, evidence, metadata, notices, and checksums | Local archive is complete; the GitHub Release asset is stale | Pending asset synchronization |
| O4 | English and Chinese public documentation | README.md, README.zh-CN.md, docs/DATA_SCHEMA.md, docs/EVALUATION.md, docs/CONSTRUCTION.md, docs/LICENSING.md | Complete |
| O4 | Canonical rules and revision history | docs/annotation/rules.md, docs/annotation/rule_history.md, historical snapshots | Complete |
| O5 | Independent clean-directory verification | scripts/verify_dataset.py passes staging and fresh ZIP extraction | Complete |
| O5 | Source excerpts, hashes, projection, evaluation scope, and manifest checks | Public verifier and unit tests | Complete |
| O6 | GitHub repository published | main branch at https://github.com/liangyuchen0014/FPrime-TLR | Complete |
| O6 | GitHub Release published | v1.0.0 exists, but its assets still need replacement with the current archive | Pending asset synchronization |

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
- Release archive SHA-256: 6a417f229a3b964f6e56a914d0db1629b1a4d2f4bcd16cf18a2cad5be2f3a21b
  (also recorded in FPrime-TLR-1.0.0.zip.sha256).

At the time of this audit, the visible GitHub ZIP asset still has the old
digest 29becded4b758a61de9283086007a399bee3eae590dc07fe45ff3b06dc14e1fc.
After replacing both Release assets, rerun the verifier against a fresh
download and update the O6 row to Complete.

