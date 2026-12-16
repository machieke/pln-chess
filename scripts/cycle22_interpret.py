"""Read-only interpretation of native sentences that survived at the frozen prefix."""

from collections import Counter
import sys
from pathlib import Path
from pln_chess.common import digest, read_json
from research.cycle15.native_reasoner import parse, render
from research.cycle16.experiments import channel
from research.cycle19.records import record
from research.cycle22.baseline import OUT, ART


def binds(pattern, ground, binding):
    if isinstance(pattern, list):
        return (
            isinstance(ground, list)
            and len(pattern) == len(ground)
            and all(binds(a, b, binding) for a, b in zip(pattern, ground))
        )
    if pattern.startswith("$"):
        if pattern not in binding:
            binding[pattern] = ground
        return binding[pattern] == ground
    return pattern == ground


def dependence():
    counts = Counter()
    examples = []
    observations = []
    for phase in ("development", "held"):
        quota = read_json(ART / "decision/freeze.json")["per_ray"]
        for path in sorted((OUT / phase / str(quota)).glob("*/**/native.json")):
            raw = read_json(path)
            for g in raw["groups"]:
                snapshot = read_json(
                    path.parent / "snapshots" / (g["ticket"]["group"] + ".json")
                )
                assert snapshot["snapshot"] == g["snapshot"]
                for a in g["records"]:
                    if a["kind"] != "Attack" or a["classification"] != "unknown":
                        continue
                    clear = next(
                        r
                        for r in g["records"]
                        if r["kind"] == "Clear"
                        and (r["source"], r["target"]) == (a["source"], a["target"])
                    )
                    if not channel(clear["answer"]):
                        continue
                    ground = [parse(clear["term"]), parse(a["term"])]
                    for sentence in snapshot["queues"][1]:
                        (term, tv), stamps = sentence[1:]
                        if term[0] != "Implication" or not binds(term[1:], ground, {}):
                            continue
                        overlap = sorted(set(clear["answer"]["stamps"]) & set(stamps))
                        if not overlap:
                            continue
                        counts[(phase, raw["arm"], raw["policy"])] += 1
                        obs = dict(
                            split=phase,
                            arm=raw["arm"],
                            policy=raw["policy"],
                            state=raw["state"],
                            scope=g["scope"],
                            ray=[a["source"], a["target"]],
                            query=a["term"],
                            snapshot=g["snapshot"],
                            receipt=g["receipt"],
                            ground_premise=clear["term"],
                            conditional=render(term),
                            shared_stamps=overlap,
                        )
                        observations.append(obs)
                        if not examples or not any(
                            e["arm"] == raw["arm"] and e["split"] == phase
                            for e in examples
                        ):
                            examples.append(
                                dict(
                                    **obs,
                                    native_conditional=sentence,
                                    native_clear=clear["retained"],
                                )
                            )
                        break
    return dict(
        method="Ground-unify both sides of each retained implication against the actual scoped Clear and unsupported Attack. Intersect native stamps on the returned premise and retained conditional.",
        interpretation="This candidate composition fails the disjoint-stamp requirement. Other explanations for absence are not excluded.",
        counts=[
            dict(split=k[0], arm=k[1], policy=k[2], observations=v)
            for k, v in sorted(counts.items())
        ],
        matched_observations=observations,
        examples=examples,
    )


def role_measurements():
    from copy import deepcopy
    from research.cycle22.reference import measure

    r = next(
        r
        for r in read_json(ART / "registration/roots.json")["roots"]
        if r["id"] == "root_development_mixed"
    )
    result = []
    for path in sorted((OUT / "controls").glob("*/native.json")):
        name = path.parent.name
        s = deepcopy(r["after"] if name == "two-open" else r["before"])

        def piece(i):
            return next(p for p in s["pieces"] if p["id"] == i)

        if name == "wrong-attacker":
            piece("b")["owner"] = "white"
        elif name == "wrong-king-owner":
            piece("k")["owner"] = "black"
        elif name == "nonking":
            piece("k")["kind"] = "queen"
        elif name == "wrong-actor":
            s["actor"] = "black"
        elif name == "partial-path":
            s["unknown"].append([4, 3])
        elif name == "reflected":
            for p in s["pieces"]:
                p["cell"][0] = 7 - p["cell"][0]
        elif name == "renamed":
            for p in s["pieces"]:
                p["id"] = "n_" + digest(p["id"])[:20]
        elif name == "remove-piece":
            s["pieces"].remove(piece("b"))
        if name in (
            "wrong-attacker",
            "wrong-king-owner",
            "nonking",
            "wrong-actor",
            "partial-path",
            "reflected",
            "renamed",
            "remove-piece",
        ):
            s["id"] = "state_" + digest([name, s])[:24]
        native = read_json(path)
        for group in native["groups"]:
            assert group["raw"] == digest(s)
            for p in group["records"]:
                if p["kind"] not in ("Attack", "KingExposed"):
                    continue
                ref = measure(s, group["rays"], p["kind"], p["target"], p["source"])
                result.append(
                    dict(
                        control=name,
                        ray=p["source"],
                        target=p["target"],
                        kind=p["kind"],
                        scope=group["rays"],
                        raw=group["raw"],
                        physical_or_scoped_reference=ref["value"],
                        reference_status=ref["status"],
                        classification=p["classification"],
                        receipt=group["receipt"],
                        completion_witnesses=ref["witnesses"],
                        intervention="input-withdrawal"
                        if name.startswith(("withdraw", "withheld", "missing"))
                        else "observed-state",
                    )
                )
    return result


