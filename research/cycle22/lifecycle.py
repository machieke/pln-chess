"""One executable resident lifecycle on the registered mixed-source family."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import asdict
from threading import Event
import os, signal
from pln_chess.common import digest, read_json
from research.cycle19.records import record
from research.cycle21.owner import Stale
from .baseline import ART
from .resident import Workspaces


def regroup_in_flight(state, meter):
    """An old advance must not update a retained pair in a new partition."""
    original = [("a", "k"), ("a", "x"), ("b", "k")]
    entered, release = Event(), Event()
    with Workspaces(meter) as host, ThreadPoolExecutor(1) as pool:
        old = host.replace(state, original, steps=1)[0]

        def dispatched(event, native):
            if event == "native-dispatched" and native == old.native:
                entered.set()
                if not release.wait(25):
                    raise TimeoutError("In-flight regroup gate")

        host.active[old.group].owner.hook = dispatched
        job = pool.submit(host.advance, old, 48)
        try:
            assert entered.wait(12)
            fresh = host.replace(state, [*original, ("b", "x")], steps=1)[0]
        finally:
            release.set()
        try:
            job.result()
        except Stale:
            pass
        else:
            raise AssertionError("Obsolete group advance published")
        assert (
            old.group == fresh.group
            and old.native.session != fresh.native.session
            and host.tickets()[0] == fresh
        )
        scope, s, frame = host.capture(fresh)
        assert s["selected_steps"] == 1
        return dict(
            previous=asdict(old),
            published=asdict(fresh),
            current=asdict(host.tickets()[0]),
            rays=scope.workspace.rays,
            native_prefix=s["selected_steps"],
            native_stdout=digest(frame["stdout"]),
            stale_rejected=True,
        )


def run(out, meter):
    root = next(
        r
        for r in read_json(ART / "registration/roots.json")["roots"]
        if r["id"] == "root_development_mixed"
    )
    s = root["before"]
    after = root["after"]
    rays = [("a", "k"), ("b", "k")]
    evidence = {}
    frames = []

    def expect_stale(fn):
        try:
            fn()
        except Stale:
            return True
        raise AssertionError("Obsolete result was accepted")

    with Workspaces(meter) as host:
        initial = host.replace(s, rays)
        evidence["initial_partition"] = [asdict(t) for t in initial]
        (t,) = host.replace(s, rays[1:], initial=[f"(State {s['id']})"])
        scope, current, frame = host.capture(t)
        query = next(q.term for q in scope.probes if q.kind == "KingExposed")
        live = host.active[t.group].owner.current[t.group].live
        pid = live.proc.pid
        assert query not in frame["program"].split("(C20READ 0")[
            -1
        ] and query not in host.active_initial(t)
        frames.append(frame)
        first, hit = host.read(t, [query])
        frames.append(live.frames[-1])
        assert first[0]["answer"] and not hit and live.proc.pid == pid
        assert (
            "(PLN.Derive" not in frames[-1]["program"]
            and "(c20beliefs)" not in frames[-1]["program"]
        )
        n = len(live.frames)
        second, hit = host.read(t, [query])
        assert hit and second == first and len(live.frames) == n
        evidence["late_derived"] = dict(
            query=query,
            answer=first[0],
            ticket=asdict(t),
            pid=pid,
            cache_hit=hit,
            derivations_on_read=0,
            frames_added_by_cache=0,
            frames=[digest(f) for f in frames],
        )
        p = out / "history.json"
        host.export(t.native.snapshot, p)
        historic_id = current["identity"]
        (early,) = host.replace(s, rays, steps=1)
        g, s0, f = host.capture(early)
        q = next(q.term for q in g.probes if q.kind == "KingExposed")
        unknown, hit = host.read(early, [q])
        assert unknown[0]["answer"] is None and s0["queues"][0]
        child = early
        for _ in range(2):
            child = host.advance(child, 64)
            if not host.capture(child)[1]["queues"][0]:
                break
        later, _ = host.read(child, [q])
        assert later[0]["answer"]
        evidence["continued"] = dict(
            early=asdict(early),
            child=asdict(child),
            before=unknown,
            after=later,
            stale=expect_stale(lambda: host.read(early, [q])),
        )
        expanded = host.replace(s, [*rays, ("a", "x")])
        old_groups = [asdict(v) for v in expanded]
        extra = host.replace(s, [*rays, ("a", "x"), ("b", "x")])
        assert set(v.native.session for v in expanded) & set(
            v.native.session for v in extra
        )
        assert expect_stale(lambda: host.read(expanded[0], [q]))
        renamed = deepcopy(s)
        for piece in renamed["pieces"]:
            if piece["id"] == "a":
                piece["id"] = "z"
        renamed["id"] = "renamed_" + digest(renamed)[:24]
        new_rays = [("z", "k"), ("z", "x"), ("b", "k"), ("b", "x")]
        renamed_tickets = host.replace(renamed, new_rays)
        assert not set(v.native.session for v in extra) & set(
            v.native.session for v in renamed_tickets
        )
        evidence["regroup"] = dict(
            expanded=old_groups,
            additional=[asdict(v) for v in extra],
            renamed=[asdict(v) for v in renamed_tickets],
            new_scopes=[host.capture(v)[0].workspace.rays for v in renamed_tickets],
            stale=True,
            shrunk=asdict(host.replace(s, rays[:1])[0]),
        )
        (corr,) = host.replace(after, rays)
        foreign, _ = host.read(corr, [q])
        assert foreign[0]["answer"] is None
        corrected = host.result(corr)
        (replaced,) = host.replace(after, rays, "D-AB")
        assert expect_stale(lambda: host.read(corr, [q]))
        evidence["correction"] = dict(
            foreign_state_query=foreign,
            corrected=corrected["identity"],
            generation=asdict(corr),
            model_generation=asdict(replaced),
            model_stale=True,
        )
        for mode in ("invalidate", "death"):
            (ticket,) = host.replace(s, rays, steps=1 if mode == "invalidate" else 2)
            owner = host.active[ticket.group].owner
            entry = owner.current[ticket.group]
            pid = entry.live.proc.pid
            entered = Event()
            release = Event()

            def hook(event, native_ticket):
                if event == "native-dispatched" and native_ticket == ticket.native:
                    entered.set()
                    if not release.wait(25):
                        raise TimeoutError("Lifecycle synchronization")

            owner.hook = hook
            with ThreadPoolExecutor(1) as pool:
                future = pool.submit(host.advance, ticket, 64)
                try:
                    assert entered.wait(12)
                    if mode == "invalidate":
                        (replacement,) = host.replace(after, rays, steps=1)
                    else:
                        os.killpg(pid, signal.SIGKILL)
                finally:
                    release.set()
                if mode == "invalidate":
                    assert expect_stale(future.result)
                    evidence[mode] = dict(
                        dispatched=asdict(ticket),
                        replacement=asdict(replacement),
                        pid=pid,
                        stale=True,
                    )
                else:
                    try:
                        future.result()
                    except (ValueError, OSError, RuntimeError) as error:
                        reason = str(error)
                    else:
                        raise AssertionError(
                            "Killed native process returned a new prefix"
                        )
                    assert entry.live.proc is None and host.tickets() == [ticket]
                    replay = host.historic(
                        ticket.native.snapshot, [f"(State {s['id']})"]
                    )
                    assert replay[0]["answer"]
                    evidence[mode] = dict(
                        parent=asdict(ticket),
                        pid=pid,
                        error=reason,
                        failed_receipt=entry.live.last_failure,
                        historical=replay,
                    )
    with Workspaces(meter) as clean:
        restored = clean.restore(p, historic_id, t.native.snapshot, [query])
        assert restored[0]["answer"] == first[0]["answer"]
        evidence["restore"] = dict(snapshot=t.native.snapshot, readout=restored[0])
    evidence["retained_pair_race"] = regroup_in_flight(s, meter)
    record(out / "derived-frames.json", frames)
    return record(out / "verified.json", dict(passed=True, evidence=evidence))


if __name__ == "__main__":
    from .baseline import OUT, Meter

    run(OUT / "lifecycle", Meter(OUT / "meter", "lifecycle"))
