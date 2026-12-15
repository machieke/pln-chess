"""Re-emit final native programs and validate recorded strict science at source freeze."""

from pathlib import Path
import json
import sqlite3
from pln_chess.common import ROOT, read_json, digest
from pln_chess.pln import Runtime
from research.cycle15.native_reasoner import Sentence, Budgets
from research.cycle19.records import record
from research.cycle20.native import fresh_input, materialize, derive_expression, decode
from research.cycle20.observations import COMBINED, build, models
from .study import manifest
from .replay import raw


def run(out):
    base = Path(
        read_json(ROOT / "publication/cycle19/manifest.json")["original_local_root"]
    )
    with sqlite3.connect(out / "meter/usage.sqlite") as db:
        refs = {
            v["native_receipt"]: v["file"]
            for (d,) in db.execute("select details from attempts")
            if "file" in (v := json.loads(d))
        }

    def receipt(ref):
        r = read_json(out / "meter" / refs[ref])
        assert digest(r) == ref
        return r

    count = 0
    for p in (out / "comparison-A/rows").glob("*.json"):
        row = read_json(p)
        left, right = [
            read_json(base / "study/evaluation/raw" / (v + ".json"))
            for v in row["baseline"]
        ]
        _, defs = fresh_input(
            [Sentence(**v) for v in left["facts"]],
            [Sentence(**v) for v in left["rules"]],
        )
        qs = [left["query"], right["query"], right["contrary_query"]]
        b = Budgets(**left["budgets"])
        r = receipt(row["receipt"])
        assert r[
            "program"
        ] == f'!(import! &self "{Runtime().library}")\n' + defs + materialize(
            derive_expression("(c20tasks)", "(c20beliefs)", b), qs
        )
        queues, selected, answers, n = decode(r, qs, 1)
        assert (
            n == 1
            and len(selected) == row["selected"]
            and answers == [left["answer"], right["answer"], right["contrary"]]
        )
        assert raw(r)[0:2] == raw(left["receipt"])[0:2] == raw(right["receipt"])[0:2]
        count += 1
    m = manifest()
    panel = read_json(out / "B/summary.json")
    for row in panel["rows"]:
        c = m["development"][row["case"]]
        w = build(c["state"], c["rays"], models()[row["arm"]])
        _, defs = fresh_input(w.facts, w.rules)
        r = receipt(row["receipt"])
        assert r["program"] == defs + materialize(
            derive_expression("(c20tasks)", "(c20beliefs)", COMBINED),
            w.queries,
            save=True,
        )
        decode(r, w.queries, 1)
    lab = read_json(out / "diagnosis/summary.json")
    capacity = []
    for wide in (r for r in lab["runs"] if r["caps"] == [256, 512]):
        narrow = next(
            r
            for r in lab["runs"]
            if r["caps"] == [128, 256]
            and r["case"] == wide["case"]
            and r["arm"] == wide["arm"]
        )
        for a, b in zip(narrow["checkpoints"], wide["checkpoints"], strict=True):
            left = raw(receipt(a["receipt"]))
            right = raw(receipt(b["receipt"]))
            capacity.append(
                dict(
                    case=wide["case"],
                    allowance=a["allowance"],
                    selected_identical=left[0] == right[0],
                    queues_identical=left[1] == right[1],
                    channels_identical=left[2] == right[2],
                    receipts=[a["receipt"], b["receipt"]],
                )
            )
    assert count == 1256 and len(panel["rows"]) == 105
    return record(
        out / "verification/programs.json",
        dict(
            local=count,
            combined=len(panel["rows"]),
            final_program_bytes_equal=True,
            capacity=capacity,
        ),
    )
