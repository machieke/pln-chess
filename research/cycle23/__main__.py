"""Inspect a composite, run a raw request, or use a resident JSON-lines session."""

import argparse, json, sys
from dataclasses import asdict
from pathlib import Path
from pln_chess.common import read_json
from pln_chess.pln import Runtime
from research.cycle19.records import external
from research.cycle21.owner import Ticket
from research.cycle21.registration import groups
from research.cycle22.resident import ScopedTicket
from .baseline import ART, Meter
from .model import ARMS, model
from .scope import prepare
from .service import workspaces, serve


def session(meter):
    with workspaces(meter) as host:
        for line in sys.stdin:
            try:
                req = json.loads(line)
                op = req.pop("op")
                if op in ("read", "advance", "inspect"):
                    t = req.pop("ticket")
                    ticket = ScopedTicket(**dict(t, native=Ticket(**t["native"])))
                if op == "replace":
                    req.setdefault("arm", "L3-D")
                    value = [asdict(t) for t in host.replace(**req)]
                elif op == "tickets":
                    value = [asdict(t) for t in host.tickets()]
                elif op == "inspect":
                    value = host.result(ticket)
                elif op == "read":
                    rows, hit = host.read(ticket, req["queries"])
                    value = dict(readouts=rows, cache_hit=hit)
                elif op == "advance":
                    value = asdict(host.advance(ticket, req["steps"]))
                elif op == "export":
                    host.export(req["snapshot"], external(Path(req["path"])))
                    value = dict(saved=True)
                elif op == "restore":
                    value = host.restore(**req)
                elif op == "history":
                    value = host.historic(**req)
                elif op == "close":
                    return
                else:
                    raise ValueError("Unknown session operation")
                print(json.dumps(dict(ok=True, value=value)), flush=True)
            except (TypeError, KeyError, ValueError, OSError, RuntimeError) as error:
                print(
                    json.dumps(
                        dict(ok=False, error=type(error).__name__, reason=str(error))
                    ),
                    flush=True,
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["model", "build", "run", "session", "learning", "compact"]
    )
    parser.add_argument(
        "--arm", choices=(*ARMS, "prior", "refit", "all-supplied"), default="L3-D"
    )
    parser.add_argument("--policy", choices=["L1", "P2"], default="P2")
    parser.add_argument(
        "--request", type=Path, help="Raw JSON containing state and rays"
    )
    parser.add_argument(
        "--root", help="Registered archived game root (default first development game)"
    )
    parser.add_argument("--stage", choices=["before", "after"], default="before")
    parser.add_argument("--meter", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--phase", default="interactive")
    args = parser.parse_args()
    Runtime().verify()
    if args.command == "model":
        m = model(args.arm)
        print(json.dumps(dict(version=m.version, manifest=m.manifest)))
        return
    if args.command in ("build", "run"):
        if args.request:
            req = read_json(args.request)
            if set(req) != {"state", "rays"}:
                raise ValueError("Expected state and rays")
        else:
            roots = read_json(ART / "registration/cohort.json")["roots"]
            root = next(r for r in roots if args.root is None or r["id"] == args.root)
            req = dict(state=root[args.stage], rays=root["rays"])
        if args.command == "build":
            scopes = [
                prepare(req["state"], g, args.arm)
                for g in groups(req["rays"], args.policy)
            ]
            print(json.dumps([asdict(s) for s in scopes]))
            return
    if not args.meter:
        parser.error("Execution requires --meter")
    meter = Meter(external(args.meter), args.phase)
    if args.command == "session":
        return session(meter)
    if not args.out:
        parser.error("Execution requires --out")
    out = external(args.out)
    if out.exists() and any(out.iterdir()):
        raise ValueError("Choose an empty output directory")
    if args.command == "learning":
        from .learning import learning_run

        learned, refit, _ = learning_run(out, meter)
        value = dict(full=learned["generation"], refit=refit["generation"])
    elif args.command == "compact":
        from .compact import run

        value = run(out, meter)
        value = dict(passed=value["passed"], signature=value["signature"])
    else:
        cfg = read_json(ART / "decision/freeze.json")
        raw = serve(
            **req,
            arm=args.arm,
            policy=args.policy,
            allowance=cfg["per_ray"],
            meter=meter,
            out=out,
            caps=(128, cfg["beliefs"]),
        )
        value = dict(state=raw["state"], result=str(out / "native.json"))
    print(json.dumps(value))


if __name__ == "__main__":
    main()
