"""Checkpoint intervals and post-limit one-step traces on preregistered scopes."""

from pln_chess.common import ROOT, read_json
from research.cycle19.records import record
from research.cycle20.observations import build, models
from .policy import execute, targets
from .registration import ARMS


def lab(out, meter, compact=False):
    m = read_json(ROOT / "artifacts/cycle21/registration/workloads.json")
    ids = m["diagnostic"]
    historical = read_json(ROOT / "artifacts/cycle20/combined-workloads.json")
    runs = []
    window = []
    wider = False
    for i in [ids[1]] if compact else ids:
        case = m["development"][i]
        for arm in ARMS if i == ids[1] and not compact else ("D-AB",):
            w = build(case["state"], case["rays"], models()[arm])
            h = next(
                v
                for v in historical
                if (v["state"], v["arm"], v["size"])
                == (w.identity.state, arm, len(w.rays))
            )
            for caps in (
                [(128, 256), (256, 512)]
                if i in ids[3:]
                and h["counts"]["remaining_tasks"]
                and any(not t["classification_equal"] for t in h["c"])
                else [(128, 256)]
            ):
                p = out / f"{i}-{arm}-{caps[0]}"
                r = (
                    read_json(p / "result.json")
                    if (p / "result.json").exists()
                    else execute(w, caps, 512, p, meter)
                )
                prev = None
                for c in r["checkpoints"]:
                    c["changes"] = (
                        []
                        if prev is None
                        else [
                            dict(
                                ray=b["ray"],
                                target=b["target"],
                                previous=a["classification"],
                                current=b["classification"],
                                positive=a["answer"] != b["answer"],
                                contrary=a["contrary"] != b["contrary"],
                            )
                            for a, b in zip(prev["targets"], c["targets"])
                            if (a["answer"], a["contrary"])
                            != (b["answer"], b["contrary"])
                        ]
                    )
                    prev = c
                runs.append(
                    dict(case=i, arm=arm, caps=caps, checkpoints=r["checkpoints"])
                )
                if caps[0] == 256:
                    base = runs[-2]["checkpoints"][-1]["targets"]
                    final = r["checkpoints"][-1]["targets"]
                    # Gate correctness separately in the isolated evaluation layer before adoption.
                    wider |= any(
                        a["classification"] == "unknown"
                        and b["classification"] == v["local"]
                        and v["local"].startswith("supported")
                        for a, b, v in zip(base, final, h["c"])
                    )
            if not compact and i in ids[1:3] and arm == "D-AB":
                state = read_json(out / f"{i}-{arm}-128/64.json")
                trace = []
                prev = r["checkpoints"][0]["targets"]
                raw_terms = {s.term for s in w.facts}
                rules = {s.term for s in w.rules}
                # Keep the one-step window resident. Re-emitting a large serialized tuple
                # exceeded the registered file-runner timeout; its attempt remains in the ledger.
                from .transport import Resident
                from research.cycle20.observations import COMBINED

                with Resident(meter) as live:
                    prefix = live.load(w, w.queries, COMBINED)
                    assert prefix["state"]["queues"] == state["queues"]
                    state = prefix["state"]
                    for n in range(32):
                        if not state["queues"][0]:
                            break
                        child = live.advance(
                            w.identity, state["snapshot"], w.queries, 1
                        )
                        term = child["selected"][0]["term"]
                        current = targets(w, child["readouts"])
                        trace.append(
                            dict(
                                step=state["selected_steps"] + 1,
                                term=term,
                                kind="raw observation"
                                if term in raw_terms
                                else "schema"
                                if term in rules
                                else "partial conditional"
                                if term.startswith("(Implication ")
                                else "ground consequence",
                                changes=[
                                    j
                                    for j, (a, b) in enumerate(zip(prev, current))
                                    if a != b
                                ],
                                receipt=child["state"]["native_receipt"],
                                snapshot=child["state"]["snapshot"],
                                parent=state["snapshot"],
                                tasks=len(child["state"]["queues"][0]),
                                beliefs=len(child["state"]["queues"][1]),
                            )
                        )
                        state = child["state"]
                        prev = current
                window.append(dict(case=i, trace=trace))
    return record(
        out / "summary.json", dict(runs=runs, windows=window, wider_recovery=wider)
    )


if __name__ == "__main__":
    from scripts.cycle21_baseline import OUT
    from .meter import Ledger

    r = lab(OUT / "diagnosis", Ledger(OUT / "meter", "diagnosis"))
    print("completed", len(r["runs"]), r["wider_recovery"])
