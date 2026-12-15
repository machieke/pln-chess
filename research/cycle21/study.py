"""Registered panel, isolated post-execution scoring, frozen selection and paired timing."""

from collections import Counter
from pathlib import Path
from statistics import median
from pln_chess.common import ROOT, digest, read_json
from research.cycle19.records import record
from research.cycle19.measurements import bindings, clearance, influence
from research.cycle20.observations import build, models
from .policy import run_policy, key
from .registration import ARMS, POLICIES
from .meter import Ledger, Refusal
from .replay import raw


def manifest():
    return read_json(ROOT / "artifacts/cycle21/registration/workloads.json")


def casekey(r):
    return r["state"], r["size"], r["arm"]


def direction(s):
    return {"supported-positive": True, "supported-negative": False}.get(s)


def score(r, state):
    for t in r["targets"]:
        bound, reason = bindings(state, *t["ray"])
        value = (
            (clearance if t["target"] == "Clear" else influence)(state, bound)["value"]
            if bound
            else None
        )
        d = direction(t["classification"])
        t["reference"] = value
        t["wrong"] = value is not None and d is not None and value != d
    return r


def freeze_capacity(out):
    lab = read_json(out / "diagnosis/summary.json")
    wrong = 0
    for r in lab["runs"]:
        if r["caps"][0] == 256:
            t = r["checkpoints"][-1]["targets"]
            state = manifest()["development"][r["case"]]["state"]
            wrong += sum(v["wrong"] for v in score(dict(targets=t), state)["targets"])
    caps = [256, 512] if lab["wider_recovery"] and not wrong else [128, 256]
    return record(
        out / "decision/capacity.json",
        dict(
            caps=caps,
            wider_recovery=lab["wider_recovery"],
            wider_wrong=wrong,
            diagnosis=digest(lab),
        ),
    )


def attempt(case, arm, p, caps, dest, meter, reuse=True):
    try:
        r = run_policy(case, arm, p, caps, dest, meter, reuse=reuse)
    except (Refusal, TimeoutError, RuntimeError, ValueError) as e:
        status = "refused" if isinstance(e, Refusal) else "incomplete"
        meter.event(status, error=repr(e), state=case["state"]["id"], arm=arm, policy=p)
        r = dict(
            policy=p,
            state=case["state"]["id"],
            arm=arm,
            size=len(case["rays"]),
            population=case["population"],
            groups={},
            status=status,
            error=repr(e),
            targets=[
                dict(ray=list(ray), target=t, classification=status)
                for ray in sorted(case["rays"])
                for t in ("Clear", "Attack")
            ],
        )
    return score(r, case["state"])


def panel(out, phase, meter):
    m = manifest()
    caps = read_json(out / "decision/capacity.json")["caps"]
    held = phase == "holdout"
    policies = (
        list(
            dict.fromkeys(["L1", read_json(out / "decision/selection.json")["policy"]])
        )
        if held
        else POLICIES
    )
    cases = m["held" if held else "development"]
    rows = []
    for i, case in enumerate(cases):
        for arm in ARMS:
            for p in policies:
                target = out / phase / "rows" / f"{i}-{arm}-{p}.json"
                if target.exists():
                    r = read_json(target)
                else:
                    r = record(
                        target,
                        attempt(case, arm, p, caps, out / phase / "groups", meter),
                    )
                rows.append(r)
    comparison = summarize(rows)
    return record(
        out / phase / "summary.json",
        dict(
            requests=len(rows),
            statistics=comparison,
            populations={
                pop: summarize([r for r in rows if r["population"] == pop])
                for pop in sorted({r["population"] for r in rows})
            },
        ),
    )


def summarize(rows):
    l1 = {casekey(r): r for r in rows if r["policy"] == "L1"}
    counts = {}
    for r in rows:
        base = l1[casekey(r)]
        assert len(base["targets"]) == len(r["targets"]) == 2 * r["size"]
        for t, b in zip(r["targets"], base["targets"]):
            assert (t["ray"], t["target"]) == (b["ray"], b["target"])
            c = counts.setdefault(r["policy"], {}).setdefault(t["target"], Counter())
            c["targets"] += 1
            c[t["classification"]] += 1
            c["wrong"] += t["wrong"]
            c["unmeasured"] += t["reference"] is None
            before, after = (
                direction(b["classification"]),
                direction(t["classification"]),
            )
            c["l1_supported"] += before is not None
            c["preserved"] += before is not None and before == after
            c["lost"] += before is not None and before != after
            c["gained"] += before is None and after is not None
            c["flipped"] += before is not None and after is not None and before != after
    return counts


