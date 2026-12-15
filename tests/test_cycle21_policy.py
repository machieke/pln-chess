import os
from pathlib import Path
from unittest.mock import patch
import pytest
from research.cycle20.observations import build, fixture, models
from research.cycle21.checks import compact, races
from research.cycle21.meter import Ledger, Refusal
from research.cycle21.policy import key
from research.cycle21.registration import groups, manifests


def meter(tmp_path):
    return Ledger(
        Path(os.environ.get("C21_TEST_METER", tmp_path / "meter")), "verify-tests"
    )


def test_scopes_and_historical_selection():
    m = manifests()
    assert len(m["development"]) == 35
    assert {r["state"]["id"] for r in m["development"]}.isdisjoint(
        r["state"]["id"] for r in m["held"]
    )
    assert len([r for r in m["held"] if r["population"] == "test"]) == 12
    s, rays = fixture(True)
    with patch("chess.Board.attacks", side_effect=AssertionError):
        for p in ("L1", "P2", "G"):
            g = groups(rays[::-1] + rays, p)
            assert [v for part in g for v in part] == sorted(rays)
            assert sum(64 * len(v) for v in g) == 512
    with pytest.raises(ValueError):
        groups([(str(i), "b") for i in range(9)], "G")


def test_reuse_identity_includes_query_order_capacity_and_allowance():
    s, rays = fixture()
    w = build(s, rays, models()["D-AB"])
    a = key(w, (128, 256), 128)
    assert a != key(w, (256, 512), 128) and a != key(w, (128, 256), 64)
    w.queries.reverse()
    assert a != key(w, (128, 256), 128)


def test_budget_refusal_has_no_native_work(tmp_path):
    ledger = Ledger(tmp_path / "meter", "test-admission")
    with pytest.raises(Refusal):
        ledger.admit(0, 0, 1, 250001, 0, 0)
    assert not any(ledger.summary()["used"].values())
    assert ledger.summary()["statuses"] == {"refused": 1}


def test_live_late_derived_and_historical_prefix(tmp_path):
    assert compact(tmp_path / "compact", meter(tmp_path))["passed"]


def test_atomic_resident_races_and_process_loss(tmp_path):
    assert races(tmp_path / "races", meter(tmp_path))["passed"]
