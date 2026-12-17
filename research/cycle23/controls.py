"""Finite occupancy, attribution, withdrawal and backward-coverage experiments."""

from collections import Counter
from itertools import product
from concurrent.futures import ThreadPoolExecutor
from pln_chess.common import ROOT, read_json
from research.cycle19.records import record
from research.cycle22.exposure import prepare as old_prepare
from research.cycle22.service import serve as old_serve
from .baseline import ART, OUT, Meter
from .model import ARMS
from .scope import prepare
from .service import serve
from .study import score

PRIMARY = [("a", "k")]
MIXED = [("a", "k"), ("b", "k")]


def fixture(pattern="EEE"):
    if len(pattern) != 3 or set(pattern) - set("EOU"):
        raise ValueError("Expected three E/O/U cells")

    def piece(name, kind, owner, x, y):
        return dict(id=name, kind=kind, owner=owner, cell=[x, y])

    state = dict(
        root="constructed_c23",
        history="fixture_" + pattern,
        id="c23_" + pattern,
        actor="white",
        unknown=[],
        pieces=[
            piece("a", "rook", "black", 0, 4),
            piece("k", "king", "white", 4, 4),
            piece("b", "rook", "black", 4, 1),
            piece("x", "bishop", "white", 0, 1),
        ],
    )
    for i, c in enumerate(pattern, 1):
        if c == "O":
            state["pieces"].append(piece(f"block{i}", "knight", "white", i, 4))
        elif c == "U":
            state["unknown"].append([i, 4])
    return state


def trial(out, name, state, rays, arm, meter, *, policy="P2", omit=(), roles=False):
    dst = out / name
    if (dst / "decisions.json").exists():
        return read_json(dst / "decisions.json")
    raw = serve(
        state, rays, arm, policy, 64, meter, out=dst, withhold=omit, probe_roles=roles
    )
    rows = score(raw, state)
    return record(
        dst / "decisions.json",
        dict(
            name=name,
            arm=arm,
            scopes=[g["rays"] for g in raw["groups"]],
            outputs=[c["stdout"] for g in raw["groups"] for c in g["checkpoints"]],
            rows=[
                {
                    k: p[k]
                    for k in (
                        "kind",
                        "source",
                        "target",
                        "term",
                        "classification",
                        "answer",
                        "contrary",
                        "measured",
                        "unknown",
                        "receipt",
                        "wrong",
                    )
                }
                for p in rows
            ],
        ),
    )


def occupancy(out, meter):
    def sample(args):
        arm, letters = args
        pattern = "".join(letters)
        result = trial(out, arm + "-" + pattern, fixture(pattern), PRIMARY, arm, meter)
        attack = next(r for r in result["rows"] if r["kind"] == "Attack")
        expected = False if "O" in pattern else None if "U" in pattern else True
        assert attack["measured"] is expected
        return dict(
            arm=arm,
            pattern=pattern,
            reference=expected,
            output=result["outputs"],
            decisions={r["kind"]: r["classification"] for r in result["rows"]},
            receipt=attack["receipt"],
        )

    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(sample, product(ARMS, product("EOU", repeat=3))))


