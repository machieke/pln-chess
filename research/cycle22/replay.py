"""Fresh strict same-input parity against every distinct Cycle 21 P2 group."""

from concurrent.futures import ThreadPoolExecutor
from pln_chess.common import ROOT, digest, read_json
from research.cycle19.records import record
from research.cycle20.native import decode
from .baseline import OUT, ART, Meter
from .resident import Workspaces


def run():
    old = ROOT / "artifacts/cycle21"
    m = read_json(old / "registration/workloads.json")
    index = read_json(old / "resources/receipt-index.json")
    from pathlib import Path

    raw = (
        Path(
            read_json(ROOT / "publication/cycle21/manifest.json")["original_local_root"]
        )
        / "meter"
    )
    counts = {}
    jobs = []
    for phase in ("development", "holdout"):
        groups = read_json(old / phase / "P2.json")
        states = {
            c["state"]["id"]: c["state"]
            for c in m["development" if phase == "development" else "held"]
        }
        arms = {
            k: req["arm"] for req in groups["requests"] for k in req["groups_reused"]
        }
        counts[phase] = len(groups["groups"])
        for key, row in groups["groups"].items():
            jobs.append(
                (phase, key, row, states[row["generation"]["state"]], arms[key])
            )
    assert counts == {"development": 108, "holdout": 102}
    meter = Meter(OUT / "meter", "verify-c21-parity")

    def exercise(args):
        phase, key, previous, state, arm = args
        dst = OUT / "parity" / phase / (key + ".json")
        if dst.exists():
            return read_json(dst)
        frames = []
        with Workspaces(meter) as host:
            (t,) = host.replace(state, previous["scope"], arm, legacy=True)
            for i, ref in enumerate(previous["checkpoints"]):
                if i:
                    t = host.advance(t)
                scope, s, frame = host.capture(t)
                original = read_json(raw / index[ref])
                assert (
                    digest(original) == ref and s["identity"] == previous["generation"]
                )
                assert digest(s["inputs"]) == previous["inputs"]
                assert (
                    frame["program"] == original["program"]
                    and frame["stdout"] == original["stdout"]
                )
                q, selected, answers, n = decode(frame, scope.workspace.queries, 1)
                assert q == s["queues"] and n == 1
                frames.append(
                    dict(
                        fresh=digest(frame),
                        previous=ref,
                        program=digest(frame["program"]),
                        output=digest(frame["stdout"]),
                        selected=len(selected),
                        readouts=len(answers),
                        pending=len(q[0]),
                        retained=len(q[1]),
                    )
                )
            assert s["selected_steps"] == previous["selected"]
        return record(dst, dict(phase=phase, group=key, frames=frames, fresh=True))

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(exercise, jobs))
    return record(
        OUT / "parity/verified.json",
        dict(
            groups=counts,
            frames=sum(len(r["frames"]) for r in rows),
            rows=rows,
            fresh=210,
            reused=0,
            passed=True,
        ),
    )


if __name__ == "__main__":
    run()
