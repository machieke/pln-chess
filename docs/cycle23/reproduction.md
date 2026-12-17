# Reproduce Cycle 23

Use the feature branch `cycle23-native-path-length-transfer`. Use the repository's pinned Python 3.12.12, python-chess, SWI-Prolog 10.0.1 and PeTTa installation. Set the project paths in the checkout. The learned components, raw examples, expected decisions and historical replay targets for the compact command are all tracked. [Runtime lock](../../configs/runtime-lock.json) · [Registered inputs](../../artifacts/cycle23/registration/cohort.json)

```bash
export PLN_CHESS_ROOT="$PWD" PYTHONPATH="$PWD/src:$PWD"
export C23_DEMO="$(mktemp -d)"
.venv/bin/python -m research.cycle23 model --arm L3-D > "$C23_DEMO/model.json"
.venv/bin/python -m research.cycle23 build --arm S3 --policy P2 > "$C23_DEMO/inputs.json"
.venv/bin/python -m research.cycle23 run --arm L3-D --policy P2 \
  --meter "$C23_DEMO/meter" --out "$C23_DEMO/run"
.venv/bin/python -m research.cycle23 learning \
  --meter "$C23_DEMO/meter" --out "$C23_DEMO/learning"
.venv/bin/python -m research.cycle23 compact \
  --meter "$C23_DEMO/meter" --out "$C23_DEMO/compact"
```

The compact command compares a stable signature covering both path lengths, frozen/supplied/learned arms, obstruction, ambiguity, mixed-source attribution, before/after states, original and corrected fits, stale tickets, resident exposure, disk restoration and a fresh historical native replay. A raw run writes `native.json` with source-specific and shared query records, and exports each final group snapshot. An archived run accepts `--root` and `--stage before|after`. The two learned arms reuse the identical new component. [Expected signature](../../artifacts/cycle23/witnesses/compact.json) · [CLI](../../research/cycle23/__main__.py)

## A raw request and a resident session

For an explicit raw workload, write a JSON object containing only `state` and `rays` and pass its filename with `--request`. This example creates a mixed-length raw request and a session stream.

```bash
.venv/bin/python - <<'PY'
import json, os
from pathlib import Path
from research.cycle23.controls import fixture, MIXED
out = Path(os.environ["C23_DEMO"])
req = dict(state=fixture("OEE"), rays=MIXED)
(out / "request.json").write_text(json.dumps(req))
ops = [dict(op="replace", **req, arm="L3-D", policy="P2"),
       dict(op="tickets"), dict(op="close")]
(out / "session.jsonl").write_text("".join(json.dumps(op) + "\n" for op in ops))
PY
.venv/bin/python -m research.cycle23 run --request "$C23_DEMO/request.json" \
  --meter "$C23_DEMO/meter" --out "$C23_DEMO/mixed"
.venv/bin/python -m research.cycle23 session --meter "$C23_DEMO/meter" < "$C23_DEMO/session.jsonl"
```

The session returns one JSON response per operation except close. Use the complete ticket object returned by replace or advance. The available operations are replace, tickets, inspect, read, advance, export, restore, history and close. Replace accepts state, rays, arm and policy. Inspect takes a ticket. Read also takes a list of ground queries. Advance takes steps in 1–64. Export takes a snapshot identifier and path. Restore takes the path, expected identity, snapshot and queries. History takes the snapshot and queries. Replacement or continuation can invalidate a previously served ticket. The interface check exercises these commands on a live process. [Session receipt](../../artifacts/cycle23/verification/interfaces.json)

Python callers can use the same persistent service directly. Provide the arm explicitly when replacing a partition.

```python
from pathlib import Path
import os
from research.cycle23.baseline import Meter
from research.cycle23.controls import fixture, PRIMARY
from research.cycle23.service import workspaces

out = Path(os.environ["C23_DEMO"])
state = fixture()
with workspaces(Meter(out / "meter", "demo")) as host:
    ticket, = host.replace(state, PRIMARY, "L3-D", initial=[f"(State {state['id']})"])
    scope, snapshot, _ = host.capture(ticket)
    query = next(q.term for q in scope.probes if q.kind == "KingExposed")
    first, hit = host.read(ticket, [query])
    assert first[0]["answer"] and not hit
    assert host.read(ticket, [query])[1]
    path = out / "restored-prefix.json"
    host.export(ticket.native.snapshot, path)
    assert host.restore(path, snapshot["identity"], ticket.native.snapshot, [query])[0]["answer"] == first[0]["answer"]
```

## Full evidence and preservation

The external packs contain all fresh primary native outputs and snapshots, research ledger frames, original and corrected generations, the historical command receipts and legal proof comparisons. The full historical run uses an isolated checkout of scientific commit `6f0b4aed0d9e658f9abeb47b5a75a722e4e86444` with the Cycle 14 evidence restored and verified. Each new research run needs fresh output and meter paths. For the historical native replay, the original Cycle 22 pack contents must also be available at the path recorded by its manifest. [Fresh serial replay](../../research/cycle23/replay.py) · [Full study driver](../../research/cycle23/study.py)

```bash
.venv/bin/python -m scripts.cycle15_evidence restore \
  --root "$C23_DEMO/restored" --packs /data/pln-chess-cycle23-evidence/packs \
  --manifest publication/cycle23/manifest.json
C20_TEST_METER="$C23_DEMO/c20-meter" C21_TEST_METER="$C23_DEMO/c21-meter" \
C22_TEST_METER="$C23_DEMO/c22-meter" C23_TEST_METER="$C23_DEMO/meter" \
  .venv/bin/python -m scripts.cycle15_preservation --out "$C23_DEMO/legal" --source "$PWD" --workers 6
```

The publication driver checks the full object range and credential patterns, pushes the feature ref, verifies the GitHub API and a fresh Git ref read, fetches the published branch into a new checkout and reruns the compact workflow with bulk archive access blocked. It verifies reused installed dependencies and writes the final SHA, cumulative resources and checkout receipt to `/data/pln-chess-cycle23-publication-<SHA>/verified.json`. [Publication driver](../../scripts/cycle23_publish.py) · [Tracked content checksums](../../publication/cycle23/content.json)
