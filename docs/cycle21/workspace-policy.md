# Workspace policy decision

**Outcome A. Use P2 for this bounded research panel.** The frozen development choice was P2. Its held-out acceptance result was True. The policy applies to the registered finite sliding-influence setting, including friendly destinations. [Capacity selection](../../artifacts/cycle21/decision/capacity.json) · [Development freeze](../../artifacts/cycle21/decision/selection.json) · [Held-out decision](../../artifacts/cycle21/decision/final.json)

L1 executes the entire assigned model independently on each mapped ray. P2 partitions canonical rays into adjacent pairs and leaves a final singleton. G admits all requested rays together. A group of size g receives 64g selections in chunks of at most 64. Every request admits at most eight rays. Each shared physical observation keeps its state-wide identity across scopes. The scheduler may exhaust a group early; its unused allocation stays unused. [Structural registration](research-registration.md) · [Policy implementation](../../research/cycle21/policy.py)

The performance gate requires at least a 10% lower median paired end-to-end wall ratio across the registered development timing cases. Decisions were frozen before held-out evaluation. Support and independent correctness take precedence over timing. A candidate can be faster on an individual workload while missing the overall gate. [Frozen criteria](../../artifacts/cycle21/decision/selection.json) · [Timing samples](../../artifacts/cycle21/performance/development.json)

| Policy | Preserves L1 | Correct | Complete | Controls | Cost | Median wall/L1 |
|---|---|---|---|---|---|---|
| G | miss | pass | pass | pass | pass | 0.647 |
| L1 | pass | pass | pass | pass | miss | 1.0 |
| P2 | pass | pass | pass | pass | pass | 0.732 |

G retained 364 of 372 L1-supported development decisions. Its lower wall ratio came with 8 lost Attack decisions. P2 preserved every L1 decision while meeting the registered wall-time threshold. [Development target counts](../../artifacts/cycle21/development/summary.json)

Identical-input read batching is appropriate when several propositions can share a native prefix. Continuing a combined prefix can recover support that was still pending at the initial allowance. Enlarging spatial scope changes native scheduling and the returned proof context. The matched comparisons above determine which grouping can be recommended here. The other groupings remain available as named research comparisons. Every ray has one assigned workspace and the returned proof refers to that workspace. [Coverage evidence](coverage-and-diagnosis.md) · [Paired performance](performance.md)
