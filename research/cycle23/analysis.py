"""Interpret frozen native results, retaining per-query and clustered denominators."""

from collections import Counter, defaultdict
import gzip, json
from pln_chess.common import digest, read_json
from research.cycle15.native_reasoner import parse
from research.cycle19.records import record, sha
from scripts.cycle22_interpret import binds
from .baseline import ART, OUT, Meter
from .model import ARMS, model


def compressed(path, value):
    raw = json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(gzip.compress(raw, mtime=0))
    return sha(path)


def audit_controls():
    cube = read_json(ART / "controls/occupancy.json")
    cube_fail = []
    for row in cube:
        d = row["decisions"]
        p = row["pattern"]
        arm = row["arm"]
        clear = "supported-positive" if p == "EEE" and arm != "Z3" else "unknown"
        attack = (
            "supported-negative"
            if "O" in p
            else "supported-positive"
            if p == "EEE" and arm in ("S3", "L3-D")
            else "unknown"
        )
        expected = dict(
            Clear=clear,
            Attack=attack,
            KingExposed="supported-positive"
            if attack == "supported-positive"
            else "unknown",
        )
        if any(d[k] != v for k, v in expected.items()):
            cube_fail.append(dict(pattern=p, arm=arm, expected=expected, observed=d))
    assert len({(r["arm"], r["pattern"]) for r in cube}) == 108
    trials = read_json(ART / "controls/contrasts.json")

    def cls(name, kind, source=None):
        rows = [
            r["classification"]
            for r in trials[name]["rows"]
            if (r["source"], r["kind"]) == (source, kind)
        ]
        assert len(rows) == 1
        return rows[0]

    pos = "supported-positive"
    neg = "supported-negative"
    u = "unknown"
    checks = {
        k: cls(k, "KingExposed") == v
        for k, v in {
            "actor": u,
            "king-owner": u,
            "source-owner": u,
            "kind": u,
            "reflect": pos,
            "rename": pos,
            "mixed-open": pos,
            "mixed-blocked-three": pos,
            "unknown": u,
            "blocked": u,
            "no-extension": u,
            "no-terminal": u,
            "no-exposure": u,
            "withdraw-paths-0": pos,
            "withdraw-paths-1": pos,
            "withdraw-paths-2": u,
            "transpose-OEE": u,
            "transpose-EEU": u,
            "all-supplied": pos,
            "refit": pos,
        }.items()
    }
    checks.update(
        blocked_three=cls("mixed-blocked-three", "Attack", "a") == neg,
        open_two=cls("mixed-blocked-three", "Attack", "b") == pos,
        exposure_withdrawn_attack_intact=cls("no-exposure", "Attack", "a") == pos,
        terminal_withdrawn_clear_intact=cls("no-terminal", "Clear", "a") == pos,
        irrelevant=cls("irrelevant", "Attack", "a") == pos,
    )
    back = read_json(ART / "controls/backward.json")
    return dict(
        cube_failures=cube_fail,
        checks=checks,
        backward=dict(
            supported=sum(r["counts"].get("supported", 0) for r in back),
            kept=sum(r["counts"].get("kept", 0) for r in back),
            losses=[r for r in back if r["losses"]],
        ),
    )


