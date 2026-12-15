# Reproduction

Run these commands from the branch checkout with the installed project environment. The compact examples use tracked fixtures, structural manifests and the published learned rule values. The continuation command checks a later derived Attack in the same live process, an early unknown at an older prefix, an observation correction, stale-ticket rejection, disk restoration and an explicit historical read. The diagnostic command starts from the crossing input and follows its actual native queues to exhaustion. [Native interface](../../research/cycle21/__main__.py) · [Verification code](../../research/cycle21/checks.py)

```bash
export PLN_CHESS_ROOT="$PWD" PYTHONPATH="$PWD/src:$PWD"
C21_DEMO=$(mktemp -d)
.venv/bin/python -c 'from pln_chess.pln import Runtime; Runtime().verify()'
.venv/bin/python -m research.cycle21 continuation --out "$C21_DEMO/continuation" --meter "$C21_DEMO/meter"
.venv/bin/python -m research.cycle21 diagnose --out "$C21_DEMO/diagnose" --meter "$C21_DEMO/meter"
.venv/bin/python -m research.cycle21 evaluate --case 30 --arm D-AB --policy selected --out "$C21_DEMO/evaluate" --meter "$C21_DEMO/meter"
```

The `policy` command returns scoped native results. The `evaluate` command also scores the returned decisions independently. The `build` command prints the ordered inputs, query definitions and observation lineage. The `session` command reads newline-delimited JSON and flushes one JSON reply for each operation. Its `replace` operation accepts a map of names to registered case/arm pairs. Use the returned ticket in `read` and `advance`. Use the snapshot identity in `history`, `export` and `restore`. A `model` or `observation` field on a replacement checks the complete set of affected names. [CLI](../../research/cycle21/__main__.py) · [Owner API](../../research/cycle21/owner.py)

The complete comparison requires the historical evidence roots named by the Cycle 19 and Cycle 20 manifests. The inherited legal gate also requires the restored Cycle 14 inputs. Use an empty evidence directory on a volume with room for native output, legal proofs, packs and their independent restoration. Run the study in order. Timing requires a quiet host. An interrupted attempt stays in the ledger. [Study registration](research-registration.md) · [Resource accounting](../../research/cycle21/meter.py)

```bash
export C21_OUT=$(mktemp -d /data/cycle21-research-XXXXXXXX)
.venv/bin/python -m research.cycle21.replay
.venv/bin/python - <<'PY'
from scripts.cycle21_baseline import ROOT, OUT
from research.cycle21.meter import Ledger
from research.cycle19.anchors import run as anchors
from research.cycle20.controls import run as controls
with Ledger(OUT/'meter','anchors-smoke').files():
    anchors(ROOT,OUT/'anchors')
    controls(OUT/'native-controls')
PY
.venv/bin/python -m research.cycle21.checks compact races evidence source_removal
.venv/bin/python -m research.cycle21.diagnostic
.venv/bin/python -m research.cycle21.study freeze_capacity development baseline-B development-timing selection
.venv/bin/python -m research.cycle21.study holdout adjudicate benchmark
.venv/bin/python - <<'PY'
from scripts.cycle21_baseline import OUT
from research.cycle21.meter import Ledger
from research.cycle21.service_cost import run
from research.cycle21.checks import compact, races
from research.cycle21.analysis import attribution
from research.cycle21.revalidate import run as revalidate
races(OUT/'final-races', Ledger(OUT/'meter','final-integrity'))
compact(OUT/'final-compact', Ledger(OUT/'meter','final-integrity'))
run(OUT/'service-cost', Ledger(OUT/'meter','service-cost'))
attribution(OUT)
revalidate(OUT)
PY
C21_TEST_METER="$C21_OUT/meter" C20_TEST_METER="$C21_OUT/historical-test-meter" \
  .venv/bin/python -m scripts.cycle15_preservation --out "$C21_OUT/preservation" --source "$PWD" --workers 6
```

The full archive can be restored separately using the recorded pack directory. Verification checks the file contents in the new directory. The published-checkout verification reused the installed dependencies and verified the runtime lock. The repository bootstrap script is the separate installation entry point. [Pack inventory](../../publication/cycle21/manifest.json) · [Restore receipt](../../artifacts/cycle21/restoration.json)

```bash
.venv/bin/python -m scripts.cycle15_evidence restore --root "$C21_DEMO/restored" \
  --packs /data/pln-chess-cycle21-evidence/packs --manifest publication/cycle21/manifest.json
```
