# Native results and the serving decision

**Outcome A selects P2 for the bounded Cycle 22 exposure workflow.** Development ran 180 policy requests and froze 64 selections per ray, chunks of at most 64 and capacities of 128 tasks and 256 beliefs. Every unknown exposure on development had exhausted its queue. The secondary allowance consequently stayed unused. Held-out evaluation ran 180 further requests. [Development freeze](../../artifacts/cycle22/decision/freeze.json) · [Final decision](../../artifacts/cycle22/decision/final.json)

| Split and policy | Scoped exposure queries | Measured positive | Measured negative | Unmeasured | Positive supported | Native unknown |
|---|---:|---:|---:|---:|---:|---:|
| Development L1 | 102 | 39 | 54 | 9 | 26 | 76 |
| Development P2 | 102 | 39 | 54 | 9 | 26 | 76 |
| Held-out L1 | 102 | 39 | 54 | 9 | 26 | 76 |
| Held-out P2 | 96 | 39 | 54 | 3 | 26 | 70 |

Each policy supported 26 of 39 measured positive exposures on each split. All native unknowns above had exhausted their queues. The 54 measured negatives contribute abstentions. Development and held-out L1 each include six schema-inapplicable king contexts and three ambiguous ones. P2's held-out grouping removes the six separate inapplicable contexts from its denominator. Positive exposure never creates an Attack record on behalf of another source. [Development metrics](../../artifacts/cycle22/development/64/summary.json) · [Held-out metrics](../../artifacts/cycle22/held/64/summary.json)

| Held-out P2 population | Scoped exposure queries | F supported / reference positive | D-AB | S-AA | Unmeasured across arms |
|---|---:|---:|---:|---:|---:|
| Archived positions | 72 | 9/9 | 9/9 | 0/9 | 0 |
| Constructed controls | 24 | 4/4 | 4/4 | 0/4 | 3 |

The disjoint learned arm and the supplied arm both composed exposure on measured positive cases. The shared-source arm returned unknown on all such cases. At the serving endpoint the audit found 31 held-out S-AA Attack observations per policy where an actual retained Clear and a matching retained Attack implication shared stamps. There were 23 such observations per policy on development. The particular inference step is disallowed by native dependence checks. The audit makes no claim to a complete derivation history for absent results. [Native evidence and matching method](../../artifacts/cycle22/verification/interpretation.json)

| L1-supported decisions mapped to P2 | Development kept / available | Held-out kept / available |
|---|---:|---:|
| Source Clear | 69/69 | 93/93 |
| Source Attack or NoAttack | 124/124 | 134/134 |
| KingExposed in the corresponding group | 26/26 | 26/26 |

On held-out P2, 168 source Attack queries returned 62 supported positives, 72 supported contraries and 34 unknowns. Across 168 Clear queries, 93 had positive support and 75 were unknown. The conditional probe had 96 retained supported implications among 102 queries. Conditionals have no independent binary chess label. All scored Clear, Attack and exposure supports were independently measured. Both panels had zero wrong measured support, conflicts, admission refusals and incomplete executions. The intentional refusal and process-death controls are recorded separately. [Target-level held-out observations](../../artifacts/cycle22/held/64/observations.json) · [Per-scope preservation](../../artifacts/cycle22/held/64/preservation.json)

On the held-out archived P2 panel, 2 paired observations changed from unknown to supported exposure, 12 changed from supported to unknown, 2 supported exposure in both states and 20 were unknown in both. All are comparisons of separately derived native snapshots. Model arms, repeated contexts, and constructed variants are dependent within a root. These counts describe the registered panel, and native confidence remains uncalibrated. [Held-out pairs](../../artifacts/cycle22/held/64/before-after.json) · [Development pairs](../../artifacts/cycle22/development/64/before-after.json)

For Cycle 23, a bounded extension to a second finite rook-path length would test transfer while retaining actor, provenance and source-removal controls. Preserve the observed shared-ancestry restriction as a named comparison. A separately versioned source-indexed exposure predicate would be appropriate if a future consumer requires a native claim explicitly naming the attacker. The present published workflow already exposes individual Attack evidence.
