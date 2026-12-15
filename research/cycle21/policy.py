"""One authoritative group per ray. No evaluation labels enter this module."""

from dataclasses import asdict, replace
from pathlib import Path
import time
from pln_chess.common import digest, read_json
from research.cycle16.experiments import channel
from research.cycle19.records import record
from research.cycle20.observations import build, models, COMBINED
from research.cycle20.native import fresh_input
from .registration import groups
from .transport import Resident

VERSION = "cycle21-structural-v1"


def classification(pos, neg):
    p, n = channel(pos), channel(neg)
    return (
        "conflicting"
        if p and n
        else "supported-positive"
        if p
        else "supported-negative"
        if n
        else "unknown"
    )


def targets(w, readouts):
    if [q["query"] for q in readouts] != w.queries:
        raise ValueError("Query order changed")
    rows = []
    for i, ray in enumerate(w.rays):
        clear, attack, contrary = readouts[3 * i : 3 * i + 3]
        for kind, pos, neg in [("Clear", clear, None), ("Attack", attack, contrary)]:
            p = pos["answer"]
            n = neg["answer"] if neg else None
            rows.append(
                dict(
                    ray=list(ray),
                    target=kind,
                    query=pos["query"],
                    contrary_query=neg["query"] if neg else None,
                    answer=p,
                    contrary=n,
                    classification=classification(p, n),
                )
            )
    return rows


def key(w, caps, steps):
    inputs, _ = fresh_input(w.facts, w.rules)
    return digest(
        [
            VERSION,
            "resident-ordered-64",
            asdict(w.identity),
            inputs,
            w.queries,
            caps,
            steps,
        ]
    )


def checkpoint(w, r, allowance, delta, cost):
    s = r["state"]
    return dict(
        allowance=allowance,
        requested_chunk=delta,
        actual_chunk=len(r["selected"]),
        selected=s["selected_steps"],
        pending=len(s["queues"][0]),
        retained=len(s["queues"][1]),
        snapshot=s["snapshot"],
        parent=s["parent"],
        receipt=s["native_receipt"],
        completion=s["completion"],
        targets=targets(w, r["readouts"]),
        cost=cost,
        parse_seconds=r["parse_seconds"],
    )


def execute(w, caps, allowance, directory, meter):
    directory = Path(directory)
    checkpoints = []
    begin = time.perf_counter()
    cpu = time.thread_time()
    requested = 0
    r = None
    with Resident(meter) as live:
        while requested < allowance:
            steps = min(64, allowance - requested)
            if r is not None:
                r = live.advance(w.identity, r["state"]["snapshot"], w.queries, steps)
            else:
                r = live.load(
                    w,
                    w.queries,
                    replace(COMBINED, steps=steps, tasks=caps[0], beliefs=caps[1]),
                )
            requested += steps
            cp = checkpoint(w, r, requested, steps, live.last_cost)
            saved = time.perf_counter()
            record(directory / f"{requested}.json", r["state"])
            cp["snapshot_persist_seconds"] = time.perf_counter() - saved
            checkpoints.append(cp)
            if not cp["pending"]:
                break
    return record(
        directory / "result.json",
        dict(
            schema=VERSION,
            identity=asdict(w.identity),
            inputs=r["state"]["inputs"],
            rays=w.rays,
            queries=w.queries,
            capacities=caps,
            allowance=allowance,
            checkpoints=checkpoints,
            status="executed",
            startup=live.start_cost,
            wall=time.perf_counter() - begin,
            host_cpu=time.thread_time() - cpu,
        ),
    )


def run_policy(case, arm, policy, caps, directory, meter, *, reuse=True):
    begin = time.perf_counter()
    directory = Path(directory)
    rows = []
    results = {}
    construction = 0
    for g in groups(case["rays"], policy):
        t = time.perf_counter()
        w = build(case["state"], g, models()[arm])
        allowance = 64 * len(g)
        job = key(w, caps, allowance)
        construction += time.perf_counter() - t
        dest = directory / job
        hit = reuse and (dest / "result.json").is_file()
        if hit:
            r = read_json(dest / "result.json")
            meter.event("group-reuse", job=job)
        else:
            r = execute(w, caps, allowance, dest, meter)
        cp = r["checkpoints"][-1]
        results[job] = dict(
            scope=w.rays,
            generation=asdict(w.identity),
            inputs=digest(r["inputs"]),
            caps=caps,
            allowance=allowance,
            selected=cp["selected"],
            pending=cp["pending"],
            retained=cp["retained"],
            snapshot=cp["snapshot"],
            receipt=cp["receipt"],
            checkpoints=[v["receipt"] for v in r["checkpoints"]],
            reused=hit,
            execution=r["status"],
            native_cpu=r["startup"]["cpu"]
            + sum(v["cost"]["cpu"] for v in r["checkpoints"]),
            rss=max(v["cost"]["rss"] for v in r["checkpoints"]),
            native_wall=r["startup"]["wall"]
            + sum(v["cost"]["wall"] for v in r["checkpoints"]),
            parse=sum(v["parse_seconds"] for v in r["checkpoints"]),
            persistence=sum(
                v["cost"]["persist_seconds"] + v["snapshot_persist_seconds"]
                for v in r["checkpoints"]
            ),
            wall=r["wall"],
        )
        rows.extend(dict(**t, group=job) for t in cp["targets"])
    return dict(
        policy=policy,
        version=VERSION,
        state=case["state"]["id"],
        arm=arm,
        size=len(case["rays"]),
        population=case["population"],
        groups=results,
        targets=rows,
        status="executed",
        allowance=64 * len(case["rays"]),
        construction=construction,
        wall=time.perf_counter() - begin,
    )
