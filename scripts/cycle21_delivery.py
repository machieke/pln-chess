"""Freeze, verify, and pack the additive research delivery."""

from collections import Counter
import json
from pln_chess.common import ROOT, read_json, digest, write_json
from research.cycle19.records import record, sha
from research.cycle21.meter import Ledger, FIELDS
from scripts.cycle21_baseline import START, BRANCH, OUT, git


def freeze():
    assert (
        not git("status", "--porcelain") and git("branch", "--show-current") == BRANCH
    )
    paths = [
        p
        for p in git("diff", "--name-only", START).splitlines()
        if p.endswith((".py", ".pl"))
        or "/registration/" in p
        or "/decision/" in p
        or p.endswith("research-registration.md")
    ]
    return record(
        OUT / "verification/source-freeze.json",
        dict(
            head=git("rev-parse", "HEAD"),
            tree=git("rev-parse", "HEAD^{tree}"),
            baseline=START,
            files={p: sha(ROOT / p) for p in paths},
        ),
    )


def verify():
    f = read_json(OUT / "verification/source-freeze.json")
    assert all(sha(ROOT / k) == v for k, v in f["files"].items())
    return f


def accounting():
    l = Ledger(OUT / "meter", "audit")
    s = l.summary()
    phases = {}
    rows = []
    receipts = {}
    with l.connect() as db:
        for i, phase, status, bounds, details, *usage in db.execute(
            "select * from attempts order by id"
        ):
            d = json.loads(details)
            requested = json.loads(bounds)
            row = dict(
                id=i,
                phase=phase,
                status=status,
                requested=requested,
                charged=usage,
                details=d,
            )
            rows.append(row)
            c = phases.setdefault(phase, Counter())
            c.update(dict(zip(FIELDS, usage)))
            c["requested_steps"] += requested[3]
            c["cache_hits"] += status == "cache-hit"
            for k in ("host_cpu", "input_bytes", "output_bytes", "persist_seconds"):
                c[k] += d.get(k, 0) or 0
            c["rss_high_water_kib"] = max(c["rss_high_water_kib"], d.get("rss") or 0)
            if "file" in d:
                r = read_json(l.root / d["file"])
                assert digest(r) == d["native_receipt"]
                receipts[d["native_receipt"]] = d["file"]
    assert "reserved" not in s["statuses"] and all(
        s["used"][k] <= s["limits"][k] for k in FIELDS
    )
    record(OUT / "accounting/attempts.json", rows)
    record(OUT / "accounting/receipt-index.json", receipts)
    semantic = {}
    for phase in ("development", "holdout"):
        physical = set()
        assigned = set()
        requested = 0
        for path in (OUT / phase / "rows").glob("*.json"):
            r = read_json(path)
            for t in r["targets"]:
                requested += 1
                physical.add((r["state"], tuple(t["ray"]), t["target"]))
                assigned.add(
                    (
                        r["state"],
                        r["size"],
                        r["arm"],
                        r["policy"],
                        tuple(t["ray"]),
                        t["target"],
                    )
                )
        semantic[phase] = dict(
            requested=requested,
            unique_state_ray_target=len(physical),
            unique_scoped_assignments=len(assigned),
        )
    return record(
        OUT / "accounting/summary.json",
        dict(
            **s,
            phases=phases,
            verified_native_receipts=len(receipts),
            semantic_targets=semantic,
            selected_on_complete=sum(
                r["charged"][3] for r in rows if r["status"] == "complete"
            ),
            retained_interruption_bound=sum(
                r["charged"][3]
                for r in rows
                if r["status"] in ("failed", "interrupted")
            ),
            failed_or_retired=[
                r["id"]
                for r in rows
                if r["status"]
                in ("failed", "interrupted", "superseded", "operation-failed")
            ],
            scope="Through final source verification; exact-SHA published work extends this ledger externally. Interrupted work retains reservation. Resident shutdown charged one additional CPU second per start.",
        ),
    )


def pack():
    from scripts import cycle15_evidence as t

    dst = ROOT / "publication/cycle21/manifest.json"
    t.GROUPS = tuple(
        sorted(
            d.name
            for d in OUT.iterdir()
            if d.is_dir() and d.name not in ("packs", "restored-evidence")
        )
    )
    t.build(OUT, OUT / "packs", dst)
    m = t.load(dst)
    names = {a["name"]: a["name"].replace("cycle15", "cycle21", 1) for a in m["assets"]}
    for a in m["assets"]:
        old = a["name"]
        a["name"] = names[old]
        (OUT / "packs" / old).rename(OUT / "packs" / a["name"])
    for item in m["files"]:
        item["asset"] = names[item["asset"]]
    m["study"] = "Cycle 21"
    write_json(dst, m)
    m = t.load(dst)
    assert t.verify(OUT, m)["passed"]
    restored = t.restore(OUT / "restored-evidence", OUT / "packs", m)
    assert restored["passed"]
    return record(
        ROOT / "artifacts/cycle21/restoration.json",
        dict(
            **restored,
            manifest_sha256=sha(dst),
            counts=m["counts"],
            packs=str(OUT / "packs"),
        ),
    )


if __name__ == "__main__":
    import sys

    for name in sys.argv[1:]:
        globals()[name]()
        print(name, "complete", flush=True)
