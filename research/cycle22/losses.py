"""Four controlled capacity combinations on the original failing global inputs."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pln_chess.common import ROOT, digest, read_json
from research.cycle15.native_reasoner import render
from research.cycle19.records import record
from research.cycle20.observations import build, models, COMBINED
from research.cycle21.policy import classification
from research.cycle21.transport import Resident
from .baseline import OUT, Meter

OLD = ROOT / "artifacts/cycle21"
CAPS = ((128, 256), (256, 256), (128, 512), (256, 512))


def trajectory(case, arm, caps, fine, out, meter):
    manifest = read_json(OLD / "registration/workloads.json")
    r = manifest["development"][case]
    losses = [
        v
        for v in read_json(OLD / "diagnosis/losses.json")
        if v["arm"] == arm
        and v["state"] == r["state"]["id"]
        and v["size"] == 6
        and v["target"] == "Attack"
        and v["combined_equal_allowance"] != v["legacy"]
    ]
    assert len(losses) == 2
    w = build(r["state"], r["rays"], models()[arm])
    b = replace(COMBINED, tasks=caps[0], beliefs=caps[1])
    qs = w.queries
    checkpoints = []
    with Resident(meter) as live:
        result = live.load(w, qs, b)
        while True:
            s = result["state"]
            n = s["selected_steps"]
            queued, retained = s["queues"]
            rows = []
            terms = [render(sent[1][0]) for sent in retained]
            taskterms = [render(sent[1][0]) for sent in queued]
            for loss in losses:
                i = w.rays.index(tuple(loss["ray"])) * 3
                clear, attack, contrary = qs[i : i + 3]
                channels = [v["answer"] for v in result["readouts"][i : i + 3]]
                rows.append(
                    dict(
                        ray=loss["ray"],
                        query=attack,
                        classification=classification(*channels[1:]),
                        clear=channels[0],
                        positive=channels[1],
                        contrary=channels[2],
                        ground_retained=attack in terms,
                        ground_pending=attack in taskterms,
                        conditional_precursors=[
                            t
                            for t in terms
                            if t.startswith("(Implication ")
                            and t.endswith(attack + ")")
                        ],
                        historical_local=loss["legacy_receipt"],
                        historical_global_64=loss["baseline_receipt"],
                    )
                )
            cp = dict(
                selected=n,
                pending=len(queued),
                retained=len(retained),
                receipt=s["native_receipt"],
                snapshot=s["snapshot"],
                parent=s["parent"],
                queued_hash=digest(queued),
                retained_hash=digest(retained),
                ordered_selected=digest(result["selected"]),
                inputs=digest(s["inputs"]),
                rows=rows,
            )
            checkpoints.append(cp)
            if not queued or n >= (256 if fine else 512):
                break
            delta = 1 if fine and n >= 192 else min(64, (256 if fine else 512) - n)
            result = live.advance(w.identity, s["snapshot"], qs, delta)
    return record(
        out, dict(case=case, arm=arm, caps=caps, fine=fine, checkpoints=checkpoints)
    )


def run(out, meter, compact=False):
    runs = []
    for case in (10,) if compact else (10, 28):
        for arm in ("D-AB",) if compact else ("F", "D-AB"):
            for caps in CAPS[:1] if compact else CAPS:
                runs.append((case, arm, caps, False))
            if not compact and arm == "D-AB":
                runs.append((case, arm, CAPS[0], True))

    def one(spec):
        case, arm, caps, fine = spec
        p = out / f"{case}-{arm}-{caps[0]}-{caps[1]}-{int(fine)}.json"
        return read_json(p) if p.exists() else trajectory(*spec, p, meter)

    with ThreadPoolExecutor(max_workers=1 if compact else 2) as pool:
        data = list(pool.map(one, runs))
    rows = []
    for base in (r for r in data if tuple(r["caps"]) == CAPS[0] and not r["fine"]):
        peers = [
            r for r in data if (r["case"], r["arm"]) == (base["case"], base["arm"])
        ]
        for i in range(2):

            def points(r):
                return [
                    (
                        c["selected"],
                        c["rows"][i]["classification"],
                        c["rows"][i]["ground_retained"],
                    )
                    for c in r["checkpoints"]
                ]

            fine = next((r for r in peers if r["fine"]), None)
            traces = {str(tuple(r["caps"])): points(r) for r in peers if not r["fine"]}

            def serving(r):
                return next(
                    (
                        c
                        for c in r["checkpoints"]
                        if c["selected"] >= 384 or not c["pending"]
                    ),
                    r["checkpoints"][-1],
                )

            endpoints = {
                str(tuple(r["caps"])): serving(r)["rows"][i]["classification"]
                for r in peers
                if not r["fine"]
            }
            first = base["checkpoints"][0]["rows"][i]
            rows.append(
                dict(
                    case=base["case"],
                    arm=base["arm"],
                    ray=first["ray"],
                    query=first["query"],
                    legacy=first["historical_local"],
                    global64=first["historical_global_64"],
                    endpoints=endpoints,
                    traces=traces,
                    one_step=points(fine) if fine else [],
                    direct_ground_disappearance=any(
                        p[2] and not q[2]
                        for p, q in zip(points(fine or base), points(fine or base)[1:])
                    ),
                    belief_only_recovers=endpoints.get(str(CAPS[2]))
                    == "supported-positive",
                    task_only_recovers=endpoints.get(str(CAPS[1]))
                    == "supported-positive",
                    both_recover=endpoints.get(str(CAPS[3])) == "supported-positive",
                )
            )
    return record(
        out / "summary.json",
        dict(
            trajectories=len(data),
            rows=rows,
            scope="Native post-limit queues and matched interventions; unsampled intervals remain unresolved.",
        ),
    )


if __name__ == "__main__":
    run(OUT / "losses", Meter(OUT / "meter", "residual-losses"))
