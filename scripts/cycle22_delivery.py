"""Preserve, meter and restore the exact frozen research package."""

from collections import Counter, defaultdict
import json, re, subprocess, sys
from pathlib import Path
from pln_chess.common import read_json, write_json, digest
from research.cycle19.records import record, sha
from research.cycle22.baseline import (
    ROOT,
    START,
    BRANCH,
    ART,
    OUT,
    git,
    baseline,
    Meter,
    FIELDS,
)
from scripts import cycle15_evidence as packs
from scripts.cycle22_results import publish


def freeze():
    assert not git("status", "--porcelain")
    paths = git(
        "ls-files",
        "research/cycle22",
        "scripts/cycle22*.py",
        "tests/test_cycle22*.py",
        "artifacts/cycle22",
        "docs/cycle22/registration.md",
    ).splitlines()
    source = git("rev-parse", "HEAD")
    return record(
        OUT / "verification/source.json",
        dict(
            head=source,
            tree=git("rev-parse", "HEAD^{tree}"),
            files={p: sha(ROOT / p) for p in paths},
            start=START,
            branch=BRANCH,
        ),
    )


def verify():
    f = read_json(OUT / "verification/source.json")
    assert all(sha(ROOT / k) == v for k, v in f["files"].items())
    return f


def summarize():
    f = verify()
    historical = read_json(OUT / "preservation/verified.json")
    assert historical["source_head"] == f["head"] and historical["passed"]
    assert (
        historical["legal_rows"] == 584112
        and historical["legal_shards"] == 206
        and historical["classification_changes"] == 0
    )
    assert historical["exact_native_proof_parity"] and historical["tests"] >= 817
    assert (
        historical["negative_controls"] == 287
        and historical["history_controls"] == 27
        and historical["recoveries"] == 2
        and historical["holdouts"] == 76
    )
    commands = []
    for p in sorted((OUT / "preservation/commands").glob("*.json")):
        r = read_json(p)
        assert r["source_head"] == f["head"] and r["returncode"] == 0
        commands.append(
            dict(
                command=p.stem,
                receipt=sha(p),
                wall=r["elapsed_seconds"],
                log=r["log_sha256"],
            )
        )
    assert len(commands) == 209
    from xml.etree import ElementTree

    suites = ElementTree.parse(OUT / "preservation/tests.xml").getroot()
    teststats = {
        k: sum(int(s.get(k, 0)) for s in suites.iter("testsuite"))
        for k in ("tests", "failures", "errors", "skipped")
    }
    timing = (OUT / "history-time.log").read_text()

    def stat(key):
        return re.search(
            r"^\s*" + re.escape(key) + r":\s*(.*?)\s*$", timing, re.M
        ).group(1)

    cost = dict(
        user=float(stat("User time (seconds)")),
        system=float(stat("System time (seconds)")),
        elapsed=stat("Elapsed (wall clock) time (h:mm:ss or m:ss)"),
        peak_rss_kib=int(stat("Maximum resident set size (kbytes)")),
        cpu_scope="Full inherited driver and children, including canonical comparisons and the C22 test subset.",
    )
    prior = read_json(OUT / "superseded-history/termination.json")
    cost["superseded_run"] = prior
    cost["total_observed_cpu_seconds"] = (
        cost["user"] + cost["system"] + prior["observed_cpu_seconds"]
    )
    publish("verification/source", f)
    publish(
        "verification/preservation",
        dict(
            **historical,
            test_details=teststats,
            historical_cost=cost,
            commands=commands,
        ),
    )
    publish(
        "verification/protected", read_json(OUT / "verification/protected-final.json")
    )
    meter = Meter(OUT / "meter", "accounting")
    summary = meter.summary()
    phases = defaultdict(Counter)
    exceptions = []
    receipts = {}
    attempts = []
    with meter.connect() as db:
        for i, phase, status, bounds, details, *usage in db.execute(
            "select * from attempts order by id"
        ):
            d = json.loads(details)
            used = dict(zip(FIELDS, usage))
            row = dict(
                id=i,
                phase=phase,
                status=status,
                bounds=json.loads(bounds),
                details=d,
                charged=used,
            )
            phases[phase].update(used)
            phases[phase]["attempts"] += 1
            phases[phase]["peak_rss_kib"] = max(
                phases[phase]["peak_rss_kib"], d.get("rss", 0)
            )
            phases[phase]["wall"] += d.get("wall", 0)
            if "file" in d:
                assert digest(read_json(meter.root / d["file"])) == d["native_receipt"]
                receipts[d["native_receipt"]] = d["file"]
            if status not in ("complete", "cache-hit"):
                exceptions.append(row)
            attempts.append(row)
    assert "reserved" not in summary["statuses"] and all(
        summary["used"][k] <= summary["limits"][k] for k in FIELDS
    )
    record(OUT / "accounting/attempts.json", attempts)
    record(OUT / "accounting/receipt-index.json", receipts)
    publish("resources/summary", dict(**summary, phases=phases, historical=cost))
    publish("resources/exceptions", exceptions)


def pack():
    dst = ROOT / "publication/cycle22/manifest.json"
    packs.GROUPS = tuple(
        d.name
        for d in OUT.iterdir()
        if d.is_dir() and d.name not in ("packs", "restored-evidence")
    )
    packs.build(OUT, OUT / "packs", dst)
    m = packs.load(dst)
    names = {a["name"]: a["name"].replace("cycle15", "cycle22", 1) for a in m["assets"]}
    for a in m["assets"]:
        path = OUT / "packs" / a["name"]
        a["name"] = names[a["name"]]
        path.rename(OUT / "packs" / a["name"])
    for item in m["files"]:
        item["asset"] = names[item["asset"]]
    m["study"] = "Cycle 22"
    write_json(dst, m)
    if dst.stat().st_size >= 5 * 1024**2:
        # Keep the established manifest schema, with one compact JSON row per file.
        rows = m.pop("files")
        header = json.dumps(m, sort_keys=True, indent=2)[:-1].rstrip()
        encoded = ",\n".join(
            json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows
        )
        dst.write_text(header + ',\n  "files": [\n' + encoded + "\n  ]\n}\n")
    m = packs.load(dst)
    assert packs.verify(OUT, m)["passed"]
    target = OUT / "restored-evidence"
    assert not target.exists()
    result = packs.restore(target, OUT / "packs", m)
    assert result["passed"]
    publish(
        "verification/restoration",
        dict(
            **result,
            counts=m["counts"],
            packs=str(OUT / "packs"),
            restored=str(target),
            manifest_sha256=sha(dst),
        ),
    )


def links_content():
    paths = [
        p
        for d in (ART, ROOT / "research/cycle22", ROOT / "docs/cycle22")
        for p in d.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    ]
    paths.extend(ROOT.glob("scripts/cycle22*.py"))
    paths.extend(ROOT.glob("tests/test_cycle22*.py"))
    paths.append(ROOT / "publication/cycle22/manifest.json")
    for p in (ROOT / "docs/cycle22").glob("*.md"):
        for link in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", p.read_text()):
            if "://" not in link:
                assert (p.parent / link).is_file(), (p, link)
    record(
        ROOT / "publication/cycle22/content.json",
        dict(
            sha256={str(p.relative_to(ROOT)): sha(p) for p in sorted(paths)},
            base=START,
            branch=BRANCH,
        ),
    )


if __name__ == "__main__":
    for action in sys.argv[1:]:
        if action == "protected":
            baseline(final=True)
        else:
            {
                "freeze": freeze,
                "verify": verify,
                "summary": summarize,
                "pack": pack,
                "content": links_content,
            }[action]()
        print(action, "passed", flush=True)
