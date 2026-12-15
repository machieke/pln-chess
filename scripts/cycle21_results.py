"""Publish measured scientific projections while keeping complete receipts in local packs."""

from collections import Counter
import sqlite3
import json
from statistics import median
from pln_chess.common import ROOT, read_json
from research.cycle19.records import record
from scripts.cycle21_baseline import OUT

DEST = ROOT / "artifacts/cycle21"


def copy(source, target):
    value = read_json(OUT / source)
    if (DEST / target).exists():
        assert read_json(DEST / target) == value, target
        return value
    return record(DEST / target, value)


def results():
    from research.cycle21.analysis import attribution

    if not (OUT / "attribution/summary.json").exists():
        attribution(OUT)
    for name in ("capacity", "selection", "final"):
        copy(f"decision/{name}.json", f"decision/{name}.json")
    for folder in ("development", "holdout"):
        copy(folder + "/summary.json", folder + "/summary.json")
        for p in ("L1", "P2", "G"):
            files = sorted((OUT / folder / "rows").glob("*-" + p + ".json"))
            if not files:
                continue
            groups = {}
            rows = []
            for path in files:
                r = read_json(path)
                dest = {}
                for k, v in r["groups"].items():
                    dest[k] = v["reused"]
                    core = {x: y for x, y in v.items() if x != "reused"}
                    if k in groups:
                        assert core == groups[k]
                    groups[k] = core
                rows.append(
                    dict(
                        **{k: v for k, v in r.items() if k != "groups"},
                        groups_reused=dest,
                    )
                )
            record(DEST / folder / (p + ".json"), dict(groups=groups, requests=rows))
    for src, dst in [
        ("attribution/summary.json", "diagnosis/summary.json"),
        ("attribution/losses.json", "diagnosis/losses.json"),
        ("attribution/scopes.json", "diagnosis/scopes.json"),
        ("diagnosis/summary.json", "diagnosis/checkpoints.json"),
        ("comparison-A/summary.json", "parity/local.json"),
        ("B/summary.json", "parity/combined.json"),
        ("final-compact/verified.json", "witnesses/continuation.json"),
        ("final-compact/frames.json", "witnesses/native-frames.json"),
        ("final-races/verified.json", "witnesses/races.json"),
        ("source_removal/verified.json", "witnesses/observation-removal.json"),
        ("evidence/verified.json", "witnesses/model-and-occupancy.json"),
        ("anchors/summary.json", "witnesses/anchors.json"),
        ("native-controls/verified.json", "witnesses/selection-controls.json"),
        ("native-controls/identity.json", "witnesses/physical-observations.json"),
        ("development-timing/samples.json", "performance/development.json"),
        ("benchmark/samples.json", "performance/paired.json"),
        ("service-cost/samples.json", "performance/serving.json"),
    ]:
        copy(src, dst)
    losses = read_json(OUT / "attribution/losses.json")
    transient = []
    for loss in losses:
        if (
            not loss["additional_work_recovered"]
            or loss["combined_equal_allowance"] == loss["legacy"]
        ):
            continue
        row = next(
            read_json(p)
            for p in (OUT / "development/rows").glob("*-" + loss["arm"] + "-G.json")
            if (r := read_json(p))["state"] == loss["state"]
            and r["size"] == loss["size"]
        )
        group = next(iter(row["groups"]))
        cp = read_json(OUT / "development/groups" / group / "result.json")[
            "checkpoints"
        ]
        trace = []
        for c in cp:
            target = next(
                t
                for t in c["targets"]
                if t["ray"] == loss["ray"] and t["target"] == loss["target"]
            )
            trace.append(
                dict(
                    allowance=c["allowance"],
                    selected=c["selected"],
                    pending=c["pending"],
                    receipt=c["receipt"],
                    classification=target["classification"],
                    answer=target["answer"],
                    contrary=target["contrary"],
                )
            )
        transient.append(
            dict(
                state=loss["state"],
                arm=loss["arm"],
                ray=loss["ray"],
                target=loss["target"],
                trace=trace,
            )
        )
    record(
        DEST / "diagnosis/stability.json",
        dict(
            ever_recovered=sum(r["additional_work_recovered"] for r in losses),
            recovered_at_serving_endpoint=sum(
                r["combined_equal_allowance"] == r["legacy"] for r in losses
            ),
            transient=transient,
            unrecovered=sum(r["unresolved_recovery"] for r in losses),
        ),
    )
    samples = read_json(OUT / "benchmark/samples.json")
    serving = read_json(OUT / "service-cost/samples.json")
    stats = []
    for i in range(6):
        group = [v for v in samples if v["workload"] == i]
        base = sorted(
            [v for v in group if v["comparator"] == "L1"], key=lambda x: x["rep"]
        )
        other = sorted(
            [v for v in group if v["comparator"] == "selected"], key=lambda x: x["rep"]
        )
        assert len(base) == len(other) == 7
        r = dict(
            workload=i,
            case=base[0]["case"],
            arm=base[0]["arm"],
            matched_repetitions=sum(
                a["classifications"] == b["classifications"]
                for a, b in zip(base, other)
            ),
        )
        for k, values in [("l1", base), ("selected", other)]:
            r[k] = dict(
                policy=values[0]["policy"],
                classifications=values[0]["classifications"],
                support=sum(
                    s.startswith("supported") for s in values[0]["classifications"]
                ),
            )
            for col in (
                "wall",
                "cpu",
                "rss",
                "starts",
                "derivations",
                "frames",
                "selectors",
                "input_bytes",
                "output_bytes",
                "requested_steps",
                "selected",
                "pending",
                "retained",
                "native_wall",
                "construction",
                "parse",
                "persist",
            ):
                x = [v[col] for v in values]
                r[k][col] = dict(median=median(x), range=[min(x), max(x)])
        ratio = [
            b["wall"] / a["wall"]
            for a, b in zip(base, other)
            if a["classifications"] == b["classifications"]
        ]
        r["matched_wall_ratio"] = median(ratio) if ratio else None
        stats.append(r)
    service = {}
    for mode in sorted({v["mode"] for v in serving}):
        x = [v["wall"] for v in serving if v["mode"] == mode]
        service[mode] = dict(median=median(x), range=[min(x), max(x)])
    record(
        DEST / "performance/summary.json",
        dict(workloads=stats, serving=service, paired_repetitions=7),
    )
    with sqlite3.connect(OUT / "meter/usage.sqlite") as db:
        routed = {
            json.loads(d).get("native_receipt"): json.loads(d).get("file")
            for (d,) in db.execute("select details from attempts")
        }
    failure = next(
        r
        for r in read_json(OUT / "final-races/verified.json")["races"]
        if r["mode"] == "interrupt"
    )
    copy("meter/" + routed[failure["failed_frame"]], "witnesses/interrupted-frame.json")
    r = read_json(OUT / "diagnosis/30-D-AB-128/result.json")
    for c in r["checkpoints"]:
        copy(
            "meter/" + routed[c["receipt"]], f"witnesses/crossing-{c['allowance']}.json"
        )


def final():
    for src, dst in [
        ("verification/source-freeze.json", "source-freeze.json"),
        ("verification/protected-final.json", "protected-final.json"),
        ("verification/programs.json", "parity/final-programs.json"),
        ("preservation/verified.json", "preservation.json"),
        ("accounting/summary.json", "resources/summary.json"),
        ("accounting/receipt-index.json", "resources/receipt-index.json"),
    ]:
        copy(src, dst)
    rows = read_json(OUT / "accounting/attempts.json")
    for i in range(0, len(rows), 500):
        record(DEST / "resources" / f"attempts-{i // 500 + 1}.json", rows[i : i + 500])
    counts = Counter(
        r["phase"]
        for r in rows
        if r["status"]
        in ("failed", "refused", "interrupted", "superseded", "operation-failed")
    )
    record(
        DEST / "resources/exceptions.json",
        dict(
            by_phase=counts,
            attempts=[
                r
                for r in rows
                if r["status"]
                in (
                    "failed",
                    "refused",
                    "interrupted",
                    "superseded",
                    "operation-failed",
                )
            ],
        ),
    )


if __name__ == "__main__":
    import sys

    for name in sys.argv[1:]:
        globals()[name]()
