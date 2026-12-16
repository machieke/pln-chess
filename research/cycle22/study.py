"""Registered study execution, segregated post-execution scoring and development freeze."""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import subprocess
from pln_chess.common import digest, read_json
from research.cycle19.records import record
from research.cycle21.registration import ARMS
from .baseline import ART, OUT, Meter, git
from .service import serve

POLICIES = ("L1", "P2")


def roots(split):
    return [
        r
        for r in read_json(ART / "registration/roots.json")["roots"]
        if r["split"] == split
    ]


def run_request(r, stage, arm, policy, allowance, out, meter):
    from .reference import measure

    path = out / r["id"] / stage / arm / policy
    if (path / "scored.json").exists():
        return read_json(path / "scored.json")
    state = r[stage]
    raw = serve(state, r["rays"], arm, policy, allowance, meter, out=path)
    rows = []
    for group in raw["groups"]:
        for p in group["records"]:
            ref = measure(state, group["rays"], p["kind"], p["target"], p["source"])
            c = p["classification"]
            supported = c in ("supported-positive", "supported-negative")
            wrong = (
                supported
                and ref["value"] is not None
                and (c == "supported-positive") != ref["value"]
            )
            rows.append(
                dict(
                    kind=p["kind"],
                    target=p["target"],
                    source=p["source"],
                    classification=c,
                    term=p["term"],
                    answer_hash=digest(p["answer"]),
                    contrary_hash=digest(p["contrary_answer"]),
                    unknown=p["unknown"],
                    scope=group["rays"],
                    group=group["scope"],
                    prefix=group["selected"],
                    snapshot=group["snapshot"],
                    receipt=group["receipt"],
                    measured=ref["value"],
                    reference_status=ref["status"],
                    reference=digest(ref),
                    wrong=wrong,
                )
            )
            refpath = path / "references" / (digest(ref) + ".json")
            if not refpath.exists():
                record(refpath, ref)
    return record(
        path / "scored.json",
        dict(
            root=r["id"],
            population=r["population"],
            stage=stage,
            state=state["id"],
            arm=arm,
            policy=policy,
            allowance=allowance,
            rows=rows,
            wall=raw["wall"],
            status=raw["status"],
        ),
    )


def compare(left, right):
    matches = []
    for p in left["rows"]:
        if p["kind"] == "Conditional":
            continue
        matched = [
            q
            for q in right["rows"]
            if (q["kind"], q["source"], q["target"])
            == (p["kind"], p["source"], p["target"])
            and set(map(tuple, p["scope"])).issubset(set(map(tuple, q["scope"])))
        ]
        if len(matched) != 1:
            raise ValueError("Missing or ambiguous assigned P2 group")
        q = matched[0]
        matches.append(
            dict(
                kind=p["kind"],
                ray=p["scope"][0],
                left=p["classification"],
                right=q["classification"],
                left_receipt=p["receipt"],
                right_receipt=q["receipt"],
            )
        )
    return matches


