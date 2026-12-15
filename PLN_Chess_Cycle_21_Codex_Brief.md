# PLN Chess — Cycle 21 Codex Implementation Brief

## Native Continuation, Workspace Boundaries, and Coverage-Preserving Execution

### Execution mandate

Implement this complete engineering and research cycle in `machieke/pln-chess`.

Work autonomously through implementation, experiments, verification, reporting, commits, publication, and independent verification of the published branch.

The user explicitly authorizes committing and pushing this cycle to the feature branch specified below. Do not stop after local commits or ask again whether to push.

A negative research finding is an acceptable outcome. Deliver working interfaces, executed comparisons, preserved evidence, and an honest architectural decision even if the preferred optimization does not qualify.

Do not claim that engineering delivery establishes research targets that were missed.

---

## 1. Repository and starting point

Repository:

https://github.com/machieke/pln-chess

Required starting commit:

`cc67434449a2c2611e5d5e92f4a780605de7ad45`

Published baseline branch:

`cycle20-native-belief-workspaces`

New feature branch:

`cycle21-native-workspace-policy`

Start from the exact required commit. If the working checkout contains unrelated work, preserve it and create an isolated worktree or checkout. Do not reset, discard, or overwrite unrelated changes.

If the Cycle 21 branch already exists, inspect its history and resume the existing work when appropriate. Do not recreate it destructively.

Read applicable repository instructions, including `AGENTS.md` files, before editing.

### Required baseline reading

Read these Cycle 20 reports:

- `docs/cycle20/engineering-report.md`
- `docs/cycle20/architecture-decision.md`
- `docs/cycle20/research-registration.md`
- `docs/cycle20/batching-and-parity.md`
- `docs/cycle20/native-state-contract.md`
- `docs/cycle20/identity-and-observations.md`
- `docs/cycle20/continuation-and-residency.md`
- `docs/cycle20/correction-and-replay.md`
- `docs/cycle20/capacity-and-performance.md`
- `docs/cycle20/reproduction.md`
- `docs/cycle20/publication.md`

Inspect the implementation:

- `research/cycle20/native.py`
- `research/cycle20/state.py`
- `research/cycle20/resident.py`
- `research/cycle20/frames.pl`
- `research/cycle20/lifecycle.py`
- `research/cycle20/observations.py`
- `research/cycle20/panel.py`
- `research/cycle20/benchmark.py`
- `research/cycle20/meter.py`
- `research/cycle15/native_reasoner.py`
- `vendor/pln/lib_pln.metta`
- `configs/runtime-lock.json`

Inspect the relevant Cycle 19 corpus, measurement, model, and provenance code through their actual imports and manifests.

### Primary evidence

The following sources establish the starting findings:

