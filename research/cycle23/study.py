"""Score only completed native requests. Cluster all repeated decisions by game."""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pln_chess.common import digest, read_json
from research.cycle19.records import record
from research.cycle22.study import compare
from .baseline import ART, OUT, Meter, git
from .geometry import eligible
from .model import ARMS
from .reference import measure
from .service import serve

POLICIES = ("L1", "P2")


def roots(split):
    return [
        r
        for r in read_json(ART / "registration/cohort.json")["roots"]
        if r["split"] == split
    ]


def score(raw, state):
    lengths = eligible(state)
    rows = []
    for group in raw["groups"]:
        for p in group["records"]:
            a, k = p["source"], p["target"]
            sizes = sorted(
                {
                    lengths[tuple(ray)]
                    for ray in group["rays"]
                    if ray[1] == k and (not a or ray[0] == a)
                }
            )
            ref = measure(state, group["rays"], p["kind"], k, a)
            c = p["classification"]
            supported = c.startswith("supported")
            rows.append(
                dict(
                    kind=p["kind"],
                    target=k,
                    source=a,
                    scope=group["rays"],
                    lengths=sizes,
                    receipt=group["receipt"],
                    prefix=group["selected"],
                    snapshot=group["snapshot"],
                    term=p["term"],
                    answer=p["answer"],
                    contrary=p["contrary_answer"],
                    classification=c,
                    unknown=p["unknown"],
                    measured=ref["value"],
                    reference_status=ref["status"],
                    reference=ref,
                    wrong=supported
                    and ref["value"] is not None
                    and (c == "supported-positive") != ref["value"],
                )
            )
    return rows


def run_job(root, stage, arm, policy, allowance, beliefs, out, meter):
    path = out / root["id"] / stage / arm / policy
    if (path / "scored.json").exists():
        return read_json(path / "scored.json")
    req = dict(
        root=root["id"],
        population=root["population"],
        novelty=root["novelty"],
        stage=stage,
        arm=arm,
        policy=policy,
        state=root[stage]["id"],
        rays=root["rays"],
        allowance=allowance,
        beliefs=beliefs,
    )
    try:
        # Resume scoring if execution completed before a reporting interruption.
        raw = (
            read_json(path / "native.json")
            if (path / "native.json").exists()
            else serve(
                root[stage],
                root["rays"],
                arm,
                policy,
                allowance,
                meter,
                out=path,
                caps=(128, beliefs),
            )
        )
    except (RuntimeError, ValueError, OSError) as exc:
        return record(
            path / "scored.json",
            dict(**req, status="incomplete", reason=repr(exc), rows=[]),
        )
    return record(
        path / "scored.json",
        dict(**req, status="complete", rows=score(raw, root[stage])),
    )