def timing(out, stage, meter):
    m = manifest()
    caps = read_json(out / "decision/capacity.json")["caps"]
    samples = []
    selection = stage == "development-timing"
    chosen = None if selection else read_json(out / "decision/selection.json")["policy"]
    for rep in range(1 if selection else 7):
        for j, (i, arm) in enumerate(m["benchmark"]):
            policies = (
                list(POLICIES[j % 3 :] + POLICIES[: j % 3])
                if selection
                else ["L1", chosen][:: (-1 if rep % 2 else 1)]
            )
            for order, p in enumerate(policies):
                dest = out / stage / f"{rep}-{j}-{order}"
                path = dest / "sample.json"
                if path.exists():
                    v = read_json(path)
                else:
                    r = attempt(
                        m["development"][i], arm, p, caps, dest / "groups", meter, False
                    )
                    g = list(r["groups"].values())
                    executions = [
                        read_json(dest / "groups" / k / "result.json")
                        for k in r["groups"]
                    ]
                    frames = [cp for v in executions for cp in v["checkpoints"]]
                    v = record(
                        path,
                        dict(
                            rep=rep,
                            workload=j,
                            case=i,
                            arm=arm,
                            policy=p,
                            order=order,
                            comparator=(
                                "development"
                                if selection
                                else (
                                    "L1"
                                    if (order == 0) == (rep % 2 == 0)
                                    else "selected"
                                )
                            ),
                            wall=r.get("wall"),
                            construction=r.get("construction"),
                            cpu=sum(x["native_cpu"] for x in g),
                            starts=len(executions),
                            derivations=len(frames),
                            frames=len(frames) + len(executions),
                            selectors=sum(
                                len(v["queries"]) * len(v["checkpoints"])
                                for v in executions
                            ),
                            input_bytes=sum(v["cost"]["input_bytes"] for v in frames),
                            output_bytes=sum(v["cost"]["output_bytes"] for v in frames),
                            requested_steps=r.get(
                                "allowance", 64 * len(m["development"][i]["rays"])
                            ),
                            rss=max((x["rss"] for x in g), default=0),
                            parse=sum(x["parse"] for x in g),
                            native_wall=sum(x["native_wall"] for x in g),
                            persist=sum(x["persistence"] for x in g),
                            selected=sum(x["selected"] for x in g),
                            pending=sum(x["pending"] for x in g),
                            retained=sum(x["retained"] for x in g),
                            status=r["status"],
                            classifications=[t["classification"] for t in r["targets"]],
                            receipts=[x["receipt"] for x in g],
                        ),
                    )
                samples.append(v)
    return record(out / stage / "samples.json", samples)


def selection(out):
    dev = read_json(out / "development/summary.json")
    samples = read_json(out / "development-timing/samples.json")
    controls = {
        n: read_json(out / n / file)["passed"]
        for n, file in [
            ("anchors", "summary.json"),
            ("native-controls", "verified.json"),
            ("compact", "verified.json"),
            ("races", "verified.json"),
            ("evidence", "verified.json"),
            ("source_removal", "verified.json"),
        ]
    }
    from .checks import spatial_acceptance

    controls["occupancy_and_transforms"] = spatial_acceptance(
        read_json(out / "evidence/verified.json")
    )
    base = {s["workload"]: s for s in samples if s["policy"] == "L1"}
    criteria = {}
    candidates = []
    for p in POLICIES:
        ds = dev["statistics"][p]
        ss = [s for s in samples if s["policy"] == p]
        ratio = (
            median(s["wall"] / base[s["workload"]]["wall"] for s in ss)
            if all(s["wall"] for s in ss + list(base.values()))
            else None
        )
        gates = dict(
            preserves=all(not v["lost"] for v in ds.values()),
            correct=all(not v["wrong"] for v in ds.values()),
            complete=all(
                not sum(v.get(k, 0) for k in ("refused", "incomplete", "conflicting"))
                for v in ds.values()
            ),
            integrity=all(controls.values()),
            cost=ratio is not None and ratio <= 0.90,
        )
        criteria[p] = dict(gates=gates, median_ratio=ratio)
        if p != "L1" and all(gates.values()):
            candidates.append(
                (
                    median(s["wall"] for s in ss),
                    median(s["cpu"] for s in ss),
                    median(s["rss"] for s in ss),
                    POLICIES.index(p),
                    p,
                )
            )
    chosen = min(candidates)[-1] if candidates else "L1"
    return record(
        out / "decision/selection.json",
        dict(
            policy=chosen,
            criteria=criteria,
            controls=controls,
            development=digest(dev),
            samples=digest(samples),
        ),
    )


