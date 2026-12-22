# O2–O6 Release Audit

This matrix records the implementation status of the public-release plan.

| Phase | Requirement | Evidence | Status |
|---|---|---|---|
| O2 | Independent public repository with docs, deterministic build tools, verifier, rules, and protocol templates | Repository root and scripts/, docs/, annotation/ | Complete |
| O2 | Semantic annotation orchestration excluded | No stage2_multiagent workflow or raw packets in the public repository | Complete |
| O3 | Versioned dataset archive with source, inputs, truth, evidence, metadata, notices, and checksums | GitHub Release ZIP and sidecar match the local final archive and pass clean-directory verification | Complete |
| O4 | English and Chinese public documentation | README.md, README.zh-CN.md, docs/DATA_SCHEMA.md, docs/EVALUATION.md, docs/CONSTRUCTION.md, docs/LICENSING.md | Complete |
| O4 | Canonical rules and revision history | docs/annotation/rules.md, docs/annotation/rule_history.md, historical snapshots | Complete |
| O5 | Independent clean-directory verification | scripts/verify_dataset.py passes staging, a fresh local ZIP extraction, and a fresh remote ZIP extraction | Complete |
| O5 | Source excerpts, hashes, projection, evaluation scope, and manifest checks | Public verifier and unit tests | Complete |
| O6 | GitHub repository published | main branch at https://github.com/liangyuchen0014/FPrime-TLR | Complete |
| O6 | GitHub Release published | Assets are synchronized; the 1.0.0 tag still points to an older source tree than main | Pending tag/source synchronization |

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
  (also recorded in FPrime-TLR-1.0.0.zip.sha256). The remote ZIP is byte-identical
  to the local archive, and its sidecar content is byte-identical to the local sidecar.

The remote main head is 653ef947f490616d38795d691eb126362c8f73aa, while the
1.0.0 tag still resolves to 652780f017f97a4403432c741e188af8aab3e32f. The tag
tree predates the canonical rules, review schema, verifier hardening, and current
bilingual documentation. The attached dataset asset is valid; O6 becomes fully
complete after the release tag and repository source tree are made consistent.

