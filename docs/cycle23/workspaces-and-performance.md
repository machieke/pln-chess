# Workspace ownership and performance

The per-instance scope factory preserves the C22 default. C23 installs its own validated factory and reuses the same process, partition and ticket lifecycle. An unchanged idle group is reused. Regrouping a busy pair rebuilds it under the new partition while the originally dispatched advance runs to completion on its old lease. The stale advance is rejected, and the newly served pair stays at one selection. The new-domain episode also exercises a mixed two- and three-cell group, correction of raw observations, model replacement after the refit, stale reads, process death, fresh reconstruction and explicit restoration of historical exposure. [Lifecycle implementation](../../research/cycle23/residency.py) · [Compact witness](../../artifacts/cycle23/witnesses/compact.json)

Development selected one supported three-cell exposure and one native unknown for the read benchmark. Each fresh load requested only State. The read checks the exact expected native value and ordered stamps at the frozen prefix, inspects the actual first-read wire frame and verifies zero derivations and no knowledge-base retransmission. An exact-ticket cache hit adds zero native frames. Each class has five fresh repetitions. [Frozen read targets](../../artifacts/cycle23/decision/timing-fixtures.json) · [Individual samples and programs](../../artifacts/cycle23/performance/timing.json)

| Median wall time | Positive fixture | Unknown fixture |
|---|---:|---:|
| Previously unrequested native read | 69.22 ms | 71.58 ms |
| Exact-ticket cache hit | 43.46 ms | 52.86 ms |
| Reconstruction after raw correction | 2.90 s | 2.27 s |

The cold panel used four archived multi-ray workloads and two constructed workloads. Five alternating-order serial pairs on each workload gave 30 matched comparisons. The 25 two-ray pairs had a median P2/L1 wall ratio of 0.728. The five singleton pairs had a median ratio of 1.171. The measured cold operation includes raw scope construction, process startup, native execution, validation, snapshot and receipt persistence, serialization and cleanup. Samples include ordinary machine contention and metering costs. The panel was sized for paired comparisons, and gives no tail-latency guarantee. [Raw timings, workload sizes and returned support](../../artifacts/cycle23/performance/timing.json)

Workspace identity includes the raw state and composite generation. A different raw state triggers fresh reconstruction. Historical snapshot reads retain their original scope, generation and prefix. A shared KingExposed query may have several supporting sources. Consumers can inspect the individual Attack records. [Session and snapshot commands](reproduction.md)
