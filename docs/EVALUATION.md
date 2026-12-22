# Evaluation protocol

Use ground_truth/evaluation_scope.csv to build a layer-specific evaluation set. Include only requirements whose selected layer has a confirmed positive set. Report selected requirement IDs and whether the experiment uses raw_text or masked_text. The repository does not ship a ranking evaluator; prediction files and metric computation remain the responsibility of each experiment.

- Function retrieval: 130 requirements and 858 positives.
- File retrieval: 130 requirements and 163 positives.
- Direct design retrieval: 90 requirements and 156 positives.
- Joint function and design analyses may use the 89 requirements positive in both layers.

The seven requirements with no positive link in either primary layer are documented coverage boundaries. Do not silently convert them into ordinary all-negative examples.

## Leakage control

At prediction time, expose only the intended input view: requirement text, selected design declarations, code files, and explicitly declared structural context. Keep ground_truth, evidence, and evaluation_scope.csv out of model input. Component names and source document paths can leak labels when using masked_text; report the exact exposure setting.

## Metrics

Report micro and macro Precision, Recall, F1, F2, AP/MAP, MRR, and Recall@K. For multi-layer experiments, report each layer separately and state the projection rule used for requirement-to-file links.

## Candidate boundary

Released labels cover 5,506 same-component candidate pairs: 2,486 function candidates and 3,020 eligible design candidates. Cross-component implementations were not treated as confirmed negatives. A full-repository experiment must declare how unjudged cross-component pairs are handled.
