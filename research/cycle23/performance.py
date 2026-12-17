"""Serial alternating cold pairs and independently asserted resident read classes."""

from statistics import median
from pln_chess.common import read_json
from research.cycle19.records import record
from research.cycle22.performance import measured, decisions
from research.cycle22.study import compare
from .baseline import ART, OUT, Meter
from .controls import fixture, MIXED, PRIMARY
from .residency import read_sample
from .service import serve, workspaces
from .study import roots


def register():
    cohort = roots("development")
    config = read_json(ART / "decision/freeze.json")
    out = OUT / "development" / f"{config['per_ray']}-{config['beliefs']}"
    multi = [r for r in cohort if len(r["rays"]) == 2][:2]
    panel = (multi + [r for r in cohort if r not in multi])[:4]
    samples = {}
    for root in cohort:
        for stage in ("before", "after"):
            raw = read_json(out / root["id"] / stage / "L3-D/L1/native.json")
            for g in raw["groups"]:
                if len(g["checkpoints"]) != 1 or g["rays"] != [root["primary"]]:
                    continue
                q = next(p for p in g["records"] if p["kind"] == "KingExposed")
                key = (
                    "positive"
                    if q["classification"] == "supported-positive"
                    else "unknown"
                )
                if key == "unknown" and q["answer"] is not None:
                    continue
                samples.setdefault(
                    key,
                    dict(
                        root=root["id"],
                        stage=stage,
                        arm="L3-D",
                        ray=root["primary"],
                        query=q["term"],
                        answer=q["answer"],
                        prefix=g["selected"],
                        original_receipt=g["receipt"],
                    ),
                )
    if set(samples) != {"positive", "unknown"}:
        raise ValueError("Both read classes required")
    return record(
        ART / "decision/timing-fixtures.json",
        dict(
            archive=[r["id"] for r in panel],
            constructed=["EEE", "OEE"],
            samples=samples,
            repetitions=5,
        ),
    )


def run():
    reg = read_json(ART / "decision/timing-fixtures.json")
    config = read_json(ART / "decision/freeze.json")
    cohort = {r["id"]: r for r in roots("development")}
    panels = [(k, cohort[k]["after"], cohort[k]["rays"]) for k in reg["archive"]]
    panels.extend(
        (pattern, fixture(pattern), MIXED if pattern == "EEE" else PRIMARY)
        for pattern in reg["constructed"]
    )
    meter = Meter(OUT / "meter", "timing")
    out = OUT / "performance"
    cold = []
    reads = []
    for name, state, rays in panels:
        for rep in range(reg["repetitions"]):
            path = out / name / str(rep)
            if (path / "sample.json").exists():
                cold.append(read_json(path / "sample.json"))
                continue
            outputs = {}
            timings = {}
            for policy in ("L1", "P2") if rep % 2 == 0 else ("P2", "L1"):
                outputs[policy], timings[policy] = measured(
                    meter,
                    lambda: serve(
                        state,
                        rays,
                        "L3-D",
                        policy,
                        config["per_ray"],
                        meter,
                        out=path / policy,
                        caps=(128, config["beliefs"]),
                    ),
                )
            matched = compare(decisions(outputs["L1"]), decisions(outputs["P2"]))
            cold.append(
                record(
                    path / "sample.json",
                    dict(
                        root=name,
                        rep=rep,
                        rays=len(rays),
                        scope=rays,
                        timings=timings,
                        matched=all(x["left"] == x["right"] for x in matched),
                        comparison=matched,
                        ratio=timings["P2"]["wall"] / timings["L1"]["wall"],
                    ),
                )
            )
    for rep in range(reg["repetitions"]):
        for kind, sample in reg["samples"].items():
            root = cohort[sample["root"]]
            stage = sample["stage"]
            with workspaces(meter) as host:
                result = read_sample(
                    host,
                    meter,
                    root[stage],
                    sample["ray"],
                    sample["arm"],
                    sample["answer"],
                    kind == "positive",
                )
                assert result["prefix"] == sample["prefix"]
                _, correction = measured(
                    meter,
                    lambda: host.replace(
                        root["before" if stage == "after" else "after"],
                        [sample["ray"]],
                        sample["arm"],
                    ),
                )
                reads.append(dict(kind=kind, rep=rep, **result, correction=correction))
    summary = {
        k: {
            field: median(r[field]["wall"] for r in reads if r["kind"] == k)
            for field in ("native", "cache", "correction")
        }
        for k in ("positive", "unknown")
    }
    return record(
        ART / "performance/timing.json",
        dict(
            cold=cold,
            resident=reads,
            median_seconds=summary,
            multi_pairs=sum(r["rays"] > 1 for r in cold),
            matched_pairs=sum(r["matched"] for r in cold),
        ),
    )


if __name__ == "__main__":
    import sys

    register() if sys.argv[1] == "register" else run()