def study(split, allowance=64, beliefs=256):
    if split == "held":
        config = read_json(ART / "decision/freeze.json")
        assert (
            git("cat-file", "-t", "HEAD:artifacts/cycle23/decision/freeze.json")
            == "blob"
        )
        assert (allowance, beliefs) == (config["per_ray"], config["beliefs"]) or (
            allowance,
            beliefs,
        ) == (64, 256)
    out = OUT / split / f"{allowance}-{beliefs}"
    cohort = roots(split)
    meter = Meter(OUT / "meter", split)
    jobs = list(product(cohort, ("before", "after"), ARMS, POLICIES))

    def run(args):
        return run_job(*args, allowance, beliefs, out, meter)

    with ThreadPoolExecutor(3) as pool:
        requests = list(pool.map(run, jobs))
    counters = defaultdict(Counter)
    preserved = defaultdict(Counter)
    contrasts = []
    observations = []
    pending = 0
    losses = 0
    saturation = 0
    for req in requests:
        for p in req["rows"]:
            v = p["measured"]
            c = p["classification"]
            kind = p["kind"]
            key = (
                req["arm"],
                req["policy"],
                req["stage"],
                req["novelty"],
                kind,
                tuple(p["lengths"]),
            )
            counter = counters[key]
            counter["observations"] += 1
            counter[c] += 1
            if p["unknown"]:
                counter["unknown_" + p["unknown"]] += 1
            counter["wrong"] += p["wrong"]
            counter["supported_unmeasured"] += v is None and c.startswith("supported")
            counter["correct_positive"] += v is True and c == "supported-positive"
            counter["correct_contrary"] += v is False and c == "supported-negative"
            counter["measured_positive"] += v is True
            if p["unknown"] == "pending" and v is True and req["arm"] in ("S3", "L3-D"):
                pending += 1
            observations.append(
                {
                    **{
                        k: req[k]
                        for k in (
                            "root",
                            "population",
                            "novelty",
                            "arm",
                            "policy",
                            "stage",
                        )
                    },
                    **{
                        k: v
                        for k, v in p.items()
                        if k not in ("reference", "answer", "contrary")
                    },
                }
            )
    for left, right in zip(requests[::2], requests[1::2], strict=True):
        if left["status"] != "complete" or right["status"] != "complete":
            continue
        for match in compare(left, right):
            if match["left"].startswith("supported"):
                kept = match["left"] == match["right"]
                k = preserved[match["kind"]]
                k["available"] += 1
                k["kept"] += kept
                losses += not kept
                if not kept:
                    contrasts.append(
                        dict(
                            root=left["root"],
                            stage=left["stage"],
                            arm=left["arm"],
                            **match,
                        )
                    )
    for req in requests:
        if req["status"] != "complete":
            continue
        raw = read_json(
            out
            / req["root"]
            / req["stage"]
            / req["arm"]
            / req["policy"]
            / "native.json"
        )
        for g in raw["groups"]:
            if any(c["retained"] >= beliefs for c in g["checkpoints"]):
                saturation += 1
    summary = dict(
        split=split,
        roots=len(cohort),
        requests=len(requests),
        incomplete=[r for r in requests if r["status"] != "complete"],
        dependent_observations=len(observations),
        pending_measured_positive=pending,
        saturated_groups=saturation,
        lost=losses,
        losses=contrasts,
        matched=preserved,
        metrics=[
            dict(
                arm=k[0],
                policy=k[1],
                stage=k[2],
                novelty=k[3],
                kind=k[4],
                lengths=k[5],
                counts=v,
            )
            for k, v in sorted(counters.items())
        ],
    )
    record(out / "observations.json", observations)
    return record(ART / split / f"{allowance}-{beliefs}.json", summary)


def development():
    s = study("development")
    # A saturated belief queue alone does not establish retained-belief loss.
    diagnostics = []
    if s["pending_measured_positive"]:
        diagnostics.append((128, 256, study("development", 128, 256)))

    def quality(m):
        return (
            sum(v["counts"]["wrong"] for v in m["metrics"]),
            m["lost"],
            -sum(
                v["counts"]["correct_positive"]
                for v in m["metrics"]
                if v["arm"] in ("S3", "L3-D")
            ),
        )

    a, b, winner = min([(64, 256, s), *diagnostics], key=lambda t: quality(t[2]))
    return record(
        ART / "decision/freeze.json",
        dict(
            per_ray=a,
            beliefs=b,
            tasks=128,
            chunk=64,
            original=digest(s),
            diagnostics=[
                dict(per_ray=a, beliefs=b, summary=digest(m)) for a, b, m in diagnostics
            ],
            selected=digest(winner),
            arms=ARMS,
            policies=POLICIES,
        ),
    )


if __name__ == "__main__":
    import sys

    if sys.argv[1] == "development":
        development()
    elif sys.argv[1] == "held":
        cfg = read_json(ART / "decision/freeze.json")
        study("held")
        if (cfg["per_ray"], cfg["beliefs"]) != (64, 256):
            study("held", cfg["per_ray"], cfg["beliefs"])
    else:
        raise ValueError("Unknown split")
