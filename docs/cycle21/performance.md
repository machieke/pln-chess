# Performance at matched support

The final benchmark ran seven serial paired repetitions on each of the six frozen case/model assignments on an Intel Xeon W-2225 host, alternating order within each pair. [Benchmark host](../../artifacts/cycle21/performance/environment.json) The table gives median wall seconds with the observed range, support counts and actual median selected tasks. Ratios use only repetitions with the same ordered returned classifications. The selected comparator is P2. [Raw paired samples](../../artifacts/cycle21/performance/paired.json) · [Medians, ranges, bytes and native work](../../artifacts/cycle21/performance/summary.json)

| Case | Arm | L1 sup. | Sel. sup. | Matched pairs | L1 wall s | Sel. wall s | Sel./L1 | L1 tasks | Sel. tasks |
|---|---|---|---|---|---|---|---|---|---|
| 0 | F | 1 | 1 | 7 | 1.113 (0.699–2.202) | 1.151 (0.922–2.704) | 1.072 | 53 | 53 |
| 30 | D-AB | 3 | 3 | 7 | 2.508 (2.393–3.104) | 1.596 (1.025–2.314) | 0.573 | 97 | 80 |
| 2 | S-AA | 4 | 4 | 7 | 5.030 (4.694–5.875) | 3.574 (2.670–5.199) | 0.711 | 198 | 151 |
| 6 | D-AB | 7 | 7 | 7 | 6.106 (4.594–8.729) | 4.499 (4.002–7.874) | 0.785 | 237 | 209 |
| 34 | S-AA | 8 | 8 | 7 | 9.555 (9.174–14.994) | 5.983 (5.025–8.826) | 0.6 | 360 | 277 |
| 1 | F | 2 | 2 | 7 | 2.702 (2.050–4.002) | 1.652 (1.467–1.910) | 0.645 | 104 | 74 |

Across the 42 matched pairs, the median selected/L1 wall ratio was 0.706. The one-ray workload shows the observed overhead when both policies construct the same singleton. [Paired readouts and raw wall times](../../artifacts/cycle21/performance/paired.json)

Timing includes structural construction, verified runtime setup, native execution, parsing, evidence writes and process cleanup inside a policy request. Reference scoring occurs afterward. The raw sample separates construction, native wall/CPU, parse time, and native receipt plus snapshot persistence. Per-group summaries also account for retained beliefs and pending tasks. Group construction performs structural deduplication; native CPU includes measured startup and frame CPU. Process RSS is a high-water mark. [Per-repetition data](../../artifacts/cycle21/performance/paired.json) · [Workload summaries](../../artifacts/cycle21/performance/summary.json)

The serving modes were measured separately on the registered crossing fixture. The cached read uses an exact host ticket and query match. The resident read executes native selectors on the existing process. Restoration loads validated serialized data into a fresh process. Values below are wall seconds. [Serving-path samples](../../artifacts/cycle21/performance/serving.json)

| Operation | Median wall (range), s |
|---|---|
| cache_hit | 0.016 (0.015–0.019) |
| cold_load | 2.335 (1.208–3.157) |
| construct | 0.007 (0.007–0.023) |
| correction_rebuild | 2.356 (1.002–3.139) |
| resident_read | 0.039 (0.024–0.046) |
| serialized_restore | 5.239 (2.643–5.745) |

Resource admission is atomic across processes. Unfinished native work retains conservative bounds. Resident library loading and file-runner programs count as evaluation frames. Startup CPU includes a conservative one-second shutdown allowance per resident process. Version-only executable checks and the inherited legal/test workload are outside the inference ledger. Published reproduction extends a copy of the sealed ledger, so the final exact-SHA total is available in the external verification receipt. [Accounting and phase totals](../../artifacts/cycle21/resources/summary.json) · [Exceptions](../../artifacts/cycle21/resources/exceptions.json)

| Resource | Through prepublication verification | Hard ceiling |
|---|---|---|
| cpu | 5149.111 | 18000 |
| derivations | 2757.0 | 4000 |
| frames | 3789.0 | 6000 |
| selected | 123650.0 | 250000 |
| selectors | 12536.0 | 60000 |
| starts | 2414.0 | 6000 |

The host was shared. CPU cores were available to other processes during the study, so these medians and ranges describe observed serving costs on this machine. Native frame wall intervals to first observed support, including censored targets, are reported separately from timing the complete serving request. [First-support intervals](../../artifacts/cycle21/diagnosis/first-observed.json) [Coverage evidence](coverage-and-diagnosis.md)
