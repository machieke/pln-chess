# Reproduction and publication

Use the published `cycle22-native-king-exposure` branch with the pinned Python 3.12.12, SWI-Prolog 10.0.1 and project runtime. Set the project paths in the checkout. The commands below assume the verified installed project environment under `.venv` and `.runtime`. The publication run verified those dependencies in a newly fetched checkout. [Runtime lock](../../configs/runtime-lock.json) · [Baseline and model identities](../../artifacts/cycle22/registration/baseline.json)

```bash
export PLN_CHESS_ROOT="$PWD" PYTHONPATH="$PWD/src:$PWD"
export C22_DEMO="$(mktemp -d)"
.venv/bin/python -c 'from pln_chess.pln import Runtime; Runtime().verify()'
.venv/bin/python -m research.cycle22 compact --out "$C22_DEMO/compact" --meter "$C22_DEMO/meter"
```

The compact command runs the original and modified two-source fixtures, explicit source withdrawal, resident and cached reads, continuation, stale/in-flight rejection, process death, historical restoration, one actual historical loss trajectory and a natural before/after comparison at the frozen configuration. Its normalized signature includes the native readout values, stamps, classifications and raw output digests. The comparison uses the committed signature. [Expected compact result](../../artifacts/cycle22/witnesses/compact.json)

To inspect the archived c4–f4 example, run the supplied arm independently on both raw states. The build command emits exact probes, facts and rules. Each run writes the native groups, tickets, select results and snapshots under its output. Supply `--request request.json` with `state`, `rays`, `arm` and `policy` to use your own raw input. [Archived witness](../../artifacts/cycle22/witnesses/archived-exposure.json) · [Public interface](../../research/cycle22/__main__.py)

```bash
.venv/bin/python -m research.cycle22 build --root c19root_006c38dfbab3479e07e4 --stage before --arm F
.venv/bin/python -m research.cycle22 run --root c19root_006c38dfbab3479e07e4 --stage before --arm F --out "$C22_DEMO/before" --meter "$C22_DEMO/meter"
.venv/bin/python -m research.cycle22 run --root c19root_006c38dfbab3479e07e4 --stage after --arm F --out "$C22_DEMO/after" --meter "$C22_DEMO/meter"
```

For persistent use, import `Workspaces` or run `.venv/bin/python -m research.cycle22 session --meter "$C22_DEMO/meter"`. The session reads one JSON object per line, returning an `ok` field and either `value` or a typed error. Start with `replace` and the same raw request fields. The returned tickets are valid until their partition or native prefix changes.

| Operation | Additional fields | Result |
|---|---|---|
| replace | state, rays, arm, policy, optional steps or initial query list | Atomically published partition tickets |
| tickets | None | Current tickets |
| inspect | ticket | Full group and native result records |
| read | ticket, queries | Ordered native readouts and cache-hit flag |
| advance | ticket, steps up to 64 | New authoritative ticket |
| export | snapshot, path | Writes a validated snapshot outside source checkouts |
| history | snapshot, queries | Historical selection from the serialized queues |
| restore | path, identity, snapshot, queries | Validates expected identity, reads and registers explicit history |
| close | None | Ends the session and closes processes |

This Python example uses a previously unrequested exposure query and then reads the same snapshot explicitly from disk. [Resident API](../../research/cycle22/resident.py) · [Recorded interface checks](../../artifacts/cycle22/verification/cli.json)

```bash
.venv/bin/python - <<'PY'
import os
from pathlib import Path
from research.cycle22.__main__ import default_request
from research.cycle22.baseline import Meter
from research.cycle22.resident import Workspaces

base = Path(os.environ["C22_DEMO"])
req = default_request("root_development_mixed", "before", "F", "P2")
with Workspaces(Meter(base / "meter", "demo")) as host:
    ticket, = host.replace(req["state"], [("b", "k")], initial=[f"(State {req['state']['id']})"])
    scope, state, _ = host.capture(ticket)
    query = next(q.term for q in scope.probes if q.kind == "KingExposed")
    first, hit = host.read(ticket, [query])
    assert first[0]["answer"] and not hit
    assert host.read(ticket, [query])[1]
    path = base / "demo-snapshot.json"
    host.export(ticket.native.snapshot, path)
    rows = host.restore(path, state["identity"], ticket.native.snapshot, [query])
    assert rows[0]["answer"] == first[0]["answer"]
PY
```

For a full replay use a fresh external output on a volume with sufficient space. The cohort, configuration and split are already committed. `study` scores the fixed panels without rerunning selection. The parity step needs the Cycle 21 raw evidence at the path recorded by its published manifest. The compact path above uses tracked data only. [Full study](../../research/cycle22/study.py) · [Registered jobs](../../artifacts/cycle22/registration/jobs.json)

```bash
export C22_OUT="$(mktemp -d /data/c22-replay-XXXXXXXX)"
.venv/bin/python -m research.cycle22.replay
.venv/bin/python -m research.cycle22.losses
.venv/bin/python - <<'PY'
from research.cycle22.baseline import ART, OUT, Meter
from research.cycle22.study import study
from research.cycle22.controls import run as controls
from research.cycle22.reference import historical
from research.cycle22.lifecycle import run as lifecycle
from pln_chess.common import read_json

quota = read_json(ART / "decision/freeze.json")["per_ray"]
study("development", quota)
study("held", quota)
controls(OUT / "controls", Meter(OUT / "meter", "controls"))
historical(OUT / "partial-reference/historical.json")
lifecycle(OUT / "lifecycle", Meter(OUT / "meter", "lifecycle"))
PY
.venv/bin/python -m research.cycle22.performance
```

For the full historical gate, restore the historical Cycle 14 inputs and start from a clean source checkout. The gate runs all tests, 206 legal shards, canonical proof comparisons and the inherited controls. To reproduce the recorded source identity check out the scientific commit identified by the freeze first. The inherited runner retains its original Cycle 15 scope label. The source_head field, command receipts and byte-hashed freeze identify the actual Cycle 22 execution. [Frozen scientific source](../../artifacts/cycle22/verification/source.json) · [Preservation results](../../artifacts/cycle22/verification/preservation.json)

```bash
C20_TEST_METER="$C22_OUT/inherited-c20-meter" C21_TEST_METER="$C22_OUT/inherited-c21-meter" C22_TEST_METER="$C22_OUT/meter" \
  .venv/bin/python -m scripts.cycle15_preservation --out "$C22_OUT/preservation" --source "$PWD" --workers 6
```

Bulk evidence is stored in checksummed local tar packs. Restore the complete inventory into a new directory and verify every file with the established transport. [Pack inventory](../../publication/cycle22/manifest.json) · [Independent restoration](../../artifacts/cycle22/verification/restoration.json)

```bash
.venv/bin/python -m scripts.cycle15_evidence restore --root "$C22_DEMO/full-restoration" \
  --packs /data/pln-chess-cycle22-evidence/packs --manifest publication/cycle22/manifest.json
```

The publication driver audits every reachable commit prefix, all unique Git objects, allowed paths and credential material. It checks hashes and links, pushes the feature ref via canonical SSH, and compares local Git, a fresh remote Git read and the GitHub API. A sparse checkout fetched from the published remote runs the compact demonstrations with a bulk-data access guard. The final SHA, exact range sizes, clean-checkout result and cumulative research ledger are stored at `/data/pln-chess-cycle22-publication-<final-SHA>/verified.json`. The tracked checksum inventory is `publication/cycle22/content.json`. [Publication driver](../../scripts/cycle22_publish.py)
