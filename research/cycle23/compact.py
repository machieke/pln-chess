"""Reproduce the compact chain, correction and workspace witnesses from Git inputs."""

from pln_chess.common import ROOT, digest, read_json
from research.cycle19.records import record
from .baseline import ART
from .controls import PRIMARY, MIXED, fixture, trial
from .study import roots
from .residency import lifecycle, read_sample
from .replay import replay_job
from .service import workspaces, serve
from .learning import learning_run
from .model import ARMS, model


def run(out, meter, *, verify=True):
    cfg = read_json(ART / "decision/freeze.json")
    timings = read_json(ART / "decision/timing-fixtures.json")
    dev = {r["id"]: r for r in roots("development")}
    signature = dict(
        config=cfg, models={arm: model(arm).version for arm in ARMS}, trials={}
    )
    cases = [(arm, fixture(), PRIMARY, arm) for arm in ARMS]
    cases += [
        ("two-cell", fixture(), [("b", "k")], "L3-D"),
        ("blocked", fixture("OEE"), PRIMARY, "S3"),
        ("unknown", fixture("UEE"), PRIMARY, "L3-D"),
        ("mixed", fixture("OEE"), MIXED, "L3-D"),
    ]
    for name, state, rays, arm in cases:
        r = trial(out / "trials", name, state, rays, arm, meter)
        signature["trials"][name] = dict(
            outputs=r["outputs"],
            decisions=[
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
                    )
                }
                for p in r["rows"]
            ],
        )
    case = timings["samples"]["positive"]
    root = dev[case["root"]]
    for stage in ("before", "after"):
        raw = serve(
            root[stage],
            [case["ray"]],
            "L3-D",
            "L1",
            cfg["per_ray"],
            meter,
            out=out / stage,
            caps=(128, cfg["beliefs"]),
        )
        signature[stage] = [
            c["stdout"] for g in raw["groups"] for c in g["checkpoints"]
        ]
    with workspaces(meter) as host:
        r = read_sample(
            host,
            meter,
            root[case["stage"]],
            case["ray"],
            case["arm"],
            case["answer"],
            True,
        )
    signature["resident"] = {
        k: r[k]
        for k in (
            "answer",
            "query",
            "prefix",
            "previously_unrequested",
            "additional_derivations",
            "knowledge_retransmitted",
        )
    }
    life = lifecycle(out / "workspace", meter)
    signature["lifecycle"] = {
        k: v for k, v in life.items() if k not in ("tickets", "snapshot")
    }
    learned, refit, summary = learning_run(out / "learning", meter)
    assert learned == read_json(ART / "learning/learned.json") and refit == read_json(
        ART / "learning/refit.json"
    )
    signature["learning"] = dict(
        full=learned["generation"],
        refit=refit["generation"],
        prior=summary["prior"]["generation"],
        outputs=[r["output"] for r in summary["revisions"]],
    )
    serial = read_json(ART / "verification/replay.json")["compact"]
    old = next(
        r
        for r in read_json(ROOT / "artifacts/cycle22/registration/roots.json")["roots"]
        if r["id"] == serial["job"]["root"]
    )
    frames = replay_job(serial["job"], old, serial["expected"], meter)
    signature["historical"] = [{k: r[k] for k in ("program", "stdout")} for r in frames]
    result = dict(passed=True, signature=digest(signature), science=signature)
    if verify and result != read_json(ART / "witnesses/compact.json"):
        raise ValueError("Published compact signature differs")
    return record(out / "compact.json", result)