def study(split, allowance):
    if split == "held":
        assert (
            git("cat-file", "-t", "HEAD:artifacts/cycle22/decision/freeze.json")
            == "blob"
        )
        assert read_json(ART / "decision/freeze.json")["per_ray"] == allowance
    cohort = roots(split)
    out = OUT / split / str(allowance)
    configurations = list(product(cohort, ("before", "after"), ARMS, POLICIES))
    # One shared SQLite ledger charges every process and native operation.
    meter = Meter(OUT / "meter", split)

    def job(args):
        return run_request(*args, allowance, out, meter)

    with ThreadPoolExecutor(max_workers=3) as pool:
        requests = list(pool.map(job, configurations))
    groups = defaultdict(Counter)
    combined = Counter()
    matches = []
    pairs = []
    for req in requests:
        by = (req["population"], req["arm"], req["policy"])
        for p in req["rows"]:
            c = p["classification"]
            v = p["measured"]
            k = p["kind"]
            both = [groups[by + (k,)], combined]
            for counter in both:
                counter["observations"] += 1
                counter[c] += 1
                counter["wrong"] += p["wrong"]
                counter["refused"] += 0
                counter["incomplete"] += 0
                counter["correct_positive"] += v is True and c == "supported-positive"
                counter["correct_contrary"] += v is False and c == "supported-negative"
                counter["unmeasured"] += v is None
                counter["supported_unmeasured"] += v is None and c.startswith(
                    "supported"
                )
                counter["measured_positive"] += v is True
                counter["measured_negative"] += v is False
                if p["unknown"]:
                    counter["unknown_" + p["unknown"]] += 1
            if k == "KingExposed":
                combined["exposure_correct"] += v is True and c == "supported-positive"
                combined["exposure_pending"] += p["unknown"] == "pending"
                combined["archive_exposure_correct"] += (
                    req["population"] == "archive"
                    and v is True
                    and c == "supported-positive"
                )
    for l, r in zip(requests[::2], requests[1::2], strict=True):
        assert (l["root"], l["stage"], l["arm"]) == (r["root"], r["stage"], r["arm"])
        for m in compare(l, r):
            if m["left"].startswith("supported"):
                preserved = m["left"] == m["right"]
                combined["p2_lost"] += not preserved
                matches.append(
                    dict(
                        root=l["root"],
                        stage=l["stage"],
                        arm=l["arm"],
                        preserved=preserved,
                        **m,
                    )
                )
    index = {(r["root"], r["stage"], r["arm"], r["policy"]): r for r in requests}
    for root, arm, policy in product(cohort, ARMS, POLICIES):
        b, a = [index[root["id"], s, arm, policy] for s in ("before", "after")]
        for old in b["rows"]:
            if old["kind"] == "Conditional":
                continue
            new = next(
                p
                for p in a["rows"]
                if (p["kind"], p["target"], p["source"], p["scope"])
                == (old["kind"], old["target"], old["source"], old["scope"])
            )
            pairs.append(
                dict(
                    root=root["id"],
                    population=root["population"],
                    arm=arm,
                    policy=policy,
                    kind=old["kind"],
                    source=old["source"],
                    target=old["target"],
                    scope=old["scope"],
                    before=old["classification"],
                    after=new["classification"],
                    ref_before=old["measured"],
                    ref_after=new["measured"],
                    before_receipt=old["receipt"],
                    after_receipt=new["receipt"],
                )
            )
    record(out / "before-after.json", pairs)
    record(out / "preservation.json", matches)
    return record(
        out / "summary.json",
        dict(
            split=split,
            allowance=allowance,
            requests=len(requests),
            metrics=[
                dict(population=k[0], arm=k[1], policy=k[2], kind=k[3], counts=c)
                for k, c in sorted(groups.items())
            ],
            totals=combined,
            preserved_by_kind={
                k: dict(
                    total=sum(v["kind"] == k for v in matches),
                    kept=sum(v["preserved"] and v["kind"] == k for v in matches),
                )
                for k in ("Clear", "Attack", "KingExposed")
            },
            paired=len(pairs),
            pairs_digest=digest(pairs),
            matches_digest=digest(matches),
        ),
    )


def develop():
    primary = study("development", 64)
    secondary = (
        study("development", 128) if primary["totals"]["exposure_pending"] else None
    )
    a = primary["totals"]
    if secondary:
        b = secondary["totals"]
        use = (
            b["exposure_correct"] > a["exposure_correct"]
            and b["wrong"] <= a["wrong"]
            and b["p2_lost"] <= a["p2_lost"]
        )
    else:
        use = False
    return record(
        ART / "decision/freeze.json",
        dict(
            per_ray=128 if use else 64,
            primary=digest(primary),
            secondary=digest(secondary) if secondary else None,
            primary_totals=a,
            secondary_totals=secondary["totals"] if secondary else None,
            capacities=[128, 256],
            chunk=64,
            policies=POLICIES,
            arms=ARMS,
        ),
    )


if __name__ == "__main__":
    import sys

    if sys.argv[1] == "development":
        develop()
    elif sys.argv[1] == "held":
        study("held", read_json(ART / "decision/freeze.json")["per_ray"])
    else:
        raise ValueError("Unknown study split")
