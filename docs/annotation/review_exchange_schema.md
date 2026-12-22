# Internal Review Exchange Schema

This document describes the compact JSONL exchange format used by the internal
semantic-review workflow. It is not the schema of the released dataset. The
released evidence format is documented in \`docs/DATA_SCHEMA.md\`.

The exchange format uses short candidate keys expanded by an internal packet
index. It may contain \`uncertain\` entries and Chinese working notes. Final
released evidence uses full IDs, readable English explanations, and the sealed
decisions required by \`docs/annotation/rules.md\`.

## Record shape

Write UTF-8 JSONL with one object per requirement. The importer used the
following fields:

- \`req_id\`: original requirement identifier.
- \`clauses\`: ordered exact requirement spans, assigned IDs C1, C2, and so on.
- \`functions\`: candidate key, role, clause IDs, source ranges, reason, failure
  consequence, and rule IDs.
- \`designs\`: candidate key, direct/support role, clause IDs, source ranges,
  reason, and rule IDs.
- \`edges\`: source key, destination key, edge kind, source range, destination
  range, and basis.
- \`rejected\`: candidate keys grouped by exclusion reason.
- \`uncertain\`: undecidable candidate keys in working notes.
- \`near_misses\`: plausible excluded candidates with source ranges and reasons.
- \`open\`: layer gaps such as \`no_func\`, \`no_design\`, \`partial\`, or
  \`cross_scope\`.
- \`ut\`: test paths, ranges, and observed assertions.
- \`layer_exclusions\`: written reasons for a requirement, function layer, or
  design layer exclusion.

The internal format references packet files such as \`index.json\` and
\`check.py\`; those files are not part of the public repository. Use this file
for protocol transparency only. Use \`docs/DATA_SCHEMA.md\` to parse the
published Release.