- [Cycle 20 engineering report](https://github.com/machieke/pln-chess/blob/cc67434449a2c2611e5d5e92f4a780605de7ad45/docs/cycle20/engineering-report.md)
- [Per-workspace results](https://github.com/machieke/pln-chess/blob/cc67434449a2c2611e5d5e92f4a780605de7ad45/artifacts/cycle20/combined-workloads.json)
- [Scope-comparison transitions](https://github.com/machieke/pln-chess/blob/cc67434449a2c2611e5d5e92f4a780605de7ad45/artifacts/cycle20/comparison-BC.json)
- [Crossing-ray witness](https://github.com/machieke/pln-chess/blob/cc67434449a2c2611e5d5e92f4a780605de7ad45/artifacts/cycle20/witnesses/crossing.json)
- [Raw benchmark samples](https://github.com/machieke/pln-chess/blob/cc67434449a2c2611e5d5e92f4a780605de7ad45/artifacts/cycle20/benchmark/raw-samples.json)

---

## 2. Purpose

Cycle 20 established that an unchanged native derivation can serve multiple queries, retain its state inside PeTTa, and continue from its actual returned queues.

Cycle 21 must determine how to use those capabilities while preserving useful supported answers as the observed workspace grows.

The central research question is:

> For the same requested relational targets and an explicitly bounded aggregate inference allowance, when does continuing a combined native workspace preserve the support available from smaller workspaces, and when is partitioning more efficient?

Deliver an executable policy study and a narrow generation-safe resident interface.

The study must keep separate:

1. Exact behavior when inputs and execution allowances are identical.
2. Changes caused by admitting a larger observation scope.
3. Changes caused by additional native work.
4. Changes associated with queue capacity.
5. Existing evidence-dependence and rule-availability limitations.

The long-term objective remains a relative relational PLN model of chess. This cycle improves its execution architecture. It does not introduce new chess rules, new learned parameters, or a new truth-value calculus.

---

## 3. Starting findings to reproduce and explain

Cycle 20’s fixed-64-step scope comparison produced:

| Loaded rays | Workspaces | Semantic targets | Local supported | Combined supported |
|---:|---:|---:|---:|---:|
| 1 | 30 | 60 | 36 | 36 |
| 2 | 30 | 120 | 74 | 34 |
| 3 | 3 | 18 | 9 | 0 |
| 4 | 24 | 192 | 116 | 0 |
| 5 | 9 | 90 | 53 | 0 |
| 6 | 6 | 72 | 44 | 0 |
| 8 | 3 | 48 | 40 | 0 |
| **Total** | **105** | **600** | **372** | **70** |

The 302 changes consist of:

- 144 supported-positive results becoming unknown.
- 158 supported-negative results becoming unknown.

The 228 locally unknown targets remained unknown.

Each ray contributes two semantic targets: `Clear`, and `Attack` with `NoAttack` as its contrary channel.

These are dependent workload observations across repeated prefixes and model arms. They are not 600 independent accuracy trials.

The crossing witness already contains a derived open-ray `Clear` sentence that remains pending at step 64 while its corresponding `Attack` is absent.

The native scheduler ranks tasks by confidence. Additional native work is therefore a plausible explanation for some losses, but all 302 losses have not been causally attributed.

The benchmark also distinguishes identical-input reuse from coverage:

| Method | Median wall time | Supported targets | Unknown targets |
|---|---:|---:|---:|
| Separate derivations over combined inputs | 7.24 s | 2 | 2 |
| One combined derivation | 1.83 s | 2 | 2 |
| Batched local workspaces | 2.48 s | 3 | 1 |

Cycle 21 must compare cost together with returned support.

---

## 4. Fixed scientific and architectural boundaries

### 4.1 Native inference

Preserve the pinned runtime and existing native inference semantics.

The baseline lock identifies:

- PLN: `4405956947c4b53c7ff01bd565aa3b114bc970a1`
- PeTTa: `ee5cacb6a6ecdd554a1c773aaf47e9a0f8a5af0f`
- Python: `3.12.12`
- SWI-Prolog: `10.0.1`

Verify the actual lock and installed dependency identities.

Do not change:

- `StampDisjoint`.
- Native truth formulas or revision.
- Native task-priority or queue-removal semantics.
- Supplied rule structures.
- Learned rule values or training ancestry.
- Observation truth values to obtain a preferred execution order.
- Classification thresholds.
- The accepted operational legal checkpoint.

Native confidence remains an uncalibrated native quantity.

### 4.2 Host responsibilities

The host may:

- Construct already-authorized structural observations.
- Group complete observed neighborhoods.
- Enforce resource allowances.
- Invoke native derivation, selection, and continuation.
- Validate and transport native state.
- Manage immutable generations, caches, and publication.
- Compute diagnostics and evaluation metrics.

The host must not:

- Derive chess consequences in place of PLN.
- Insert expected conclusions into native inputs.
- Route work using oracle labels or desired answer directions.
- Merge separately scoped native answers into a fabricated global proof.
- Treat repeated queries as new evidence.
- weaken evidence ancestry to make a chain compose.

### 4.3 Relative representation

Reuse the Cycle 20 state-wide identity mapping.

Grouping may depend on supplied relational structure, shared entities, shared cells, and explicit input sizes.

Absolute coordinates may remain in import, audit, and display mappings. Do not introduce square-specific workspace rules, learned absolute-square parameters, or case-specific routing keyed to particular positions.

Preserve a shared physical observation’s identity across overlapping workspaces. Splitting a workspace must not manufacture independent observations.

### 4.4 Domain scope

Keep the measured target within the existing finite sliding-influence setting, including friendly destinations.

Preserve the distinction between influence, clearance, exposure, and legal moves.

Keep complete intervening-cell observations for each admitted ray. Unknown occupancy remains explicit.

Shared training ancestry and repeated recursive rule stamps remain separate limitations. Scheduling improvements must not be presented as solutions to those limitations.

---

## 5. Work-package overview

| Package | Required outcome |
|---|---|
| C21-01 | Baseline lock, registered study, manifests, resource plan |
| C21-02 | Bounded causal diagnosis of lost support |
| C21-03 | Three explicit workspace policies and scoped result contracts |
| C21-04 | Development evaluation and frozen policy selection |
| C21-05 | Generation-safe resident reads and continuation publication |
| C21-06 | Held-out evaluation and decisive controls |
| C21-07 | Matched-coverage performance and complete resource accounting |
| C21-08 | Research interfaces and preservation gates |
| C21-09 | Reports, compact evidence, packs, and clean reproduction |
| C21-10 | Commits, push, independent remote verification, published reproduction |

Complete the whole package. Keep engineering completion and research findings separate in the final matrix.

---

## C21-01 — Baseline lock and preregistration

### Baseline inventory

Record:

- Exact starting commit.
- Effective Git fetch and push destinations.
- Runtime identities and installed versions.
- Accepted checkpoint identity.
- Cycle 19 model generations used by the study.
- Cycle 20 input, evidence, and artifact identities.
- Every starting historical artifact that must remain unchanged.
- Availability and integrity of required local evidence packs.

Recompute the protected inventory from this starting commit. Do not reuse the previous cycle’s file count as the new inventory without checking it.

Prefer additive implementation under `research/cycle21/`. Keep historical reports, artifacts, checkpoints, and Cycle 20 scientific behavior unchanged.

### Registration

Before new outcome measurements, commit a registration specifying:

- Development and held-out selection rules.
- Diagnostic cases.
- Candidate policies.
- Step and capacity configurations.
- Required comparison projections.
- Policy-selection criteria.
- Stopping and refusal behavior.
- Benchmark workloads and repetitions.
- Resource ceilings.
- Research targets and mandatory engineering gates.

Existing Cycle 20 outcomes are already known. Describe this study as a registered follow-up using that knowledge.

Record any later amendment, its reason, the results already visible, and the affected comparisons. Do not silently rewrite the registration.

### Baseline verification

Recompute the 105-workspace table and the 302-loss ledger from published records.

Identify the exact archived inputs and native receipts needed for:

- Cycle 20 comparison A.
- Cycle 20 comparison B.
- Continuation.
- Residency.
- Correction and historical replay.

Run starting smoke checks and decisive shared/disjoint/recursive anchors. Reserve the complete historical preservation run for the final executable-source freeze.

---

## C21-02 — Bounded causal diagnosis

Keep the diagnostic laboratory small.

### Case selection

Use at most six registered workspace/model cases:

1. An exhausted one-ray control.
2. The two-ray crossing fixture.
3. A natural three- or four-ray workspace.
4. A larger natural workspace.
5. The constructed eight-ray fixture.
6. One additional case only when needed to distinguish a concrete unresolved cause.

Use D-AB for the primary diagnosis. Repeat F and S-AA on at most two decisive cases.

Select these cases from structural characteristics and existing Cycle 20 evidence. Do not search new results for favorable examples.

### Step continuation

For the registered cases, continue the exact native state through cumulative allowances:

`64 → 128 → 256 → 512`

Stop when the native task queue empties or a registered resource limit is reached.

Preserve both returned native tuples, their order, variables, decimal tokens, stamps, and lineage.

At each checkpoint record:

- Requested and actual additional selections.
- Cumulative selected steps.
- Remaining tasks and retained sentences.
- All requested positive and contrary channels.
- Classification and execution status.
- Newly appearing, changing, or disappearing channels.
- Parent and child snapshot identifiers.
- Native CPU, wall time, memory, and bytes.

A result first observed at a checkpoint has a checkpoint interval. Do not report its exact first derivation step unless a finer trace establishes it.

### Capacity controls

On at most two unresolved cases, restart from the original inputs with wider supported capacities, such as:

- Baseline: 128 tasks / 256 beliefs.
- Wider control: 256 tasks / 512 beliefs.

Compare matched cumulative step allowances.

Change capacity through a new raw-input execution. Do not increase a previously pruned queue’s limit and claim that discarded work has been recovered.

Preserve the native `LimitSize` behavior, including the distinction between a capacity and the size retained after limiting.

### Fine-grained traces

Use at most two one-step windows, each covering no more than 32 additional selections, around a concrete diagnostic transition.

Classify selected records for reporting as:

- Raw observations.
- Supplied or learned schemas.
- Partial conditionals.
- Ground consequences.

These are host diagnostics over native outputs.

One-step snapshots expose post-limit queues. Do not claim to observe pre-pruning peaks unless a separate native witness actually exposes them.

Use matched larger-capacity controls to locate state divergences associated with capacity.

### Cause ledger

Every one of the 302 historical losses must receive a ledger entry.

Allow multiple evidence flags:

- Additional native work recovered support.
- Capacity changed the matched-budget result.
- Scope or representation changed behavior.
- An evidence restriction was witnessed.
- Admission or execution failed.
- Unresolved within the registered study.

Distinguish a directly executed diagnostic from an attribution inferred from a related representative.

“Unknown at 512” is not proof of an ancestry restriction.

An empty task queue means that this bounded native run exhausted its admitted tasks. It does not establish universal logical completeness.

---

## C21-03 — Workspace policies and result contracts

Implement three primary policies using the same state-wide representation and the full assigned model:

| Policy | Construction |
|---|---|
| L1 | One ray per workspace; batch its readouts |
| P2 | Stable ordered pairs of complete rays; allow a final singleton |
| G | All admitted requested rays in one workspace |

Keep the grouping algorithm deterministic and independent of reference labels.

Use the existing canonical structural order for P2. A structural-overlap pairing alternative may be a small diagnostic ablation, but it must not become an unregistered fourth policy search.

### Equal aggregate allowance

For a request containing `N` rays, assign:

`B = 64 × N`

For a group containing `g` rays, assign:

`group_allowance = 64 × g`

The sum of group allowances is therefore identical across policies.

Limit requests to at most eight rays, so no group allowance exceeds 512.

Use native chunks of at most 64 selections. Record actual work when a queue empties early.

Leave unused allowance unused. Do not pad execution or claim equal actual computation.

Do not derive the allowance from how long a reference model needed to answer.

### Capacity selection

Choose one common capacity configuration for the primary policy comparison using the registered diagnostic rule.

Default to the Cycle 20 capacities.

A wider configuration may be selected before development policy comparison only when the registered controls show a relevant capacity effect and resource admission permits it.

Use the same selected capacities for all three policies. Retain the original 64-step Cycle 20 configuration as an explicit baseline.

Freeze the chosen configuration before held-out evaluation.

### Separate representation from scope

For registered targets, compare:

1. Historical local observations.
2. One ray under the Cycle 20 state-wide mapping.
3. Multiple rays under that same mapping.

Preserve observation-event identities and all relevant raw facts.

Changing grouping must not omit occupancy or other premises from a ray’s declared neighborhood.

### Scoped results

Every result must identify:

- Requested target and contrary.
- Assigned workspace.
- Admitted scope and ordered input identities.
- Observation/model generation.
- Orchestration-policy version.
- Native snapshot.
- Capacities and selected-step allowance.
- Actual selected steps and pending work.
- Native channels and existing classification.
- Execution/refusal status.
- Native receipt references.

Assign each requested ray to one primary policy workspace.

Do not select whichever workspace produced the preferred answer. Do not transplant derived beliefs from smaller workspaces into the combined workspace.

Results from overlapping diagnostic scopes remain separately identified.

---

## C21-04 — Development evaluation and policy freeze

Use all 105 registered Cycle 20 workspace/model cases as the development panel.

Retain the F, D-AB, and S-AA arms.

Evaluate L1, P2, and G on the same requested rays and common aggregate allowance.

Reuse an execution only when the ordered inputs, runtime, model, capacities, native prefix, and readout semantics match exactly. Record every reuse.

### Required comparisons

Report, separately for Clear and Attack/NoAttack:

- Support preserved from L1.
- Support gained and lost.
- Positive and negative direction changes.
- Unknowns.
- Conflicts.
- Resource refusals.
- Incomplete executions.
- Native work and cost.
- Differences from the archived Cycle 20 results.

Support agreement with L1 is not an independent correctness oracle.

Use existing independently computed measurements for correctness where valid. Construct new evaluation measurements only in the isolated measurement layer.

No measurement module or reference label may influence native input construction, grouping, or stopping.

### Selection rule

Freeze the selection rule before running candidate comparisons.

A candidate qualifies for preference over L1 only if it:

1. Preserves every registered L1-supported decision on development.
2. Introduces no incorrect supported decisions on independently measured targets.
3. Introduces no conflicts or incomplete requests on admitted primary cases.
4. Passes ancestry, occupancy, and generation-integrity controls.
5. Shows a practical measured cost improvement.

Use a registered practical performance target, such as at least 10% lower median end-to-end wall time in the small development timing panel.

Treat that threshold as a research target. Do not adjust it after seeing results.

If both P2 and G qualify, use a registered tie-breaker based on wall time, then native CPU, then memory.

If neither qualifies, freeze L1 as the recommendation.

Publish an immutable policy-selection record before held-out evaluation, including all candidate results and reasons for rejection.

Do not choose a different candidate after observing held-out results.

---

## C21-05 — Generation-safe native residency

Implement a narrow owner around the existing Cycle 20 adapters.

Keep the following identities separate:

| Identity | Meaning |
|---|---|
| Observation/model identity | State, evidence, model, representation, runtime |
| Publication epoch | Current incarnation of a named workspace |
| Native snapshot | Exact native prefix and its provenance |
| Resident session | Actual live process and private state |

Continuation preserves observation/model identity, initial ordered inputs, and capacities. It advances the native snapshot.

A raw observation/model replacement starts a new publication epoch.

A changed capacity configuration also requires a fresh execution and new publication epoch.

Keep the existing native policy identifier valid for the unchanged native state contract. Record the Cycle 21 orchestration policy separately.

### Raw publication

Preserve the existing raw-rebuild publication requirements:

- Native result came from validated raw inputs.
- Parent snapshot is absent.
- Ordered input identities match.
- All required replacements are present.
- The replacement ticket remains current.

Do not relax raw publication to accept arbitrary descendant snapshots.

### Continuation publication

Add a separate operation equivalent to:

`publish_continuation(expected_ticket, native_result)`

Require:

- A successful trusted native execution and validated decoder output.
- Exact parent snapshot equality.
- Unchanged observation/model identity.
- Unchanged ordered initial-input identities.
- Unchanged capacities.
- Correct cumulative selected-step accounting.
- Valid receipt, queues, and readouts.
- An atomic compare-and-swap against the complete expected ticket.

Publish the child and its history reference together.

A valid hash alone does not authorize an arbitrary snapshot to become current.

### Session ownership and locking

Bind each resident entry to its authoritative workspace ticket.

Allow one active native request per session.

Do not hold the registry lock across native execution, pipe I/O, process shutdown, or session-lock acquisition.

For a read or continuation:

1. Locate the entry.
2. Acquire its per-session request lock.
3. Recheck the authoritative ticket and retirement state.
4. Perform native work outside the registry lock.
5. Recheck the ticket.
6. Publish/cache/return only if still valid.

Independent workspaces must remain usable while another native request is blocked.

### Invalidation

Observation or model invalidation must:

- Identify every affected consumer.
- Make old current-use tickets unavailable immediately.
- Mark corresponding resident sessions retired.
- Reject new reads and continuations against them.
- Rebuild replacements from raw observations and rules.
- Publish the required replacement set atomically.

An in-flight operation may finish computing, but an obsolete result must not become current or enter the current cache.

Avoid closing a pipe concurrently with its owner’s active operation. Retire immediately; perform safe cleanup outside the registry lock.

### Failure behavior

If continuation times out, decoding fails, a process exits, or publication loses its compare-and-swap:

- Publish no child.
- Cache no current result from that attempt.
- Close an uncertain resident process.
- Preserve the last successfully published parent.
- Record attempted work and the failure reason.

A parent whose observation/model generation remains current may still be read through the existing serialized path.

An invalidated parent is historical only.

### Cache behavior

Bind caches to the exact ticket, including snapshot and ordered query list.

A cached unknown at 64 steps must not answer a request against a later prefix.

An earlier supported answer must not silently override a changed later native result.

Repeated queries add no evidence.

Optional restart support may load a validated snapshot into a new resident process, but the existing serialized restoration path is sufficient if restart integration is not required by the study.

---

## C21-06 — Held-out evaluation and decisive controls

### Policy-held-out roots

Select 12 Cycle 19 test roots using a deterministic registered order or hash rule.

Exclude the Cycle 20 development roots and all Cycle 21 diagnostic/development roots.

Prefer roots with at least two structurally eligible rays. Select by structural eligibility before viewing new inference results.

Use the maximal registered prefix up to eight rays.

If fewer roots qualify, retain the actual count and report the shortfall. Do not replace cases according to their outcomes.

Add two predeclared constructed stress fixtures and report them separately.

These roots are held out from workspace-policy selection. They are not newly acquired external games or globally untouched project data. Preserve upstream-use disclosures.

### Evaluation arms

For each root or constructed fixture, run:

- F.
- D-AB.
- S-AA.

Compare only:

- The frozen selected policy.
- L1.

If L1 was selected, report that selection and its held-out execution without manufacturing a distinct candidate.

Keep all unknowns, refusals, incomplete requests, and conflicts in the denominators.

If the selected candidate fails its held-out acceptance criteria, retain L1 as the declared fallback and report the failure. Do not retune against the holdout.

### Native and lifecycle controls

Include:

- Same-input resident versus fresh execution.
- Chunked versus uninterrupted execution at matched prefixes.
- A later previously unrequested derived chess proposition.
- Later positive, contrary, and absent query channels.
- A cached early unknown followed by a newer supported prefix, if demonstrated.
- Stale ticket rejection after continuation.
- Historical readout of the earlier prefix.
- Observation correction with idle and active resident sessions.
- Model replacement affecting multiple workspaces.
- An unaffected workspace remaining valid.
- Competing continuations from the same expected ticket.
- Invalidation during native read and native continuation.
- An interrupted continuation preserving its valid parent.
- Capacity-change rejection through continuation.
- Duplicate queries and native tie behavior.
- Closed-session rejection and process cleanup.

Use deterministic synchronization hooks for host concurrency tests. Hooks may control operation order; they must not fabricate native conclusions.

Include actual native witnesses for late derived reads, continuation, and a failure path.

### Evidence and spatial controls

Retain:

- The nine occupancy combinations.
- Explicit unknown occupancy.
- Shared physical cells across rays.
- Duplicate observation delivery.
- Reordered ray requests.
- Entity renaming and permitted spatial transformations.
- Shared/disjoint learning ancestry.
- Repeated recursive rule-stamp limitations.
- Observation/model source removal and historical replay.

Use identical-input anchors to verify that the native evidence restrictions remain intact.

Do not infer that every unknown in a larger workspace has the same cause as an isolated anchor.

---

## C21-07 — Performance and resource accounting

### Benchmark design

After policy selection and source stabilization, benchmark six registered workloads spanning:

- Small and larger requests.
- Natural and constructed positions.
- Shared and disjoint model arms.
- A workload that exposed the original coverage loss.

Use seven serial paired repetitions of the selected policy and L1.

Alternate comparator order.

Keep hardware, input data, target set, policy configuration, and timing boundaries matched.

Report medians and observed ranges. Seven repetitions do not support strong tail-latency or general scaling claims.

### Coverage and cost

Report:

- Cost at the same returned-support criterion.
- Support preservation at the same aggregate allowance.
- Actual selected tasks.
- Pending work and retained beliefs.
- Native CPU, memory, and wall time.
- Starts, frames, derivations, and readouts.
- Transport and persistence costs.

A faster result with fewer supported targets is a coverage/cost tradeoff, not a successful matched-coverage optimization.

Report time to first observed support as a diagnostic only. The serving policy must not silently stop at its first positive answer.

### Timing boundaries

Separate:

- Cold construction.
- Native execution.
- Parsing.
- Receipt persistence.
- Already-resident reads.
- Host cache hits.
- Serialized restoration.
- Correction rebuilds.

For transport comparisons, either include persistence consistently or report both comparable totals and excluded costs.

A resident native selection with zero derivation is distinct from a host cache hit.

### Resource ledger

Extend accounting beyond process starts.

Count:

- Native process starts, including failed starts.
- Native evaluation frames or file-runner programs.
- Actual top-level `PLN.Derive` calls.
- Requested and actual selected steps.
- Native selector readouts.
- Unique semantic targets.
- Cache hits.
- Bytes.
- Host and native CPU.
- Memory high-water marks.
- Failed, interrupted, rejected, and superseded attempts.

Count zero-step derivations as derivation calls.

For interrupted output, retain known counts and conservative reserved bounds. Do not report unknown work as zero.

### Default research ceilings

| Resource | Ceiling |
|---|---:|
| Native process starts | 6,000 |
| Top-level native derivations | 4,000 |
| Native evaluation frames/programs | 6,000 |
| Selected tasks | 250,000 |
| Native selector readouts | 60,000 |
| Native CPU seconds | 18,000 |
| Rays per request | 8 |
| Fresh tasks or beliefs | Existing 256 limit |
| Queue capacities | Existing supported maximum 512 |
| Readouts per native batch | Existing 64 limit |

These are ceilings, not work targets.

Before execution, produce a job-level admission estimate showing that mandatory work fits, including baseline replay, final tests, and published reproduction.

Reserve 20% for final verification and reproduction. Stop optional diagnostic expansion before consuming that reserve.

Reduce optional scope before registration if necessary. After registration, retain censored/unexecuted statuses rather than silently dropping jobs.

Historical preservation work is separately accounted. Cycle 21-specific native tests and reproduction remain in the research ledger.

Resident execution must not evade limits by keeping one process alive.

---

## C21-08 — Interfaces and preservation

### Research interfaces

Provide a small Python interface and CLI supporting:

- Build a registered workload.
- Run a named frozen policy.
- Inspect scoped results and pending work.
- Read a current native prefix.
- Continue a current prefix.
- Export and restore a validated snapshot.
- Replace observation/model generations.
- Read explicit historical snapshots.
- Run diagnostics, evaluation, and benchmarks.

Use the existing research CLI conventions where practical.

Return machine-readable identities and receipt references.

A new web application or general-purpose server is outside the required scope.

### Exact-input parity

For identical-input comparisons, match:

- Ordered facts, rules, and initial tasks.
- Runtime and model.
- Capacities and total native allowance.
- Requested positive/contrary definitions.

Compare:

- Selected task sequence, concatenating chunks.
- Both ordered returned native tuples.
- Native truth-value tokens.
- Ordered evidence stamps.
- Selected positive and contrary channels.
- Existing classifications.
- Completion and execution status.

Receipt IDs, elapsed time, PIDs, framing programs, and snapshot IDs may differ because execution provenance differs.

Do not conceal a scientific mismatch by rounding values, removing stamps, sorting queues, or silently weakening exact comparison.

Any alpha-equivalence analysis must be separately labeled and must not replace the registered strict result.

### Cycle 20 preservation

Replay the new execution path against the 1,256 archived Cycle 19 episode/model pairs used in Cycle 20 comparison A, covering 2,512 stages.

Use one derivation per pair where appropriate. Compare against archived native evidence.

Rerun the old adapter on a registered representative subset and every mismatch. Avoid repeating both old stages for every pair without a concrete reason.

Preserve the 105-workspace combined-input baseline and its 600 targets. Reuse an identical executed prefix from the new study where valid.

Retain native continuation, capacity, residency, correction, and historical anchors.

### Final historical gate

After the final executable/data freeze:

- Run the full test suite.
- Run all 206 legal shards and 584,112 candidate rows.
- Require zero classification changes and exact canonical native-proof parity.
- Run all 287 removal controls.
- Run all 27 history controls.
- Verify both historical recoveries.
- Verify all 76 holdouts.
- Verify the accepted checkpoint and pinned runtime.
- Verify protected historical files and manifests.

Use the existing preservation driver and actual repository requirements.

Run targeted verification during development. Run the expensive complete historical gate once after the final freeze.

Later executable changes require an impact assessment and renewed affected gates. Changes affecting shared inference, legal behavior, or runtime require renewed full preservation. Documentation-only corrections do not require another full native replay.

If required evidence or dependencies are unavailable, report the exact blocked gate. Do not substitute a hash audit for an execution and describe it as a fresh run.

---

## C21-09 — Evidence, reports, and reproduction

### Implementation placement

Prefer additive files under:

- `research/cycle21/`
- `tests/`
- `docs/cycle21/`
- `artifacts/cycle21/`
- `publication/cycle21/`

Reuse existing native adapters and validators.

Keep any shared-code changes minimal and explain why an additive wrapper was insufficient.

### Required reports

Deliver:

1. `engineering-report.md`
2. `package-matrix.md`
3. `research-registration.md`
4. `coverage-and-diagnosis.md`
5. `workspace-policy.md`
6. `resident-generations.md`
7. `evaluation.md`
8. `performance.md`
9. `reproduction.md`
10. `publication.md`

The policy report must include the architectural decision and rejected alternatives.

Every numerical claim must link to its producing artifact.

### Required compact evidence

Include:

- Baseline and dependency identities.
- Development and held-out manifests.
- The 302-loss ledger.
- Diagnostic checkpoint results.
- Per-target policy comparisons.
- Frozen policy-selection record.
- Held-out results.
- Decisive native input/output witnesses.
- Generation and race-control receipts.
- Raw paired timing samples.
- Resource ledger and refusal records.
- Preservation receipt.
- Source-freeze manifest.
- Pack and publication manifests.

Preserve complete native receipts in verified local packs where they are too large for Git.

Use common receipt references instead of duplicating full proofs in every result row.

Restore all packed files into a separate directory and verify their hashes.

### Reproduction

Provide exact commands for:

- A small batching/continuation example.
- A late derived resident read.
- A correction with stale-ticket rejection.
- Policy evaluation on a compact registered fixture.
- The decisive capacity or pending-work diagnosis.
- The complete study when the local packs are available.

The compact commands must work from a fresh published checkout without private evidence packs.

Verify reused installed dependencies. Clearly distinguish dependency verification from a fresh dependency installation.

### Architectural outcome

Choose and justify one outcome:

- **A:** A candidate policy preserves support and qualifies for use in the research interface.
- **B:** The interfaces and comparisons pass, but L1 remains the justified recommendation.
- **C:** The bounded study exposes unresolved coverage or resource limitations; retain explicit unknowns and publish the limiting cases.

Operational legal-model promotion is outside this cycle.

A fully measured decision to retain L1 is a legitimate research outcome.

---

## C21-10 — Commit, push, and independently verify

### Explicit authorization

The user has authorized committing and pushing Cycle 21.

Complete publication to the feature branch. Do not finish with “committed locally; not pushed.”

Do not merge into the default branch, force-push, publish releases, or alter unrelated branches.

### Start the branch

After verifying the remote destination and preserving unrelated work, use the equivalent of:

```bash
C21_BASE=cc67434449a2c2611e5d5e92f4a780605de7ad45
C21_BRANCH=cycle21-native-workspace-policy
C21_REMOTE=origin

git fetch --no-tags "$C21_REMOTE" refs/heads/cycle20-native-belief-workspaces
git cat-file -e "$C21_BASE^{commit}"
git switch -c "$C21_BRANCH" "$C21_BASE"
```

These commands assume the branch does not already exist. Resume an existing branch safely when appropriate.

Use the verified remote for `machieke/pln-chess`; adapt the remote name if necessary.

### Commit structure

Create coherent commits, including:

1. Registration and baseline manifests.
2. Implementation and focused tests.
3. Executed study and policy decision.
4. Final reports, compact evidence, and verification.

The exact count may differ. Do not manufacture commits merely to match this list.

Stage reviewed paths explicitly. Inspect staged changes before committing.

### Publication-size and credential checks

Before each data-bearing commit and again before pushing:

- Check the complete baseline-to-final Git object range.
- Include superseded new blobs in the range audit.
- Keep every new blob below 10 MiB.
- Keep total unique new Git content below 100 MiB.
- Keep bulk native receipts in verified local packs.
- Scan new content for credential patterns.
- Verify effective fetch/push destinations and URL rewrites.
- Check staged paths for accidental temporary data or secrets.

Do not remove existing historical evidence to meet the size budget.

### Push

After required verification and final report commits:

```bash
git -c push.followTags=false push -u "$C21_REMOTE" "HEAD:refs/heads/$C21_BRANCH"
C21_FINAL="$(git rev-parse HEAD)"
git ls-remote --heads "$C21_REMOTE" "refs/heads/$C21_BRANCH"
```

Require the freshly retrieved remote SHA to equal `C21_FINAL`.

Independently verify the canonical GitHub reference, using the GitHub API or equivalent connector:

```bash
gh api "repos/machieke/pln-chess/git/ref/heads/$C21_BRANCH" --jq .object.sha
```

Require all three identities to agree:

- Local HEAD.
- Fresh Git remote read.
- Independent GitHub API read.

Do not rely only on a cached remote-tracking branch or a successful push exit code.

### Published-checkout verification

Create a fresh checkout from the published branch and check out the exact final SHA.

Run the documented compact reproduction there.

Ensure imports, root variables, and source paths resolve to the fresh checkout. Verify reused runtime dependencies separately.

Reproduce:

- Native continuation.
- A later derived native read.
- Selected-policy execution.
- Correction and stale-ticket rejection.
- Historical replay.
- The decisive coverage diagnostic.

Verify compact artifact hashes and report links.

Keep final-SHA publication receipts outside the tracked checkout when necessary to avoid a self-referential commit hash.

If a correction requires another commit, push it and repeat final-SHA verification and affected published reproduction.

### Delivery status

Report separately:

- Implementation complete.
- Engineering gates passed or blocked.
- Research targets met, missed, or unresolved.
- Committed.
- Pushed.
- Independently verified.
- Published reproduction passed.

If publication fails, preserve the local commits and state the actual failure. Never describe an unverified push as completed.

---

## 6. Mandatory engineering acceptance

Engineering acceptance requires:

- Frozen baseline, study registration, and traceable manifests.
- All registered primary comparisons executed or explicitly accounted for.
- Exact identical-input native parity.
- Correct native continuation and snapshot accounting.
- Generation-safe resident publication and stale-result rejection.
- Complete evidence identities across overlapping scopes.
- No oracle influence on grouping, native inference, or stopping.
- No changes to native evidence or truth semantics.
- Resource accounting that includes resident work and failures.
- Historical preservation passing.
- Verified evidence-pack restoration.
- Compact reproduction from the published final SHA.
- Local, remote Git, and GitHub API SHA agreement.

A research target may fail while engineering acceptance passes, provided the required study was executed and the failure remains visible.

Missing mandatory executions or failed integrity gates must remain explicitly incomplete.

---

## 7. Research targets

Evaluate these targets without tuning them after seeing held-out results:

1. Recover and explain the historical support lost through the fixed-64 combined runs.
2. Preserve all L1-supported decisions under the selected policy.
3. Introduce no incorrect supported decisions on measured evaluation targets.
4. Demonstrate a practical cost improvement at matched support, if available.
5. Demonstrate a later derived native read without retransmission or derivation.
6. Demonstrate safe invalidation of an in-flight resident result.
7. Preserve shared-ancestry and recursive-stamp controls.
8. Bound the policy’s operating region using actual work and resource measurements.

Do not claim that all 302 losses have been explained if some remain unresolved.

Do not describe independent game accuracy from repeated prefixes, transformations, or multiple model arms.

Do not promote a candidate merely because it returns unknown faster.

---

## 8. Final response required from Codex

Lead with the architectural outcome and the selected policy.

Include:

- Starting SHA.
- Final SHA.
- Branch.
- Ordered commits and brief descriptions.
- Local/remote/API verification.
- Working-tree state.
- Package matrix with engineering status and research outcome separated.
- Historical 302-loss ledger summary.
- Development and held-out support preservation.
- Wrong supported results, conflicts, unknowns, refusals, and incomplete requests.
- Exact native-parity results.
- Resident generation and correction results.
- Cost at matched coverage.
- Resource usage against ceilings.
- Historical preservation results.
- Git-size and local-pack verification.
- Published-checkout reproduction.
- Remaining limitations.
- Links to the report, policy decision, decisive witnesses, and reproduction guide.

The final conclusion must explain when the evidence supports combining workspaces, continuing native inference, or retaining smaller local workspaces.

Complete the work through commit, push, and independent verification.