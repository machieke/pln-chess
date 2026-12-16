"""Serial, alternating cold policy pairs with resident serving costs."""

import json
from statistics import median
import time, os, platform
from pln_chess.common import read_json
from research.cycle19.records import record
from research.cycle21.meter import FIELDS
from .baseline import ART, OUT, Meter
from .resident import Workspaces
from .service import serve
from .study import roots, compare


def measured(meter, op):
    with meter.connect() as db:
        mark = db.execute("select coalesce(max(id),0) from attempts").fetchone()[0]
    start = time.perf_counter()
    cpu = time.thread_time()
    value = op()
    wall = time.perf_counter() - start
    host = time.thread_time() - cpu
    with meter.connect() as db:
        rows = db.execute(
            "select details,"
            + ",".join(FIELDS)
            + " from attempts where id>? and phase=?",
            (mark, meter.phase),
        ).fetchall()
    details = [json.loads(r[0]) for r in rows]
    return value, dict(
        wall=wall,
        host_cpu=host,
        resources={k: sum(r[i + 1] for r in rows) for i, k in enumerate(FIELDS)},
        rss_kib=max((d.get("rss", 0) or 0 for d in details), default=0),
        input_bytes=sum(d.get("input_bytes", 0) for d in details),
        output_bytes=sum(d.get("output_bytes", 0) for d in details),
        native_wall=sum(d.get("wall", 0) for d in details),
    )


def decisions(v):
    return dict(
        rows=[
            dict(**r, scope=g["rays"], receipt=g["receipt"])
            for g in v["groups"]
            for r in g["records"]
        ]
    )


def run():
    out = OUT / "performance"
    meter = Meter(OUT / "meter", "performance")
    cohort = roots("held")
    cases = [r for r in cohort if r["population"] == "archive"][:4] + [
        r for r in cohort if r["population"] == "constructed"
    ][:2]
    quota = read_json(ART / "decision/freeze.json")["per_ray"]
    samples = []
    for i, r in enumerate(cases):
        arm = ("F", "D-AB")[i % 2]
        for rep in range(5):
            p = out / r["id"] / str(rep)
            if (p / "sample.json").exists():
                samples.append(read_json(p / "sample.json"))
                continue
            outputs = {}
            timings = {}
            for policy in ("L1", "P2") if rep % 2 == 0 else ("P2", "L1"):
                outputs[policy], timings[policy] = measured(
                    meter,
                    lambda: serve(
                        r["after"], r["rays"], arm, policy, quota, meter, out=p / policy
                    ),
                )
            comparisons = compare(decisions(outputs["L1"]), decisions(outputs["P2"]))
            with Workspaces(meter) as host:
                ts = host.replace(
                    r["after"], r["rays"], arm, initial=[f"(State {r['after']['id']})"]
                )
                t = next(
                    t
                    for t in ts
                    if tuple(r["primary"]) in host.capture(t)[0].workspace.rays
                )
                scope = host.capture(t)[0]
                q = next(q.term for q in scope.probes if q.kind == "KingExposed")
                (rows, hit), timings["resident"] = measured(
                    meter, lambda: host.read(t, [q])
                )
                (cached, hit2), timings["cache"] = measured(
                    meter, lambda: host.read(t, [q])
                )
                assert not hit and hit2 and cached == rows
                _, timings["reconstruction"] = measured(
                    meter, lambda: host.replace(r["before"], r["rays"], arm)
                )
            samples.append(
                record(
                    p / "sample.json",
                    dict(
                        root=r["id"],
                        population=r["population"],
                        arm=arm,
                        rep=rep,
                        timings=timings,
                        matched=all(v["left"] == v["right"] for v in comparisons),
                        comparison=comparisons,
                        later_answer=rows[0]["answer"],
                    ),
                )
            )
    groups = {}
    for name in ("archive", "constructed", "all"):
        rows = [s for s in samples if s["population"] == name or name == "all"]
        same = [s for s in rows if s["matched"]]
        groups[name] = dict(
            pairs=len(rows),
            matched=len(same),
            median_ratio=median(
                s["timings"]["P2"]["wall"] / s["timings"]["L1"]["wall"] for s in same
            )
            if same
            else None,
            median_wall={
                k: median(s["timings"][k]["wall"] for s in rows)
                for k in ("L1", "P2", "resident", "cache", "reconstruction")
            },
        )
    return record(
        out / "summary.json",
        dict(
            samples=samples,
            groups=groups,
            environment=dict(
                os=platform.platform(),
                cpus=os.cpu_count(),
                exclusive=False,
                hostname=platform.node(),
            ),
        ),
    )


if __name__ == "__main__":
    run()
