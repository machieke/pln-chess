"""Persistent and cold Cycle 23 entry points. Native matching sees the full model."""

from pathlib import Path
from time import perf_counter
from pln_chess.common import digest
from research.cycle19.records import record
from research.cycle22.resident import Workspaces
from .scope import prepare


def workspaces(meter, hook=None):
    return Workspaces(meter, hook, scope_factory=prepare)


def serve(
    state,
    rays,
    arm,
    policy,
    allowance,
    meter,
    *,
    out=None,
    caps=(128, 256),
    withhold=(),
    probe_roles=False,
):
    if allowance not in (64, 128) or tuple(caps) not in ((128, 256), (128, 512)):
        raise ValueError("Unregistered serving configuration")
    begin = perf_counter()
    results = []
    with workspaces(meter) as host:
        tickets = host.replace(
            state,
            rays,
            arm,
            policy,
            caps=caps,
            withhold=withhold,
            probe_roles=probe_roles,
        )
        for t in tickets:
            checkpoints = []
            while True:
                scope, s, frame = host.capture(t)
                checkpoints.append(
                    dict(
                        selected=s["selected_steps"],
                        pending=len(s["queues"][0]),
                        retained=len(s["queues"][1]),
                        receipt=digest(frame),
                        stdout=digest(frame["stdout"]),
                        program=digest(frame["program"]),
                        snapshot=s["snapshot"],
                    )
                )
                remaining = allowance * len(scope.workspace.rays) - s["selected_steps"]
                if not s["queues"][0] or remaining <= 0:
                    break
                t = host.advance(t, min(64, remaining))
            row = host.result(t)
            row.update(checkpoints=checkpoints, input_digest=digest(s["inputs"]))
            if out is not None:
                host.export(
                    t.native.snapshot, Path(out) / "snapshots" / (t.group + ".json")
                )
            results.append(row)
    result = dict(
        state=state["id"],
        actor=state["actor"],
        arm=arm,
        policy=policy,
        allowance=allowance,
        capacities=list(caps),
        status="complete",
        groups=results,
    )
    if out is not None:
        record(Path(out) / "native.json", result)
    result["wall"] = perf_counter() - begin
    return result
