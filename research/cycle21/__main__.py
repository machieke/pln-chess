"""Bounded research CLI. An interactive owner accepts one JSON operation per line."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from pln_chess.common import ROOT, read_json
from research.cycle19.records import external, record
from research.cycle20.observations import build, models
from research.cycle20.state import restore
from .owner import Owner, Ticket
from .policy import run_policy
from .meter import Ledger
from .study import manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "mode",
        choices=(
            "build",
            "policy",
            "session",
            "continuation",
            "diagnose",
            "evaluate",
            "benchmark",
        ),
    )
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--meter", type=Path)
    p.add_argument("--case", type=int, default=30)
    p.add_argument("--arm", choices=("F", "D-AB", "S-AA"), default="D-AB")
    p.add_argument(
        "--policy", choices=("selected", "G", "P2", "L1"), default="selected"
    )
    p.add_argument("--phase", default="interface")
    a = p.parse_args()
    out = external(a.out)
    out.mkdir(parents=True, exist_ok=True)
    meter = Ledger(external(a.meter) if a.meter else out / "meter", a.phase)
    m = manifest()
    case = m["development"][a.case]
    cfg = ROOT / "artifacts/cycle21/decision"

    def workspace(i, arm):
        c = m["development"][i]
        return build(c["state"], c["rays"], models()[arm])

    if a.mode == "build":
        w = workspace(a.case, a.arm)
        result = asdict(w)
    elif a.mode == "continuation":
        from .checks import compact

        result = compact(out, meter)
    elif a.mode == "diagnose":
        from .diagnostic import lab

        result = lab(out, meter, compact=True)
    elif a.mode in ("policy", "evaluate"):
        policy = (
            read_json(cfg / "final.json")["serving"]
            if a.policy == "selected"
            else a.policy
        )
        result = run_policy(
            case,
            a.arm,
            policy,
            read_json(cfg / "capacity.json")["caps"],
            out / "groups",
            meter,
        )
        if a.mode == "evaluate":
            from .study import score

            result = score(result, case["state"])
        record(out / "result.json", result)
    elif a.mode == "benchmark":
        from .study import timing

        for name in ("selection", "capacity"):
            record(
                out / "decision" / (name + ".json"), read_json(cfg / (name + ".json"))
            )
        result = timing(out, "benchmark", meter)
    else:
        with Owner(meter) as owner:
            for line in sys.stdin:
                try:
                    op = json.loads(line)
                    action = op["op"]
                    if action == "replace":
                        loads = {
                            k: workspace(v["case"], v["arm"])
                            for k, v in op["workspaces"].items()
                        }
                        value = {
                            k: asdict(t)
                            for k, t in owner.replace(
                                loads,
                                steps=op.get("steps", 64),
                                caps=tuple(op.get("caps", [128, 256])),
                                model=op.get("model"),
                                observation=op.get("observation"),
                            ).items()
                        }
                    elif action == "ticket":
                        value = asdict(owner.ticket(op["name"]))
                    elif action in ("read", "advance"):
                        t = Ticket(**op["ticket"])
                        value = (
                            owner.read(t, op["queries"])
                            if action == "read"
                            else asdict(owner.advance(t, op["queries"], op["steps"]))
                        )
                    elif action == "history":
                        value = owner.historic(op["snapshot"], op["queries"])[
                            "readouts"
                        ]
                    elif action == "export":
                        owner.export(op["snapshot"], external(Path(op["path"])))
                        value = op["snapshot"]
                    elif action == "restore":
                        w = workspace(op["case"], op["arm"])
                        s = restore(Path(op["path"]), w.identity, op["snapshot"])
                        value = dict(
                            snapshot=s["snapshot"], pending=len(s["queues"][0])
                        )
                    else:
                        raise ValueError("Unknown session operation")
                    print(json.dumps(dict(ok=True, value=value)), flush=True)
                except (KeyError, ValueError, RuntimeError) as e:
                    print(json.dumps(dict(ok=False, error=str(e))), flush=True)
        return
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
