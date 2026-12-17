"""One source-weighted native clearance fit and component-scoped corrections."""

from copy import deepcopy
from pln_chess.common import digest, read_json
from pln_chess.pln import TV
from research.cycle15.native_reasoner import parse
from research.cycle15.observations import ray, validate_state
from research.cycle19.records import record
from research.cycle21.transport import FileRunner
from .baseline import ART, OUT, Meter
from .reference import measure
from research.cycle15.knowledge import load_rules
from research.cycle19.learning import PATH
from research.cycle20.observations import models
from .model import component


def annotate(root, observed=None, reference=None):
    state = root["state"] if observed is None else observed
    reference = state if reference is None else reference
    validate_state(state)
    a, t = root["attacker"], root["target"]
    pieces = {p["id"]: p for p in state["pieces"]}
    shape, cells = ray(pieces[a]["cell"], pieces[t]["cell"])
    if (
        shape != "orthogonal"
        or len(cells) != 3
        or pieces[a]["kind"] != "rook"
        or state["root"] != root["id"]
        or reference["root"] != state["root"]
        or reference["id"] != state["id"]
        or root["source_ancestry"] != "tcec_game_" + root["game_identity"]
    ):
        raise ValueError("Invalid measurement binding")
    occupied = {tuple(p["cell"]) for p in pieces.values()}
    unknown = set(map(tuple, state["unknown"]))
    status = ["O" if c in occupied else "U" if c in unknown else "E" for c in cells]
    result = measure(reference, [(a, t)], "Clear", t, a)
    return dict(
        ancestry=root["source_ancestry"],
        game=root["game_identity"],
        root=root["id"],
        observed=digest(state),
        reference=digest(reference),
        ply=root["ply"],
        source=a,
        target=t,
        raw_occupancy=status,
        measurement=result,
        admitted=status == ["E"] * 3 and result["status"] == "measured",
    )


def fit(annotations, meter, *, exclude=(), reference_states=None):
    reference_states = reference_states or {}
    registered = {
        r["source_ancestry"]: r
        for r in read_json(ART / "registration/cohort.json")["training"]
    }
    seen = {}
    revisions = []
    ledger = []
    tv = TV(0.5, 0.0)
    native = FileRunner(meter)
    for row in annotations:
        ancestry = row["ancestry"]
        if (
            ancestry not in registered
            or row["game"] != registered[ancestry]["game_identity"]
        ):
            raise ValueError("Outside the registered training cohort")
        m = row["measurement"]
        if (
            row["admitted"]
            != (row["raw_occupancy"] == ["E"] * 3 and m["status"] == "measured")
            or m["state"] != row["reference"]
            or (m["kind"], m["source"], m["target"])
            != ("Clear", row["source"], row["target"])
        ):
            raise ValueError("Measurement does not bind to annotation")
        ident = digest(row)
        if not row["admitted"] or ancestry in exclude:
            ledger.append(dict(annotation=ident, action="excluded"))
            continue
        label = m["value"]
        if type(label) is not bool:
            raise ValueError("Expected independently measured Boolean")
        if ancestry in seen:
            if seen[ancestry][1] != label:
                raise ValueError("Resolve conflicting evidence from the same game")
            ledger.append(
                dict(
                    annotation=ident,
                    action="duplicate" if seen[ancestry][0] == ident else "same-game",
                )
            )
            continue
        reference = reference_states.get(
            row["reference"], registered[ancestry]["state"]
        )
        if row != annotate(registered[ancestry], reference=reference):
            raise ValueError(
                "First active measurement must match the preregistered source"
            )
        seen[ancestry] = (ident, label)
        expr = f"(|- (LearnedBelief {tv.metta()}) (LearnedBelief {TV(float(label), 0.5).metta()}))"
        program = f'!(import! &self "{native.runtime.library}")\n!(println! (C23REVISION {expr}))\n'
        receipt = native.execute_program(program, 15)
        outputs = [
            parse(line)[1]
            for line in receipt["stdout"].splitlines()
            if line.startswith("(C23REVISION ")
        ]
        if (
            receipt["incomplete"]
            or len(outputs) != 1
            or outputs[0][0] != "LearnedBelief"
        ):
            raise RuntimeError("Incomplete native revision")
        before = tv.json()
        tv = TV(*map(float, outputs[0][1][1:]))
        revisions.append(
            dict(
                annotation=ident,
                ancestry=ancestry,
                expression=expr,
                output=outputs[0],
                before=before,
                after=tv.json(),
                receipt=digest(receipt),
            )
        )
    roots = sorted(seen)
    return (
        component(
            tv.json(), roots, [seen[g][0] for g in roots], "learned-rule-truth-value"
        ),
        revisions,
        ledger,
    )


def learning_run(out, meter):
    roots = read_json(ART / "registration/cohort.json")["training"]
    rows = [annotate(r) for r in roots]
    learned, revisions, ledger = fit(rows, meter)
    first = roots[0]
    rotated = deepcopy(first["state"])
    rotated["id"] = "transformed_" + digest(rotated)[:24]
    for p in rotated["pieces"]:
        p["cell"] = [7 - v for v in p["cell"]]
    transformed = annotate(first, rotated)
    repeat, again, dups = fit([*rows, rows[0], transformed], meter)
    assert repeat == learned and [v["action"] for v in dups] == [
        "duplicate",
        "same-game",
    ]
    refit, removed, _ = fit(rows, meter, exclude=[first["source_ancestry"]])
    prior, no_updates, _ = fit(rows, meter, exclude=learned["ancestry"])
    assert (
        len(removed) == len(revisions) - 1
        and not no_updates
        and prior["truth_value"] == TV(0.5, 0).json()
    )
    assert [r["output"] for r in revisions] == [r["output"] for r in again]
    parents = models()
    base, shared = [load_rules(parents[arm], path=PATH) for arm in ("D-AB", "S-AA")]

    def terminal(m):
        return next(r for r in m if r.stamps[0] == "rule_rook-attack")

    d, s = terminal(base), terminal(shared)
    assert (d.term, d.strength, d.confidence) == (s.term, s.strength, s.confidence)
    assert set(learned["ancestry"]).isdisjoint(d.ancestry)
    assert set(learned["ancestry"]) <= set(s.ancestry)
    two = next(r for r in base if r.stamps[0] == "rule_clear-two")
    assert (
        two == next(r for r in shared if r.stamps[0] == "rule_clear-two")
        and two.ancestry == s.ancestry
    )
    summary = dict(
        annotations=rows,
        revisions=revisions,
        replay=again,
        duplicates=dups,
        refit=removed,
        removed_game=first["source_ancestry"],
        prior=prior,
        terminal_overlap=[0, len(set(learned["ancestry"]) & set(s.ancestry))],
        false_consequents=sum(r["measurement"]["value"] is False for r in rows),
    )
    for name, value in [("learned", learned), ("refit", refit), ("receipts", summary)]:
        record(out / (name + ".json"), value)
    return learned, refit, summary


if __name__ == "__main__":
    learning_run(ART / "learning", Meter(OUT / "meter", "learning"))
