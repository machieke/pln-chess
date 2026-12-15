# Independent evaluation and scope agreement

Native work receives structural observations and the complete fixed model. A separate scorer checks physical path occupancy and reconstructs rook influence from the reference state. Correctness uses independently measured directions. The full request denominator includes unknowns, refusals and incomplete executions. [Measurement implementation](../../research/cycle19/measurements.py) · [Post-execution scoring](../../research/cycle21/study.py)

## Development

All 105 workload/model cases executed under the three registered policies. Each policy serves 600 semantic target observations. Per-target results identify the actual group and native snapshot, common receipts, positive/contrary channels, actual work and exact execution reuse. [Development summary](../../artifacts/cycle21/development/summary.json) · [L1 groups and requests](../../artifacts/cycle21/development/L1.json) · [P2 groups and requests](../../artifacts/cycle21/development/P2.json) · [G groups and requests](../../artifacts/cycle21/development/G.json)

| Policy | Target | N | L1 sup. | Kept | Gained | Lost | Positive | Negative | Unknown | Wrong | Conflict | Refused | Incomplete |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G | Attack | 300 | 264 | 256 | 0 | 8 | 64 | 192 | 44 | 0 | 0 | 0 | 0 |
| G | Clear | 300 | 108 | 108 | 0 | 0 | 108 | 0 | 192 | 0 | 0 | 0 | 0 |
| L1 | Attack | 300 | 264 | 264 | 0 | 0 | 72 | 192 | 36 | 0 | 0 | 0 | 0 |
| L1 | Clear | 300 | 108 | 108 | 0 | 0 | 108 | 0 | 192 | 0 | 0 | 0 | 0 |
| P2 | Attack | 300 | 264 | 264 | 0 | 0 | 72 | 192 | 36 | 0 | 0 | 0 | 0 |
| P2 | Clear | 300 | 108 | 108 | 0 | 0 | 108 | 0 | 192 | 0 | 0 | 0 | 0 |

## Held-out evaluation

The structural manifest selected twelve Cycle 19 test roots and two separate constructed states. These positions were held out from policy selection. They have documented upstream project use. Each state uses F, D-AB and S-AA. Rows describe dependent decisions across the same panel. [Fixed roots, fixtures and rays](../../artifacts/cycle21/registration/workloads.json) · [Held-out population results](../../artifacts/cycle21/holdout/summary.json)

| Policy | Target | N | L1 sup. | Kept | Gained | Lost | Positive | Negative | Unknown | Wrong | Conflict | Refused | Incomplete |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L1 | Attack | 192 | 165 | 165 | 0 | 0 | 42 | 123 | 27 | 0 | 0 | 0 | 0 |
| L1 | Clear | 192 | 63 | 63 | 0 | 0 | 63 | 0 | 129 | 0 | 0 | 0 | 0 |
| P2 | Attack | 192 | 165 | 165 | 0 | 0 | 42 | 123 | 27 | 0 | 0 | 0 | 0 |
| P2 | Clear | 192 | 63 | 63 | 0 | 0 | 63 | 0 | 129 | 0 | 0 | 0 | 0 |

| Population | Policy | N | Kept | Lost | Wrong | Unknown | Conflict | Refused | Incomplete |
|---|---|---|---|---|---|---|---|---|---|
| constructed-test | L1 | 60 | 38 | 0 | 0 | 22 | 0 | 0 | 0 |
| constructed-test | P2 | 60 | 38 | 0 | 0 | 22 | 0 | 0 | 0 |
| test | L1 | 324 | 190 | 0 | 0 | 134 | 0 | 0 | 0 |
| test | P2 | 324 | 190 | 0 | 0 | 134 | 0 | 0 | 0 |

The held-out panel had 30 target observations without a determinate independent measurement, including Attack on a partially observed board. These remain in the serving denominator. The frozen policy was P2. The final serving policy is P2. Every supported direction change relative to L1 is counted under lost support, with flips also identified separately in the machine-readable summaries. [Acceptance](../../artifacts/cycle21/decision/final.json)