def adjudicate(out):
    h = read_json(out / "holdout/summary.json")
    chosen = read_json(out / "decision/selection.json")["policy"]
    ok = all(
        not sum(
            v.get(k, 0)
            for k in ("wrong", "lost", "refused", "incomplete", "conflicting")
        )
        for v in h["statistics"][chosen].values()
    )
    return record(
        out / "decision/final.json",
        dict(
            selected=chosen,
            serving=chosen if ok else "L1",
            held_acceptance=ok,
            outcome=("A" if chosen != "L1" and ok else "B") if ok else "C",
            holdout=digest(h),
        ),
    )


def compare_b(out, meter):
    hist = read_json(ROOT / "artifacts/cycle20/combined-workloads.json")
    archive = Path(
        read_json(ROOT / "publication/cycle20/manifest.json")["original_local_root"]
    )
    index = read_json(ROOT / "artifacts/cycle20/receipt-index.json")
    m = manifest()
    caps = read_json(out / "decision/capacity.json")["caps"]
    rows = []

    def old(ref):
        receipt = read_json(archive / index[ref])["receipt"]
        assert digest(receipt) == ref
        return receipt

    for h in hist:
        i, c = next(
            (i, c)
            for i, c in enumerate(m["development"])
            if c["state"]["id"] == h["state"] and len(c["rays"]) == h["size"]
        )
        w = build(c["state"], c["rays"], models()[h["arm"]])
        job = key(w, caps, 64 * len(w.rays))
        if caps == [128, 256]:
            r = read_json(out / "development/groups" / job / "result.json")
        else:
            from .policy import execute

            dest = out / "B/groups" / job
            r = (
                read_json(dest / "result.json")
                if (dest / "result.json").exists()
                else execute(w, (128, 256), 64, dest, meter)
            )
        cp = r["checkpoints"][0]
        new = read_json(out / "meter" / cp["cost"]["file"])
        assert digest(new) == cp["receipt"]
        t, s, q = raw(new)
        original = old(h["receipt"])
        dif = []
        if (t, s, q) != raw(original):
            dif.append("combined raw")
        defs = lambda prog: [v for v in prog.splitlines() if v.startswith("(= (c20")]
        if defs(new["program"]) != defs(original["program"]):
            dif.append("ordered input")
        for j in range(len(w.rays)):
            for u, indices in [(0, [3 * j]), (1, [3 * j + 1, 3 * j + 2])]:
                a, b, d = raw(old(h["fresh_separate_receipts"][4 * j + u]))
                if (a, b, d) != (t, s, [q[k] for k in indices]):
                    dif.append([j, u, "separate raw"])
        if [v["classification"] for v in cp["targets"]] != [
            v["combined"] for v in h["c"]
        ]:
            dif.append("classification")
        rows.append(
            dict(
                case=i,
                arm=h["arm"],
                targets=2 * len(w.rays),
                receipt=cp["receipt"],
                source=h["receipt"],
                differences=dif,
            )
        )
    return record(
        out / "B/summary.json",
        dict(
            workspaces=len(rows),
            targets=sum(r["targets"] for r in rows),
            mismatches=sum(bool(r["differences"]) for r in rows),
            rows=rows,
        ),
    )


if __name__ == "__main__":
    import sys
    from scripts.cycle21_baseline import OUT

    for name in sys.argv[1:]:
        meter = Ledger(OUT / "meter", name)
        if name in ("development", "holdout"):
            panel(OUT, name, meter)
        elif name in ("benchmark", "development-timing"):
            timing(OUT, name, meter)
        elif name == "baseline-B":
            compare_b(OUT, meter)
        else:
            globals()[name](OUT)
        print(name, "complete", flush=True)