def report():
    cfg = read_json(ART / "decision/freeze.json")
    cohort = read_json(ART / "registration/cohort.json")["roots"]
    controls = audit_controls()
    summaries = {}
    examples = {}
    same = {}
    outcomes = []
    all_rows = []
    pairs = Counter()
    for split in ("development", "held"):
        group = f"{cfg['per_ray']}-{cfg['beliefs']}"
        totals = read_json(ART / split / (group + ".json"))
        summaries[split] = totals
        rawdir = OUT / split / group
        rows = read_json(rawdir / "observations.json")
        all_rows.extend(dict(split=split, **r) for r in rows)
        states = {}
        for r in rows:
            key = (
                r["root"],
                r["policy"],
                r["arm"],
                r["kind"],
                r["source"],
                r["target"],
                tuple(map(tuple, r["scope"])),
            )
            states.setdefault(key, {})[r["stage"]] = r["classification"]
        for k, st in states.items():
            assert st.keys() == {"before", "after"}
            pairs[split, k[1], k[2], k[3], st["before"], st["after"]] += 1
        for path in sorted(rawdir.rglob("native.json")):
            raw = read_json(path)
            arm = raw["arm"]
            policy = raw["policy"]
            root = next(r for r in cohort if r["id"] == path.parents[3].name)
            stage = path.parents[2].name
            for g in raw["groups"]:
                for p in g["records"]:
                    ray = [p["source"], p["target"]]
                    if p["kind"] != "Attack" or ray != root["primary"]:
                        continue
                    clear = next(
                        v
                        for v in g["records"]
                        if v["kind"] == "Clear" and [v["source"], v["target"]] == ray
                    )
                    king = next(
                        v
                        for v in g["records"]
                        if v["kind"] == "KingExposed" and v["target"] == ray[1]
                    )
                    if (
                        arm == "L3-S"
                        and clear["classification"] == "supported-positive"
                        and p["classification"] == "unknown"
                    ):
                        snap = read_json(
                            path.parent / "snapshots" / (g["ticket"]["group"] + ".json")
                        )
                        for sentence in snap["queues"][1]:
                            term, tv = sentence[1]
                            if term[0] != "Implication" or not binds(
                                term[1:], [parse(clear["term"]), parse(p["term"])], {}
                            ):
                                continue
                            overlap = sorted(
                                set(clear["answer"]["stamps"]) & set(sentence[2])
                            )
                            if overlap:
                                same.setdefault(split, []).append(
                                    dict(
                                        root=root["id"],
                                        stage=stage,
                                        policy=policy,
                                        prefix=g["selected"],
                                        receipt=g["receipt"],
                                        clear=clear["term"],
                                        attack=p["term"],
                                        overlap=overlap,
                                        native_clear=clear["retained"],
                                        native_conditional=sentence,
                                    )
                                )
                                break
                    sole = sum(r[1] == ray[1] for r in g["rays"]) == 1
                    if not (
                        split == "held"
                        and sole
                        and clear["classification"]
                        == p["classification"]
                        == king["classification"]
                        == "supported-positive"
                    ):
                        continue
                    scored = read_json(path.parent / "scored.json")["rows"]
                    if not all(
                        any(
                            z["term"] == v["term"]
                            and z["receipt"] == g["receipt"]
                            and z["measured"] is True
                            for z in scored
                        )
                        for v in (clear, p, king)
                    ):
                        continue
                    k = (arm, policy)
                    if k not in examples:
                        snap = read_json(
                            path.parent / "snapshots" / (g["ticket"]["group"] + ".json")
                        )
                        raw_receipts = []
                        with Meter(OUT / "meter", "accounting").connect() as db:
                            for c in g["checkpoints"]:
                                entry = db.execute(
                                    "select details from attempts where details like ? limit 1",
                                    ("%" + c["receipt"] + "%",),
                                ).fetchone()
                                rec = read_json(
                                    OUT / "meter" / json.loads(entry[0])["file"]
                                )
                                assert digest(rec) == c["receipt"]
                                raw_receipts.append(rec)
                        name = f"witnesses/{arm}-{policy}.json.gz"
                        h = compressed(
                            ART / name,
                            dict(
                                root=root["id"],
                                stage=stage,
                                state=root[stage],
                                ray=ray,
                                native=g,
                                snapshot=snap,
                                frames=raw_receipts,
                            ),
                        )
                        examples[k] = dict(
                            root=root["id"],
                            stage=stage,
                            receipt=g["receipt"],
                            file=name,
                            sha256=h,
                        )
    classified = [r for r in all_rows if r["kind"] != "Conditional"]
    conflicts = sum(r["classification"] == "conflicting" for r in classified)
    wrong = sum(r["wrong"] for r in classified)
    dependent = {s: len(rows) for s, rows in same.items()}
    stamps = {s: rows[0] for s, rows in same.items() if rows}
    learned = all((a, "L1") in examples for a in ("S3", "L3-D"))
    controls_ok = (
        all(controls["checks"].values())
        and not controls["cube_failures"]
        and not controls["backward"]["losses"]
    )
    complete = all(not s["incomplete"] for s in summaries.values())
    outcome = (
        "C"
        if not (learned and controls_ok and complete and not wrong and not conflicts)
        else ("B" if any(s["lost"] for s in summaries.values()) else "A")
    )
    for split, s in summaries.items():
        by = defaultdict(Counter)
        for r in s["metrics"]:
            by[r["arm"], r["policy"], tuple(r["lengths"]), r["kind"]].update(
                r["counts"]
            )
        outcomes.extend(
            dict(split=split, arm=k[0], policy=k[1], lengths=k[2], kind=k[3], counts=c)
            for k, c in sorted(by.items())
        )
    return record(
        ART / "decision/final.json",
        dict(
            outcome=outcome,
            controls=controls,
            held_sole_source=[
                dict(arm=k[0], policy=k[1], **v) for k, v in examples.items()
            ],
            dependence_count=dependent,
            dependence_examples=stamps,
            metrics=outcomes,
            matched={s: v["matched"] for s, v in summaries.items()},
            wrong=wrong,
            conflicts=conflicts,
            complete=complete,
            root_counts={s: v["roots"] for s, v in summaries.items()},
            observations={s: v["dependent_observations"] for s, v in summaries.items()},
            paired=[
                dict(
                    split=k[0],
                    policy=k[1],
                    arm=k[2],
                    kind=k[3],
                    before=k[4],
                    after=k[5],
                    n=v,
                )
                for k, v in sorted(pairs.items())
            ],
            observation_file=compressed(ART / "results/observations.json.gz", all_rows),
            models={a: model(a).version for a in ARMS},
        ),
    )


if __name__ == "__main__":
    report()
