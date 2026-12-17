"""Fresh-prefix reads, mixed-length regrouping and historical restoration."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from threading import Event
import os, signal
from pln_chess.common import digest
from research.cycle19.records import record
from research.cycle21.owner import Stale
from research.cycle22.performance import measured
from .baseline import OUT, Meter
from .controls import fixture, MIXED, PRIMARY
from .service import workspaces


def read_sample(host, meter, state, ray, arm, expected, positive):
    state_query = f"(State {state['id']})"
    (ticket,) = host.replace(state, [ray], arm, initial=[state_query])
    scope, s, frame = host.capture(ticket)
    q = next(p.term for p in scope.probes if p.kind == "KingExposed")
    assert host.active_initial(ticket) == [state_query]
    live = host.active[ticket.group].entry.live
    assert len(live.frames) == 1 and q not in frame["program"]
    (first, hit), uncached = measured(meter, lambda: host.read(ticket, [q]))
    read_frame = live.frames[-1]
    answer = first[0]["answer"]
    assert not hit and answer == expected and (answer is not None) == positive
    if positive:
        assert answer["strength"] >= 0.6 and answer["confidence"] >= 0.1
    assert (
        len(live.frames) == 2
        and "(PLN.Derive" not in read_frame["program"]
        and "(c20beliefs)" not in read_frame["program"]
    )
    assert (
        "(get-state &c20)" in read_frame["program"]
        and uncached["resources"]["derivations"] == 0
    )
    (cached, hit), cache = measured(meter, lambda: host.read(ticket, [q]))
    assert (
        cached == first
        and hit
        and len(live.frames) == 2
        and cache["resources"]["frames"] == 0
    )
    return dict(
        native=uncached,
        cache=cache,
        query=q,
        answer=answer,
        prefix=s["selected_steps"],
        snapshot=s["snapshot"],
        load_receipt=digest(frame),
        first_read_receipt=digest(read_frame),
        read_program=read_frame["program"],
        previously_unrequested=True,
        additional_derivations=0,
        knowledge_retransmitted=False,
    )


def stale(fn):
    try:
        fn()
    except Stale:
        return True
    raise AssertionError("Obsolete ticket served")


def lifecycle(out, meter):
    state = fixture()
    changed = fixture("OEE")
    original = [("a", "k"), ("a", "x"), ("b", "k")]
    expanded = [*original, ("b", "x")]
    with workspaces(meter) as host, ThreadPoolExecutor(1) as pool:
        (single,) = host.replace(state, PRIMARY, "L3-D")
        s, snap, frame = host.capture(single)
        q = s.probes[-1].term
        val = host.result(single)["records"][-1]["answer"]
        assert val
        path = out / "state.json"
        host.export(single.native.snapshot, path)
        (pair,) = host.replace(state, MIXED, "L3-D")
        assert len(host.capture(pair)[0].workspace.rays) == 2 and stale(
            lambda: host.read(single, [q])
        )
        old = host.replace(state, original, "L3-D", steps=1)[0]
        idle = host.replace(state, expanded, "L3-D", steps=1)[0]
        assert old.native.session == idle.native.session
        active = host.replace(state, original, "L3-D", steps=1)[0]
        entered, release = Event(), Event()

        def hook(event, t):
            if event == "native-dispatched" and t == active.native:
                entered.set()
                if not release.wait(25):
                    raise TimeoutError("Regroup synchronization")

        host.active[active.group].owner.hook = hook
        future = pool.submit(host.advance, active, 48)
        try:
            assert entered.wait(12)
            fresh = host.replace(state, expanded, "L3-D", steps=1)[0]
        finally:
            release.set()
        assert stale(future.result) and active.native.session != fresh.native.session
        assert (
            host.capture(fresh)[1]["selected_steps"] == 1 and host.tickets()[0] == fresh
        )
        (corrected,) = host.replace(changed, PRIMARY, "L3-D")
        assert host.read(corrected, [q])[0][0]["answer"] is None
        (new,) = host.replace(changed, PRIMARY, "refit")
        assert (
            stale(lambda: host.read(corrected, [q]))
            and corrected.native.generation != new.native.generation
        )
        live = host.active[new.group].entry.live
        os.killpg(live.proc.pid, signal.SIGKILL)
        live.proc.wait(timeout=10)
        (recovered,) = host.replace(changed, PRIMARY, "refit")
        assert recovered.native.session != new.native.session and stale(
            lambda: host.read(new, [q])
        )
        historical = host.historic(single.native.snapshot, [q])[0]["answer"]
        assert historical == val
    with workspaces(meter) as clean:
        assert (
            clean.restore(path, snap["identity"], single.native.snapshot, [q])[0][
                "answer"
            ]
            == val
        )
    return record(
        out / "lifecycle.json",
        dict(
            passed=True,
            snapshot=snap["snapshot"],
            positive=val,
            restored=historical,
            idle_reuse=True,
            mixed=True,
            obsolete_advance_rejected=True,
            served_prefix=1,
            state_isolated=True,
            refit_invalidated=True,
            death_recovered=True,
            tickets=[
                asdict(t)
                for t in (single, pair, active, fresh, corrected, new, recovered)
            ],
        ),
    )


if __name__ == "__main__":
    lifecycle(OUT / "lifecycle", Meter(OUT / "meter", "lifecycle"))
