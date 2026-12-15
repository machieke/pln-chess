"""Re-execute local legacy pairs with a multi-readout native call and raw-token comparisons."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from pln_chess.common import ROOT, digest, read_json
from research.cycle15.native_reasoner import Sentence, Budgets
from research.cycle19.records import record, sha
from research.cycle20.native import derive
from research.cycle20.state import Identity
from research.cycle20.compatibility import projected, old_pair, differences
from .meter import Ledger


def raw(receipt):
    selected = []
    states = []
    channels = []
    for line in receipt["stdout"].splitlines():
        if line.startswith("(SELECTED "):
            selected.append(line)
        elif line.startswith(("(C20STATE ", "(C15STATE ")):
            states.append(line.split(" ", 1)[1])
        elif line.startswith("(C20READ "):
            channels.append(line.split(" ", 2)[2])
        elif line.startswith(("(C15ANSWER ", "(C15CONTRARY ")):
            channels.append(line.split(" ", 1)[1])
    return selected, states, channels


def run(out, meter, workers=4):
    archive = Path(
        read_json(ROOT / "publication/cycle19/manifest.json")["original_local_root"]
    )
    sources = {
        (r["root"], r["variant"], r["arm"]): r
        for p in (archive / "study/evaluation/rows").glob("*.json")
        if (r := read_json(p))
    }
    index = read_json(ROOT / "artifacts/cycle20/comparison-A-index.json")

    def one(row):
        path = out / "rows" / (row["key"] + ".json")
        if path.exists():
            return read_json(path)
        old = []
        for ref in row["baseline_proofs"]:
            p = archive / "study/evaluation/raw" / (ref + ".json")
            assert sha(p) == ref
            old.append(read_json(p))
        a, b = old
        assert all(
            a[k] == b[k] for k in ("facts", "rules", "budgets", "marginals", "api")
        )
        facts = [Sentence(**s) for s in a["facts"]]
        rules = [Sentence(**s) for s in a["rules"]]
        src = sources[row["root"], row["variant"], row["arm"]]
        meta = src["native"]
        ident = Identity.create(
            meta["scope"]["state_id"],
            src["environment"],
            meta["generation"] or meta["model"],
            "cycle19-local",
        )
        qs = [a["query"], b["query"], b["contrary_query"]]
        budget = Budgets(**a["budgets"])
        res = derive(facts, rules, qs, ident, budget)
        trace, state, answers = raw(res["receipt"])
        diffs = [differences(p, v) for p, v in zip(projected(res, qs), old)]
        for i, v in enumerate(old):
            t, s, c = raw(v["receipt"])
            for k, ok in [
                ("selected_tokens", t == trace),
                ("queue_tokens", s == state),
                ("channel_tokens", c == (answers[:1] if i == 0 else answers[1:])),
                (
                    "input_tokens",
                    [
                        l.replace("c15", "c20", 1)
                        for l in v["receipt"]["program"].splitlines()
                        if l.startswith("(= (c15")
                    ]
                    == [
                        l
                        for l in res["receipt"]["program"].splitlines()
                        if l.startswith("(= (c20")
                    ],
                ),
            ]:
                if not ok:
                    diffs[i].append(k)
        fresh = None
        if row["fresh_legacy_differences"] is not None or any(diffs):
            rerun = old_pair(facts, rules, qs, budget)
            fresh = [
                differences(p, v)
                + ([] if raw(p["receipt"]) == raw(v["receipt"]) else ["raw_tokens"])
                for p, v in zip(rerun, old)
            ]
        assert digest(res["state"]["inputs"]) == row["input_hash"]
        return record(
            path,
            dict(
                key=row["key"],
                baseline=row["baseline_proofs"],
                receipt=res["state"]["native_receipt"],
                differences=diffs,
                old_rerun=fresh,
                selected=len(trace),
            ),
        )

    with meter.files(), ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(one, index))
    return record(
        out / "summary.json",
        dict(
            pairs=len(rows),
            stages=2 * len(rows),
            mismatches=[
                r["key"]
                for r in rows
                if any(r["differences"]) or any(r["old_rerun"] or [])
            ],
            fresh_old_pairs=sum(r["old_rerun"] is not None for r in rows),
            selected=sum(r["selected"] for r in rows),
        ),
    )


if __name__ == "__main__":
    from scripts.cycle21_baseline import OUT

    print(run(OUT / "comparison-A", Ledger(OUT / "meter", "comparison-A")), flush=True)