def original_global_parity(trajectories):
    import json
    from research.cycle22.baseline import ROOT, Meter

    old = ROOT / "artifacts/cycle21"
    groups = read_json(old / "development/G.json")
    old_index = read_json(old / "resources/receipt-index.json")
    old_meter = (
        Path(
            read_json(ROOT / "publication/cycle21/manifest.json")["original_local_root"]
        )
        / "meter"
    )
    with Meter(OUT / "meter", "interpretation").connect() as db:
        new_index = {
            d["native_receipt"]: d["file"]
            for (details,) in db.execute("select details from attempts")
            if "file" in (d := json.loads(details))
        }
    workloads = read_json(old / "registration/workloads.json")["development"]
    rows = []
    for traj in trajectories:
        case = workloads[traj["case"]]
        req = next(
            r
            for r in groups["requests"]
            if (r["state"], r["arm"], r["size"])
            == (case["state"]["id"], traj["arm"], 6)
        )
        (key,) = req["groups_reused"]
        original = groups["groups"][key]
        assert sorted(original["scope"]) == sorted(case["rays"])
        assert all(c["inputs"] == original["inputs"] for c in traj["checkpoints"])
        if traj["caps"] != [128, 256]:
            continue
        matched = []
        for c, h in zip(traj["checkpoints"], original["checkpoints"], strict=True):
            left = read_json(OUT / "meter" / new_index[c["receipt"]])
            right = read_json(old_meter / old_index[h])
            assert digest(left) == c["receipt"] and digest(right) == h
            assert (
                left["program"] == right["program"]
                and left["stdout"] == right["stdout"]
            )
            matched.append(
                dict(
                    selected=c["selected"],
                    old=h,
                    new=c["receipt"],
                    program=digest(left["program"]),
                    stdout=digest(left["stdout"]),
                )
            )
        rows.append(
            dict(
                case=traj["case"],
                arm=traj["arm"],
                group=key,
                inputs=original["inputs"],
                matched=matched,
            )
        )
    return rows


def shared_king_scopes():
    raw = read_json(
        OUT / "development/64/root_development_mixed/after/F/P2/native.json"
    )
    rows = [
        dict(scope=g["rays"], ticket=g["ticket"], receipt=g["receipt"], native=p)
        for g in raw["groups"]
        for p in g["records"]
        if p["kind"] == "KingExposed"
    ]
    assert len(rows) == 2 and len({r["native"]["term"] for r in rows}) == 1
    assert all(r["native"]["classification"] == "supported-positive" for r in rows)
    return rows


def main(out):
    result = dependence()
    ledger = read_json(ART / "diagnosis/endpoints.json")["rows"]
    checkpoints = read_json(ART / "diagnosis/checkpoints.json")
    interpreted = []
    for row in ledger:
        runs = [
            r for r in checkpoints if (r["case"], r["arm"]) == (row["case"], row["arm"])
        ]
        base = next(r for r in runs if r["caps"] == [128, 256])
        narrow = []
        for c in base["checkpoints"]:
            target = next(t for t in c["rows"] if t["ray"] == row["ray"])
            narrow.append(
                dict(
                    selected=c["selected"],
                    ground_in_tasks=target["ground_pending"],
                    ground_in_beliefs=target["ground_retained"],
                    clear_in_beliefs=channel(target["clear"]),
                    receipt=c["receipt"],
                )
            )
        one = row["one_step"]
        disappear = [q[0] for p, q in zip(one, one[1:]) if p[2] and not q[2]]
        interpreted.append(
            dict(
                case=row["case"],
                arm=row["arm"],
                ray=row["ray"],
                disappearance_steps=disappear,
                narrow=narrow,
                belief_only_recovers=row["belief_only_recovers"],
                task_only_recovers=row["task_only_recovers"],
                both_recover=row["both_recover"],
            )
        )
    return record(
        out,
        dict(
            dependence=result,
            separate_p2_exposures=shared_king_scopes(),
            original_global_replays=original_global_parity(checkpoints),
            role_measurements=role_measurements(),
            endpoint_targets=interpreted,
            negative_exposure_channel="unavailable in the frozen schema",
        ),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
