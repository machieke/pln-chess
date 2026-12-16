"""Scoped native request CLI and newline-delimited persistent sessions."""

import argparse, json, sys
from dataclasses import asdict
from pathlib import Path
from pln_chess.common import digest, read_json
from pln_chess.pln import Runtime
from research.cycle19.records import record, external
from research.cycle21.owner import Ticket
from research.cycle21.registration import groups
from .baseline import ART, Meter
from .exposure import prepare
from .resident import ScopedTicket, Workspaces
from .service import serve


def default_request(root, stage, arm, policy):
    r = next(
        r
        for r in read_json(ART / "registration/roots.json")["roots"]
        if r["id"] == root
    )
    return dict(state=r[stage], rays=r["rays"], arm=arm, policy=policy)


def compact(out, meter):
    from .controls import run as controls
    from .lifecycle import run as lifecycle
    from .losses import run as diagnosis

    cfg = read_json(ART / "decision/freeze.json")
    c = controls(out / "controls", meter, compact=True)
    life = lifecycle(out / "lifecycle", meter)
    d = diagnosis(out / "losses", meter, compact=True)
    roots = read_json(ART / "registration/roots.json")["roots"]
    r = next(
        r for r in roots if r["split"] == "development" and r["population"] == "archive"
    )
    natural = {}
    for stage in ("before", "after"):
        a = serve(
            r[stage], r["rays"], "F", "P2", cfg["per_ray"], meter, out=out / stage
        )
        natural[stage] = [
            dict(
                rays=g["rays"],
                decisions=[
                    (q["term"], q["answer"], q["contrary_answer"]) for q in g["records"]
                ],
                native_outputs=[p["payload"] for p in g["checkpoints"]],
            )
            for g in a["groups"]
        ]
    signature = dict(
        config=cfg["per_ray"],
        natural=natural,
        controls=c["checks"],
        scopes={
            k: [
                [
                    (p["term"], p["classification"], p["answer"], p["contrary_answer"])
                    for p in g["records"]
                ]
                for g in v
            ]
            for k, v in c["examples"].items()
        },
        lifecycle=life["passed"],
        retained_pair_race=life["evidence"]["retained_pair_race"]["native_stdout"],
        live_stdout=[
            digest(f["stdout"])
            for f in read_json(out / "lifecycle/derived-frames.json")
        ],
        residual=[
            dict(case=p["case"], arm=p["arm"], query=p["query"], traces=p["traces"])
            for p in d["rows"]
        ],
    )
    return record(
        out / "compact.json",
        dict(passed=True, signature=digest(signature), science=signature),
    )


def session(meter):
    with Workspaces(meter) as host:
        for line in sys.stdin:
            try:
                request = json.loads(line)
                op = request.pop("op")
                if "ticket" in request:
                    args = request.pop("ticket")
                    t = ScopedTicket(**dict(args, native=Ticket(**args["native"])))
                if op == "replace":
                    value = [asdict(t) for t in host.replace(**request)]
                elif op == "tickets":
                    value = [asdict(t) for t in host.tickets()]
                elif op == "inspect":
                    value = host.result(t)
                elif op == "read":
                    rows, hit = host.read(t, request["queries"])
                    value = dict(readouts=rows, cache_hit=hit)
                elif op == "advance":
                    value = asdict(host.advance(t, request["steps"]))
                elif op == "export":
                    host.export(request["snapshot"], external(Path(request["path"])))
                    value = dict(saved=True)
                elif op == "history":
                    value = host.historic(**request)
                elif op == "restore":
                    value = host.restore(**request)
                elif op == "close":
                    return
                else:
                    raise ValueError("Unknown session operation")
                print(json.dumps(dict(ok=True, value=value)), flush=True)
            except (ValueError, TypeError, KeyError, OSError, RuntimeError) as e:
                print(
                    json.dumps(dict(ok=False, error=type(e).__name__, reason=str(e))),
                    flush=True,
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "run", "session", "compact"])
    parser.add_argument("--root", default="root_development_mixed")
    parser.add_argument("--stage", choices=("before", "after"), default="before")
    parser.add_argument("--arm", choices=("F", "D-AB", "S-AA"), default="F")
    parser.add_argument("--policy", choices=("L1", "P2"), default="P2")
    parser.add_argument(
        "--request", type=Path, help="JSON object with state, rays, arm and policy"
    )
    parser.add_argument("--out", type=Path)
    parser.add_argument("--meter", type=Path)
    parser.add_argument("--phase", default="interactive")
    args = parser.parse_args()
    Runtime().verify()
    if args.command == "session":
        if not args.meter:
            parser.error("session requires --meter")
        return session(Meter(external(args.meter), args.phase))
    req = (
        read_json(args.request)
        if args.request
        else default_request(args.root, args.stage, args.arm, args.policy)
    )
    if args.command == "build":
        built = []
        for group in groups(req["rays"], req["policy"]):
            s = prepare(req["state"], group, req["arm"])
            built.append(
                dict(
                    scope=s.key,
                    generation=asdict(s.workspace.identity),
                    rays=group,
                    probes=[asdict(q) for q in s.probes],
                    facts=[asdict(f) for f in s.workspace.facts],
                    rules=[asdict(f) for f in s.workspace.rules],
                )
            )
        print(json.dumps(built))
        return
    if not args.out or not args.meter:
        parser.error("run and compact require --out and --meter")
    out = external(args.out)
    meter = Meter(external(args.meter), args.phase)
    if out.exists() and any(out.iterdir()):
        raise ValueError("Choose an empty output directory")
    if args.command == "compact":
        r = compact(out, meter)
        print(json.dumps(dict(passed=r["passed"], signature=r["signature"])))
        return
    result = serve(
        **req,
        allowance=read_json(ART / "decision/freeze.json")["per_ray"],
        meter=meter,
        out=out,
    )
    print(
        json.dumps(
            dict(
                state=result["state"],
                records=str(out / "native.json"),
                wall=result["wall"],
            )
        )
    )


if __name__ == "__main__":
    main()
