"""Public cold request path. Native outputs keep their partition and group identity."""

from pathlib import Path
import time
from pln_chess.common import digest
from research.cycle19.records import record
from .resident import Workspaces


def serve(
    state,
    rays,
    arm,
    policy,
    allowance,
    meter,
    *,
    out=None,
    withhold=(),
    probe_roles=False,
):
    if allowance not in (64, 128):
        raise ValueError("Expected registered per-ray allowance")
    begin = time.perf_counter()
    cpu = time.thread_time()
    results = []
    costs = []
    with Workspaces(meter) as host:
        tickets = host.replace(
            state, rays, arm, policy, withhold=withhold, probe_roles=probe_roles
        )
        for t in tickets:
            scope, s, frame = host.capture(t)
            goal = allowance * len(scope.workspace.rays)
            checkpoints = []
            while True:
                checkpoints.append(
                    dict(
                        selected=s["selected_steps"],
                        pending=len(s["queues"][0]),
                        receipt=s["native_receipt"],
                        snapshot=s["snapshot"],
                        parent=s["parent"],
                        payload=digest(frame["stdout"]),
                    )
                )
                if not s["queues"][0] or s["selected_steps"] >= goal:
                    break
                t = host.advance(t, min(64, goal - s["selected_steps"]))
                scope, s, frame = host.capture(t)
            g = host.active[t.group]
            row = host.result(t)
            row["checkpoints"] = checkpoints
            row["inputs"] = s["inputs"]
            if out is not None:
                host.export(
                    s["snapshot"], Path(out) / "snapshots" / (t.group + ".json")
                )
            native = g.owner.current[t.group].live
            costs.append(
                dict(
                    startup=native.start_cost,
                    last_frame=native.last_cost,
                    frames=[digest(f) for f in native.frames],
                    input_bytes=sum(f["input_bytes"] for f in native.frames),
                    output_bytes=sum(f["output_bytes"] for f in native.frames),
                )
            )
            results.append(row)
    result = dict(
        state=state["id"],
        actor=state["actor"],
        arm=arm,
        policy=policy,
        allowance=allowance,
        status="complete",
        groups=results,
        costs=costs,
        host_cpu=time.thread_time() - cpu,
    )
    if out is not None:
        record(Path(out) / "native.json", result)
    result["wall"] = time.perf_counter() - begin
    return result
