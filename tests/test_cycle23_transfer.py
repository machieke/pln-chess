from copy import deepcopy
import os
from pathlib import Path
import pytest
from pln_chess.common import read_json
from research.cycle15.knowledge import load_rules
from research.cycle19.learning import PATH
from research.cycle20.observations import models
from research.cycle21.owner import Stale
from research.cycle22.exposure import prepare as historical
from research.cycle23.baseline import ART, Meter
from research.cycle23.controls import fixture, PRIMARY, MIXED
from research.cycle23.learning import annotate
from research.cycle23.model import EXTENSION, compile_model, model
from research.cycle23.reference import measure
from research.cycle23.scope import prepare
from research.cycle23.service import workspaces


def test_composition_and_identity():
    for arm, base in [("S3", "D-AB"), ("L3-D", "D-AB"), ("L3-S", "S-AA")]:
        m = model(arm)
        assert list(m.rules[:12]) == load_rules(models()[base], path=PATH)
        for rays in (PRIMARY, [("b", "k")], MIXED):
            s = prepare(fixture(), rays, arm)
            assert (
                s.workspace.rules == list(m.rules)
                and s.workspace.identity.model == m.version
            )
            assert not any(
                f.term.startswith(("(Clear ", "(Attack ", "(KingExposed "))
                for f in s.workspace.facts
            )
    assert model("L3-D").rules[-1] == model("L3-S").rules[-1]
    assert len({model(a).version for a in ("Z3", "S3", "L3-D", "L3-S", "refit")}) == 5


def test_bad_structure_refused(tmp_path):
    for text in (
        "",
        EXTENSION.read_text() * 2,
        EXTENSION.read_text().replace("clear-three", "different"),
    ):
        path = tmp_path / "rules.metta"
        path.write_text(text)
        with pytest.raises(ValueError):
            compile_model("S3", extension=path)
    with pytest.raises(ValueError):
        historical(fixture(), PRIMARY, "D-AB")


def test_shared_reference_and_attribution():
    s = fixture("UEE")
    ref = measure(s, MIXED, "KingExposed", "k")
    assert ref["value"] is True and ref["completions"] == 2
    assert measure(s, PRIMARY, "Attack", "k", "a")["status"] == "ambiguous"
    assert [q.kind for q in prepare(s, MIXED, "L3-D").probes].count("KingExposed") == 1
    s["unknown"] += [[1, 1], [2, 1], [3, 1], [5, 1]]
    assert (
        measure(s, PRIMARY, "Clear", "k", "a")["status"] == "completion-limit-refusal"
    )


def test_conditional_admission_preserves_false_and_unknown():
    root = read_json(ART / "registration/cohort.json")["training"][0]
    state = root["state"]
    row = annotate(root)
    assert row["admitted"]
    from research.cycle15.observations import ray

    pieces = {p["id"]: p for p in state["pieces"]}
    cell = list(
        ray(pieces[root["attacker"]]["cell"], pieces[root["target"]]["cell"])[1][0]
    )
    blocked = deepcopy(state)
    blocked["pieces"].append(dict(id="block", kind="pawn", owner="white", cell=cell))
    assert not annotate(root, blocked)["admitted"]
    unknown = deepcopy(state)
    unknown["unknown"].append(cell)
    assert not annotate(root, unknown)["admitted"]
    contrary = annotate(root, state, blocked)
    assert contrary["admitted"] and contrary["measurement"]["value"] is False


def test_live_refit_rejects_old_generation(tmp_path):
    meter = Meter(
        Path(os.environ.get("C23_TEST_METER", tmp_path / "meter")), "verify-c23-test"
    )
    with workspaces(meter) as host:
        (t,) = host.replace(fixture(), PRIMARY, "L3-D")
        old = host.result(t)
        (t2,) = host.replace(fixture(), PRIMARY, "refit")
        with pytest.raises(Stale):
            host.result(t)
        assert old["identity"]["model"] != host.result(t2)["identity"]["model"]


def test_native_revision_keeps_measured_false_consequent(tmp_path):
    from research.cycle23.learning import fit
    from research.cycle15.observations import ray
    from pln_chess.common import digest

    root = read_json(ART / "registration/cohort.json")["training"][0]
    state = root["state"]
    pieces = {p["id"]: p for p in state["pieces"]}
    path = ray(pieces[root["attacker"]]["cell"], pieces[root["target"]]["cell"])[1]
    reference = deepcopy(state)
    reference["pieces"].append(
        dict(id="reference_blocker", kind="pawn", owner="black", cell=list(path[0]))
    )
    row = annotate(root, state, reference)
    meter = Meter(
        Path(os.environ.get("C23_TEST_METER", tmp_path / "meter")),
        "verify-c23-negative-revision",
    )
    value, steps, _ = fit([row], meter, reference_states={digest(reference): reference})
    assert value["truth_value"] == {"strength": 0.0, "confidence": 0.5}
    assert steps[0]["annotation"] == digest(row) and len(steps) == 1
