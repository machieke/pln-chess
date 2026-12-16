from copy import deepcopy
import os
from pathlib import Path
import pytest
from pln_chess.common import read_json
from research.cycle22.baseline import ART, Meter
from research.cycle22.exposure import prepare
from research.cycle22.reference import measure
from research.cycle22.registration import displaced
from research.cycle22.resident import Workspaces, Stale


@pytest.fixture
def state():
    return next(
        r["before"]
        for r in read_json(ART / "registration/roots.json")["roots"]
        if r["id"] == "root_development_mixed"
    )


def test_shared_query_keeps_distinct_premises(state):
    s = prepare(state, [("a", "k"), ("b", "k")], "F")
    assert [q.kind for q in s.probes].count("KingExposed") == 1
    assert len({q.term for q in s.probes if q.kind == "Conditional"}) == 2
    assert all(
        not f.term.startswith(("(Clear ", "(Attack ", "(KingExposed "))
        for f in s.workspace.facts
    )


def test_partial_reference_correlated_worlds(state):
    state["unknown"] = [[4, 2], [0, 0]]
    r = measure(state, [("a", "k"), ("b", "k")], "KingExposed", "k")
    assert r["completions"] == 4 and r["status"] == "ambiguous"
    assert {w["value"] for w in r["witnesses"]} == {True, False}
    assert measure(state, [("a", "k")], "Attack", "k", "a")["value"] is False
    state["unknown"] += [[0, 1], [0, 2], [0, 3]]
    assert (
        measure(state, [("a", "k")], "Attack", "k", "a")["status"]
        == "completion-limit-refusal"
    )


def test_displacement_admission(state):
    for piece, dest in [("k", [0, 0]), ("n", [4, 4]), ("n", [7, 7])]:
        state["unknown"] = [[7, 7]]
        with pytest.raises(ValueError):
            displaced(state, dict(id="case", piece=piece, destination=dest))


def test_native_partition_history_and_roles(state, tmp_path):
    meter = Meter(
        Path(os.environ.get("C22_TEST_METER", tmp_path / "meter")), "verify-c22-tests"
    )
    with Workspaces(meter) as host:
        (t,) = host.replace(state, [("b", "k")], initial=[f"(State {state['id']})"])
        scope, s, frame = host.capture(t)
        exposed = scope.probes[-1].term
        rows, hit = host.read(t, [exposed])
        assert not hit and rows[0]["answer"]
        assert host.read(t, [exposed]) == (rows, True)
        corrected = deepcopy(state)
        corrected["actor"] = "black"
        (t2,) = host.replace(corrected, [("b", "k")])
        with pytest.raises(Stale):
            host.read(t, [exposed])
        assert host.result(t2)["records"][-1]["classification"] == "unknown"
        assert (
            host.historic(t.native.snapshot, [exposed])[0]["answer"]
            == rows[0]["answer"]
        )


def test_regroup_during_advance_cannot_publish_into_retained_pair(state, tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    meter = Meter(
        Path(os.environ.get("C22_TEST_METER", tmp_path / "meter")), "verify-c22-regroup"
    )
    original = [("a", "k"), ("a", "x"), ("b", "k")]
    entered, release = Event(), Event()
    with Workspaces(meter) as host, ThreadPoolExecutor(1) as pool:
        ticket = host.replace(state, original, steps=1)[0]

        def dispatched(event, native):
            if event == "native-dispatched" and native == ticket.native:
                entered.set()
                if not release.wait(25):
                    raise TimeoutError("Regrouping synchronization")

        host.active[ticket.group].owner.hook = dispatched
        running = pool.submit(host.advance, ticket, 48)
        try:
            assert entered.wait(10)
            published = host.replace(state, [*original, ("b", "x")], steps=1)[0]
        finally:
            release.set()
        with pytest.raises(Stale):
            running.result()
        current = host.tickets()[0]
        assert current == published
        assert current.native.session != ticket.native.session
        assert host.capture(current)[1]["selected_steps"] == 1
        host.export(current.native.snapshot, tmp_path / "current.json")


def test_replacing_same_inputs_reopens_dead_group(state, tmp_path):
    meter = Meter(
        Path(os.environ.get("C22_TEST_METER", tmp_path / "meter")), "verify-c22-restart"
    )
    with Workspaces(meter) as host:
        (old,) = host.replace(state, [("b", "k")])
        host.active[old.group].entry.live.close()
        (fresh,) = host.replace(state, [("b", "k")])
        assert old.group == fresh.group and fresh.native.session != old.native.session
        assert host.result(fresh)["records"][-1]["answer"]
        with pytest.raises(Stale):
            host.read(old, [f"(State {state['id']})"])
