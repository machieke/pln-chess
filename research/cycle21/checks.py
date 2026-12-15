"""Deterministic native races, raw generation replacement, and evidence controls."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from itertools import product
from pathlib import Path
from threading import Event
import os
import signal
import time
from pln_chess.common import ROOT, read_json, digest
from research.cycle19.records import record
from research.cycle19.measurements import matrix, transformed
from research.cycle20.native import derive, resume
from research.cycle20.observations import models, fixture, build, COMBINED
from research.cycle20.demonstrations import corrected
from research.cycle20.state import restore
from .owner import Owner, Stale
from .policy import targets
from .transport import FileRunner
from .replay import raw


def reject(fn, errors=(ValueError,)):
    try:
        fn()
    except errors:
        return True
    raise AssertionError("Expected operation to be rejected")


def science(result):
    trace, queues, channels = raw(result["receipt"])
    return trace, queues, channels


def compact(out, meter):
    s, rays = fixture()
    w = build(s, rays, models()["D-AB"])
    ref = FileRunner(meter)
    with Owner(meter) as owner:
        t = owner.replace(
            {"cross": w}, steps=64, initial_queries={"cross": [w.queries[0]]}
        )["cross"]
        e = owner.current["cross"]
        pid = e.live.proc.pid
        first = e.live.frames[0]
        early, _ = owner.read(t, w.queries)
        assert owner.read(t, w.queries) == (early, True)
        t2 = owner.advance(t, w.queries, 64)
        last = e.live.frames[-1]
        lateq = [
            w.queries[4],
            w.queries[5],
            "(Attack absent missing elsewhere)",
            w.queries[4],
        ]
        later, hit = owner.read(t2, lateq)
        read = e.live.frames[-1]
        assert (
            not hit
            and later[0]["answer"]
            and later[2]["answer"] is None
            and later[3] == later[0]
        )
        assert (
            "PLN.Derive" not in read["program"] and "(c20tasks)" not in read["program"]
        )
        full = derive(
            w.facts,
            w.rules,
            w.queries,
            w.identity,
            replace(COMBINED, steps=128),
            reasoner=ref,
        )
        a, b, c = raw(full["receipt"])
        x, _, _ = raw(first)
        y, z, q = raw(last)
        assert x + y == a and b == z and q == c
        final, _ = owner.read(t2, w.queries)
        gains = [
            b["query"]
            for a, b in zip(early, final)
            if a["answer"] is None and b["answer"]
        ]
        assert (
            gains
            and reject(lambda: owner.read(t, w.queries))
            and reject(lambda: owner.advance(t2, w.queries, 1, capacities=(256, 512)))
        )
        # A separate load asks only one observation. Its first late read requests an unseen derived predicate.
        local = build(s, [("rowrook", "rowtarget")], models()["D-AB"])
        lt = owner.replace(
            {"late": local}, initial_queries={"late": ["(State " + s["id"] + ")"]}
        )["late"]
        newrows, _ = owner.read(lt, [local.queries[1], local.queries[2]])
        le = owner.current["late"]
        assert newrows[0]["answer"] and not newrows[1]["answer"]
        late_frames = list(le.live.frames)
        owner.export(t.snapshot, out / "early.json")
        saved = restore(out / "early.json", w.identity, t.snapshot)
        restored = resume(saved, w.identity, t.snapshot, w.queries, reasoner=ref)
        assert [x["answer"] for x in restored["readouts"]] == [
            x["answer"] for x in early
        ]
        corrected_w = build(corrected(s, "occupied"), rays, models()["D-AB"])
        newer = owner.replace({"cross": corrected_w})["cross"]
        assert reject(lambda: owner.read(t2, w.queries)) and owner.ticket("late") == lt
        historical = owner.historic(t.snapshot, w.queries)
        assert (
            historical["state"]["queues"] == saved["queues"]
            and raw(historical["receipt"])[2] == raw(restored["receipt"])[2]
        )
        frames = [first, last, read, *late_frames]
    assert not Path(f"/proc/{pid}").exists()
    record(out / "frames.json", frames)
    return record(
        out / "verified.json",
        dict(
            passed=True,
            initial=asdict(t),
            continued=asdict(t2),
            corrected=asdict(newer),
            history=t.snapshot,
            early_unknown_to_supported=gains,
            strict_chunk_and_fresh=True,
            late=newrows,
            derived_pid=late_frames[1]["pid"],
            late_frame_sequence=late_frames[1]["sequence"],
            cache_hit=True,
            stale_rejected=True,
            closed=True,
            capacity_change_rejected=True,
        ),
    )


def races(out, meter):
    s, rays = fixture()
    w = build(s, rays, models()["D-AB"])
    other = build(s, rays[:1], None)
    owner = Owner(meter)
    pool = ThreadPoolExecutor(4)
    rows = []
    try:
        separate = owner.replace({"other": other})["other"]
        for mode in (
            "competing-advance",
            "simultaneous-read",
            "invalidate-read",
            "invalidate-advance",
            "interrupt",
        ):
            t = owner.replace({"main": w}, steps=16)["main"]
            entered = Event()
            release = Event()
            entry = owner.current["main"]
            pid = entry.live.proc.pid

            def hook(event, ticket):
                if event == "native-dispatched" and ticket == t:
                    entered.set()
                    if not release.wait(25):
                        raise TimeoutError("Synchronization gate")

            owner.hook = hook
            call = lambda: (
                owner.read(t, w.queries)
                if mode in ("invalidate-read", "simultaneous-read")
                else owner.advance(t, w.queries, 48)
            )
            f = pool.submit(call)
            try:
                assert entered.wait(10)
                u, _ = owner.read(separate, other.queries)
                assert len(u) == 3
                if mode.startswith("invalidate"):
                    replacement = owner.replace(
                        {"main": build(corrected(s, "unknown"), rays, models()["D-AB"])}
                    )["main"]
                    assert reject(lambda: owner.read(t, w.queries))
                elif mode == "interrupt":
                    os.killpg(pid, signal.SIGKILL)
                else:
                    f2 = pool.submit(call)
            finally:
                release.set()
            if mode.startswith("invalidate"):
                assert (
                    reject(f.result, (Stale,)) and owner.ticket("main") == replacement
                )
                for _ in range(50):
                    if entry.live.proc is None:
                        break
                    time.sleep(0.02)
                assert entry.live.proc is None
            elif mode == "competing-advance":
                child = f.result()
                assert reject(f2.result, (Stale,)) and owner.ticket("main") == child
            elif mode == "simultaneous-read":
                first, hit = f.result()
                second, cached = f2.result()
                assert first == second and not hit and cached
            else:
                assert reject(
                    f.result,
                    (
                        RuntimeError,
                        BrokenPipeError,
                        ValueError,
                        ProcessLookupError,
                        FileNotFoundError,
                    ),
                )
                assert owner.ticket("main") == t and entry.live.proc is None
                parent, _ = owner.read(t, w.queries)
                assert len(parent) == 6
                assert reject(lambda: owner.advance(t, w.queries, 1))
            rows.append(
                dict(
                    mode=mode,
                    native_frames=[
                        dict(sequence=v["sequence"], receipt=digest(v))
                        for v in entry.live.frames
                    ],
                    failed_frame=getattr(entry.live, "last_failure", None),
                    parent=asdict(t),
                    pid=pid,
                    current=asdict(owner.ticket("main")),
                    independent_read=True,
                )
            )
        owner.hook = lambda *args: None
    finally:
        pool.shutdown()
        owner.close()
    return record(out / "verified.json", dict(passed=True, races=rows))


def evidence(out, meter):
    from research.cycle19.study import prepare
    from research.cycle19.learning import fit

    roots = read_json(ROOT / "artifacts/cycle19/corpus-registration.json")["roots"]
    training = [r for r in roots if r["population"] == "natural-training"]
    journal, _, labels = prepare(training, False)
    exclude = training[0]["source_ancestry"]
    old = models()["D-AB"]
    new = fit(journal, labels, out / "refit", "D-AB", exclude=(exclude,))["model"]
    assert new == read_json(
        ROOT / "artifacts/cycle19/lifecycle/refits/leave-one/model.json"
    )
    s, rays = fixture()
    with Owner(meter) as owner:
        ws = {
            "first": build(s, rays[:1], old),
            "both": build(s, rays, old),
            "other": build(s, rays, None),
        }
        initial = owner.replace(ws)
        replacements = {k: build(s, w.rays, new) for k, w in ws.items() if k != "other"}
        assert reject(
            lambda: owner.replace(
                {"first": replacements["first"]}, model=old["version"]
            )
        )
        changed = owner.replace(replacements, model=old["version"])
        assert owner.ticket("other") == initial["other"]
        for k, t in changed.items():
            w = replacements[k]
            ref = derive(
                w.facts,
                w.rules,
                w.queries,
                w.identity,
                COMBINED,
                reasoner=FileRunner(meter),
            )
            assert raw(owner.current[k].live.frames[0]) == raw(ref["receipt"])
            assert reject(lambda: owner.read(initial[k], w.queries))
            h = owner.historic(initial[k].snapshot, w.queries)
            assert h["state"]["identity"]["model"] == old["version"]
        obs = ws["both"].lineage["source_events"][0]
        revised = {
            k: build(corrected(s, "occupied"), w.rays, None if k == "other" else new)
            for k, w in ws.items()
        }
        capture = owner.replace(revised, observation=obs)
        assert len(capture) == 3
    root = next(r for r in roots if r["split"] == "development")
    controls = []
    for env in [matrix(root, "".join(p)) for p in product("EOU", repeat=2)] + [
        transformed(root, k) for k in ("rotate", "reflect", "rename")
    ]:
        w = build(env["observed"], [(env["attacker"], env["target"])], old)
        r = derive(
            w.facts,
            w.rules,
            w.queries,
            w.identity,
            COMBINED,
            reasoner=FileRunner(meter),
        )
        controls.append(
            dict(
                variant=env["variant"],
                targets=targets(w, r["readouts"]),
                receipt=r["state"]["native_receipt"],
                occupancy=[
                    f.term
                    for f in w.facts
                    if f.term.startswith(("(UnknownOccupancy", "(Occupied ", "(Empty "))
                ],
            )
        )
    return record(
        out / "verified.json",
        dict(
            passed=True,
            excluded=exclude,
            refit=new["version"],
            old=old["version"],
            model_consumers=sorted(changed),
            observation_consumers=sorted(capture),
            unaffected=True,
            historical=True,
            spatial=controls,
        ),
    )


def source_removal(out, meter):
    """Retract a whole identified capture from all of its consumers."""
    s, rays = fixture()
    model = models()["D-AB"]
    cases = {"row": rays[:1], "cross": rays}
    original = {
        k: build(s, g, model, events=["capture_a", "capture_b"])
        for k, g in cases.items()
    }
    revised = {k: build(s, g, model, events=["capture_b"]) for k, g in cases.items()}
    with Owner(meter) as owner:
        tickets = owner.replace(original)
        next_generation = owner.replace(revised, observation="capture_a")
        rows = []
        for k, w in revised.items():
            previous = owner.historic(tickets[k].snapshot, w.queries)
            source = owner.current[k]
            fresh = derive(
                w.facts,
                w.rules,
                w.queries,
                w.identity,
                COMBINED,
                reasoner=FileRunner(meter),
            )
            assert raw(source.live.frames[0]) == raw(fresh["receipt"])
            assert reject(lambda: owner.read(tickets[k], w.queries))
            removed = set(original[k].lineage["observations"]) - set(
                w.lineage["observations"]
            )
            assert removed and all(
                original[k].lineage["observations"][i]["event"] == "capture_a"
                for i in removed
            )
            assert all(
                stamp not in removed
                for queue in source.state["queues"]
                for sentence in queue
                for stamp in sentence[2]
            )
            assert any(
                stamp in removed
                for queue in previous["state"]["queues"]
                for sentence in queue
                for stamp in sentence[2]
            )
            rows.append(
                dict(
                    workspace=k,
                    prior=asdict(tickets[k]),
                    new=asdict(next_generation[k]),
                    removed_stamps=sorted(removed),
                    fresh=fresh["state"]["native_receipt"],
                    replay=previous["state"]["native_receipt"],
                )
            )
    return record(
        out / "verified.json", dict(passed=True, revoked_capture="capture_a", rows=rows)
    )


def spatial_acceptance(observed):
    variants = {v["variant"]: v for v in observed["spatial"]}
    for pattern in map("".join, product("EOU", repeat=2)):
        v = variants[pattern]
        clear, attack = [r["classification"] for r in v["targets"]]
        assert clear == ("supported-positive" if pattern == "EE" else "unknown")
        assert attack == (
            "supported-negative"
            if "O" in pattern
            else "unknown"
            if "U" in pattern
            else "supported-positive"
        )
        assert sum(
            o.startswith("(UnknownOccupancy ") for o in v["occupancy"]
        ) == pattern.count("U")
    assert all(
        [t["classification"] for t in variants[k]["targets"]]
        == [t["classification"] for t in variants["rotate"]["targets"]]
        for k in ("reflect", "rename")
    )
    return True


if __name__ == "__main__":
    from scripts.cycle21_baseline import OUT
    from .meter import Ledger
    import sys

    for name in sys.argv[1:]:
        meter = Ledger(OUT / "meter", "integrity-" + name)
        with meter.files():
            globals()[name](OUT / name, meter)
