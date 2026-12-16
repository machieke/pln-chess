"""Compact auditable projections of raw study runs and the frozen research outcome."""

from collections import Counter
import json
from pathlib import Path
from pln_chess.common import read_json, digest
from research.cycle19.records import record, sha
from research.cycle22.baseline import ROOT, OUT, ART, Meter


def publish(name, value):
    path = ART / (name + ".json")
    if path.exists():
        if digest(read_json(path)) != digest(value):
            raise ValueError(f"Artifact changed: {path}")
    else:
        record(path, value)
    return value


def assemble():
    per = read_json(ART / "decision/freeze.json")["per_ray"]
    cases = read_json(ART / "registration/roots.json")["roots"]
    for split in ("development", "held"):
        for quota in sorted({64, per}) if split == "development" else [per]:
            base = OUT / split / str(quota)
            sub = f"{split}/{quota}"
            summ = publish(sub + "/summary", read_json(base / "summary.json"))
            rows = []
            index = []
            witness = None
            for path in sorted(base.rglob("scored.json")):
                req = read_json(path)
                native = read_json(path.parent / "native.json")
                rid = len(index)
                index.append(
                    {
                        k: req[k]
                        for k in (
                            "root",
                            "population",
                            "stage",
                            "state",
                            "arm",
                            "policy",
                            "status",
                        )
                    }
                )
                for p in req["rows"]:
                    rows.append(
                        [
                            rid,
                            p["group"],
                            p["snapshot"],
                            p["receipt"],
                            p["prefix"],
                            p["kind"],
                            p["source"],
                            p["target"],
                            p["classification"],
                            p["unknown"],
                            p["measured"],
                            p["reference_status"],
                            p["reference"],
                        ]
                    )
                if (
                    split == "development"
                    and witness is None
                    and req["population"] == "archive"
                    and req["policy"] == "P2"
                    and req["arm"] == "F"
                ):
                    for group in native["groups"]:
                        positive = [
                            r
                            for r in group["records"]
                            if r["kind"] == "KingExposed"
                            and r["classification"] == "supported-positive"
                        ]
                        if not positive:
                            continue
                        if not any(
                            r["kind"] == "KingExposed"
                            and r["group"] == group["scope"]
                            and r["measured"] is True
                            for r in req["rows"]
                        ):
                            continue
                        witness = (req, group, path, positive[0])
                        break
            publish(
                sub + "/observations",
                dict(
                    fields=[
                        "request",
                        "group",
                        "snapshot",
                        "receipt",
                        "prefix",
                        "kind",
                        "source",
                        "target",
                        "classification",
                        "unknown",
                        "reference_value",
                        "reference_status",
                        "reference_hash",
                    ],
                    requests=index,
                    rows=rows,
                ),
            )
            publish(sub + "/preservation", read_json(base / "preservation.json"))
            pairs = read_json(base / "before-after.json")
            publish(
                sub + "/before-after", [p for p in pairs if p["kind"] == "KingExposed"]
            )
            if witness is not None:
                req, g, path, exposed = witness
                r = next(r for r in cases if r["id"] == req["root"])
                from research.cycle22.exposure import prepare

                scope = prepare(r[req["stage"]], g["rays"], req["arm"])
                with Meter(OUT / "meter", "accounting").connect() as db:
                    refs = {
                        d["native_receipt"]: d["file"]
                        for (det,) in db.execute("select details from attempts")
                        if "file" in (d := json.loads(det))
                    }
                frames = [
                    read_json(OUT / "meter" / refs[cp["receipt"]])
                    for cp in g["checkpoints"]
                ]
                publish(
                    "witnesses/archived-exposure",
                    dict(
                        root=r["id"],
                        stage=req["stage"],
                        fen=r["fen"],
                        raw=r[req["stage"]],
                        scope=scope.workspace.rays,
                        rules=[v.term for v in scope.workspace.rules],
                        result=g,
                        frames=frames,
                        reference=[
                            p
                            for p in req["rows"]
                            if p["kind"] == "KingExposed" and p["group"] == g["scope"]
                        ],
                    ),
                )
    for dst, src in [
        ("controls/attribution", "controls/summary"),
        ("controls/lifecycle", "lifecycle/verified"),
        ("witnesses/resident-read", "lifecycle/derived-frames"),
        ("diagnosis/endpoints", "losses/summary"),
        ("measurements/cycle21-partial", "partial-reference/historical"),
        ("parity/verified", "parity/verified"),
        ("performance/paired", "performance/summary"),
    ]:
        publish(dst, read_json(OUT / (src + ".json")))
    # Principal checkpoints retain both queue identities and directly observed ground/precursor presence.
    trajectories = []
    for p in sorted((OUT / "losses").glob("*-0.json")):
        r = read_json(p)
        trajectories.append(r)
    publish("diagnosis/checkpoints", trajectories)
    c = read_json(OUT / "compact-local/compact.json")
    publish("witnesses/compact", c)
    summ = read_json(OUT / "held" / str(per) / "summary.json")
    cost = read_json(OUT / "performance/summary.json")["groups"]
    controls = read_json(OUT / "controls/summary.json")["checks"]
    natural = summ["totals"]["archive_exposure_correct"] > 0
    adequate = natural and all(controls.values()) and not summ["totals"]["wrong"]
    matched = cost["all"]["median_ratio"]
    decision = (
        "C"
        if not adequate
        else "B"
        if summ["totals"]["p2_lost"] or matched is None or matched > 1.25
        else "A"
    )
    publish(
        "decision/final",
        dict(
            outcome=decision,
            per_ray=per,
            natural_chain=natural,
            controls=controls,
            held=summ["preserved_by_kind"],
            incorrect=summ["totals"]["wrong"],
            median_matched_ratio=matched,
            serving={"A": "P2", "B": "L1", "C": "experimental"}[decision],
            compact_signature=c["signature"],
        ),
    )


if __name__ == "__main__":
    assemble()
