# Serving costs at matched support

Four held-out archived workloads and two constructed ones were each run for five serial L1/P2 pairs. The order alternated within each workload. All 30 pairs returned matching source decisions and matching corresponding exposure classifications. The median of paired P2/L1 wall ratios was 0.893, a 10.7% reduction on this host. A paired ratio and the ratio of two marginal medians are different statistics. [Raw pairs, resources and timings](../../artifacts/cycle22/performance/paired.json)

| Population | Matched pairs | Median paired P2/L1 | Median cold L1 s | Median cold P2 s | Later native read s | Exact-ticket hit s | Reconstruction s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Archived positions | 20 | 0.970 | 0.729 | 0.756 | 0.021 | 0.016 | 0.701 |
| Constructed controls | 10 | 0.772 | 2.326 | 1.563 | 0.022 | 0.016 | 1.246 |
| Combined | 30 | 0.893 | 1.313 | 0.942 | 0.022 | 0.016 | 0.834 |

Cold wall time includes construction, native execution, validation, snapshot and receipt persistence, and cleanup. For the later-read comparison the original group had initially requested only State. The native selector and subsequent exact-ticket cache hit are measured independently. Reconstructing the other raw state invalidates the previous generation. Per-sample counters include starts, derivations, frames, charged selections, selectors, CPU, peak RSS and wire bytes. Shared-host timing and five repetitions per workload limit statements about tail latency or other machines. [Benchmark implementation](../../research/cycle22/performance.py)

The research ledger admits planned work below 80% of each ceiling and charges native resident work, failures, focused tests and published reproduction. Inherited historical execution has separate end-to-end wall and process-tree CPU measurements. Its unit-test component includes Cycle 22 tests, which also appear in the research ledger. The two CPU measures consequently have a small overlap. Exact published-checkout work extends a copy of the prepublication ledger outside Git. [Registered bounds](../../artifacts/cycle22/registration/jobs.json) · [Charged resources by phase](../../artifacts/cycle22/resources/summary.json) · [Exceptions](../../artifacts/cycle22/resources/exceptions.json) · [Historical cost](../../artifacts/cycle22/verification/preservation.json)