def contrasts(out, meter):
    rows = {}

    def run(name, s=None, rays=PRIMARY, arm="L3-D", **kw):
        rows[name] = trial(out, name, s or fixture(), rays, arm, meter, **kw)

    for arm in (*ARMS, "all-supplied", "prior", "refit"):
        run(arm, arm=arm)
    run("mixed-open", rays=MIXED)
    run("mixed-blocked-three", fixture("OEE"), MIXED)
    run("unknown", fixture("EUE"))
    run("blocked", fixture("EEO"))
    run("irrelevant", rays=[*PRIMARY, ("b", "x")])
    for name in ("actor", "king-owner", "source-owner", "kind", "reflect", "rename"):
        state = fixture()
        pieces = {p["id"]: p for p in state["pieces"]}
        rays = PRIMARY
        if name == "actor":
            state["actor"] = "black"
        elif name == "king-owner":
            pieces["k"]["owner"] = "black"
        elif name == "source-owner":
            pieces["a"]["owner"] = "white"
        elif name == "kind":
            pieces["k"]["kind"] = "bishop"
        elif name == "reflect":
            for p in state["pieces"]:
                p["cell"] = [7 - v for v in p["cell"]]
        else:
            for p in state["pieces"]:
                p["id"] = "renamed_" + p["id"]
            rays = [("renamed_a", "renamed_k")]
        state["id"] = "c23_" + name.replace("-", "_")
        run(name, state, rays, roles=True)
    for pattern in ("OEE", "EEU"):
        state = fixture(pattern)
        for p in state["pieces"]:
            p["cell"].reverse()
        for cell in state["unknown"]:
            cell.reverse()
        run("transpose-" + pattern, state)
    for name, stamps in [
        ("no-extension", ["rule_clear-three"]),
        ("no-terminal", ["rule_rook-attack"]),
        ("no-exposure", ["rule_exposure-white"]),
    ]:
        run(name, omit=stamps)
    paths = [
        s.term
        for s in prepare(fixture(), MIXED, "L3-D").workspace.facts
        if s.term.startswith("(RayPath ")
    ]
    for i, omit in enumerate(([paths[0]], [paths[1]], paths)):
        run("withdraw-paths-" + str(i), rays=MIXED, omit=omit)
    historical_refusal = False
    try:
        old_prepare(fixture(), PRIMARY, "D-AB")
    except ValueError:
        historical_refusal = True
    bad = fixture()
    bad["pieces"][0]["cell"] = [6, 4]
    try:
        prepare(bad, PRIMARY, "Z3")
    except ValueError:
        pass
    else:
        raise AssertionError("Unsupported length accepted")
    assert historical_refusal
    return rows


def backward(out, meter):
    c22 = read_json(ROOT / "artifacts/cycle22/registration/roots.json")["roots"]
    roots = [
        r for r in c22 if r["split"] == "development" and r["population"] == "archive"
    ][:2]
    roots += [
        r
        for r in c22
        if r["split"] == "development" and r["population"] == "constructed"
    ]
    results = []
    for r, stage, policy in product(roots, ("before", "after"), ("L1", "P2")):
        for parent, arms in [("D-AB", ("Z3", "S3", "L3-D")), ("S-AA", ("L3-S",))]:
            dst = out / r["id"] / stage / policy

            def measured(arm, fn):
                path = dst / arm
                return (
                    read_json(path / "native.json")
                    if (path / "native.json").exists()
                    else fn(r[stage], r["rays"], arm, policy, 64, meter, out=path)
                )

            old = measured(parent, old_serve)
            for arm in arms:
                new = measured(arm, serve)
                retained = Counter()
                losses = []
                for l, g in zip(old["groups"], new["groups"], strict=True):
                    for a, b in zip(l["records"], g["records"], strict=True):
                        assert a["term"] == b["term"]
                        if a["classification"].startswith("supported"):
                            retained["supported"] += 1
                            retained["kept"] += (
                                a["classification"] == b["classification"]
                            )
                            if a["classification"] != b["classification"]:
                                losses.append(
                                    dict(
                                        term=a["term"],
                                        before=a["classification"],
                                        after=b["classification"],
                                    )
                                )
                results.append(
                    dict(
                        root=r["id"],
                        stage=stage,
                        arm=arm,
                        policy=policy,
                        counts=retained,
                        losses=losses,
                    )
                )
    return results


if __name__ == "__main__":
    import sys

    name = sys.argv[1]
    result = {"occupancy": occupancy, "contrasts": contrasts, "backward": backward}[
        name
    ](OUT / name, Meter(OUT / "meter", name))
    record(ART / "controls" / (name + ".json"), result)
