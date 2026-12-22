# Review exchange format

Write UTF-8 JSONL, exactly one object per requirement. The packet index maps short keys to immutable IDs. Use keys from index.json. Chinese explanations, original verbatim requirement quotes. The importer expands short keys and intervals into full IDs and nested inclusive ranges. Check with `python3 -B check.py /absolute/path/to/response.jsonl` from this packet.

Required fields and array positions (all items are JSON arrays in the indicated order).

- `req_id` is the original string. `clauses` is an ordered array of exact contiguous strings. Their IDs are C1, C2, etc.
- `functions` contains `[key,"primary_entry" or "core_helper",["C1"],"12-14,17",reason,failure_consequence,["FUN-01"]]`. Cite a feasible business failure for each function.
- `designs` contains `[key,"direct" or "support",["C1"],"12-14",reason,["FPP-01"]]`.
- `edges` contains `[sourceKey,destinationKey,"call" or "state" or "dispatch" or "async","source ranges","destination ranges",basis]`.
- `rejected` is an object grouping all excluded keys by reason code. Example `{"unrelated":["F01","D02"],"generic":["F02"]}`. Allowed codes are unrelated, other_obligation, generic, incidental, observation, recycling, unreachable, no_causal_effect, outside_condition. Every F and D key must occur exactly once across functions, designs, rejected and uncertain.
- `uncertain` maps each undecidable key to a Chinese explanation.
- `near_misses` contains `[rejectedKey,"ranges",Chinese justification]` for plausible alternatives.
- `open` contains `[kind,["C1"],Chinese explanation]`. Allowed kinds are no_func, no_design, partial, cross_scope, uncertain, ambiguous, dispatch, disconnected, missing_input. Cover every clause lacking a function or direct design with an explicit no_func or no_design respectively. Explain disconnected function groups. Use empty collections where appropriate.
- Optional `ut` contains `[relative path under ut/,"ranges",Chinese observation of actual assertions]`. Optional `layer_exclusions` maps function, design or requirement to a written reason.

Line ranges are one-based closed intervals written as a string of comma-separated single numbers or start-end pairs. For design ranges include a declaration line, stay inside the index bounds. Write only your assigned response. Use apply_patch from the workspace root. Keep reasoning precise and concise.
