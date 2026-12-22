# FPrime-TLR annotation rules v6

This revision inherits `annotation_rules_v5.md` and its base, `annotation_rules_v4.md`. P-08 applies from batch 5 onward. The single final adjudication and the burden of proof remain unchanged.

## **P-08**: explicit triggering events

A state-machine signal qualifies as `direct` when the requirement explicitly specifies the corresponding event as the trigger for a required behavior, and the state-machine transitions establish that correspondence. The signal may leave the guard condition and resulting action to separate declarations. A signal that merely enables execution without expressing a required event qualifies at most as `support`.
