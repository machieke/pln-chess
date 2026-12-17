"""Check protected identities and publish a restorable compact evidence inventory."""

import argparse
from collections import Counter
import json, re, subprocess, sys, tarfile
from pathlib import Path
from xml.etree import ElementTree
import chess
from pln_chess.common import ROOT, digest, read_json
from pln_chess.pln import Runtime
from research.cycle19.records import record, sha
from research.cycle23.baseline import (
    START,
    BRANCH,
    ART,
    OUT,
    SHARED,
    inventory,
    git,
    Meter,
)
from scripts import cycle14_evidence as c14, cycle15_evidence as packs

SCIENCE = "6f0b4aed0d9e658f9abeb47b5a75a722e4e86444"


def installed():
    rt = Runtime()
    rt.verify()
    rev = subprocess.check_output(
        ["git", "-C", str(rt.runner.parent), "rev-parse", "HEAD"], text=True
    ).strip()
    assert rev == rt.manifest["petta"]["commit"]
    prev = read_json(ROOT / "artifacts/cycle22/verification/installed.json")
    result = dict(
        petta_checkout=rev,
        pln_sha256=sha(rt.library),
        pln_revision=rt.version,
        python=sys.version.split()[0],
        python_chess=chess.__version__,
        swipl=subprocess.check_output(["swipl", "--version"], text=True).strip(),
        models_file=sha(ROOT / "artifacts/cycle19/learning/models.json"),
        legal=sha(ROOT / "artifacts/cycle12/model/C12-default.json"),
    )
    assert (
        all(v == prev[k] for k, v in result.items() if k != "python")
        and result["python"] == rt.manifest["python"]
    )
    return result


def protection():
    before = read_json(OUT / "baseline/files.json")
    after, summary = inventory()
    baseline = read_json(ART / "registration/baseline.json")
    assert digest(before) == baseline["digest"] and before.keys() == after.keys()
    changes = [p for p in before if before[p] != after[p]]
    assert changes == [SHARED]
    patch = git("diff", START, "--", SHARED)
    assert (
        git("diff", "--name-only", START, "--diff-filter=MDCRT").splitlines() == changes
    )
    manifests = {}
    for c in range(14, 23):
        path = ROOT / f"publication/cycle{c}/manifest.json"
        if c == 14:
            check = c14.verify(
                Path("/data/pln-chess-cycle6-delivery"), c14.load_manifest(path)
            )
            assets = []
        else:
            m = packs.load(path)
            base = Path(m["original_local_root"])
            check = packs.verify(base, m)
            assets = [sha(base / "packs" / a["name"]) for a in m["assets"]]
            assert assets == [a["sha256"] for a in m["assets"]]
        assert check["passed"]
        manifests[c] = dict(manifest=sha(path), content=check, assets=assets)
    return record(
        ART / "verification/protected.json",
        dict(
            passed=True,
            start=START,
            tracked=len(before),
            starting_digest=digest(before),
            final_digest=digest(after),
            shared_edit=dict(
                path=SHARED,
                original=before[SHARED],
                final=after[SHARED],
                reviewed_patch=patch,
            ),
            manifests=manifests,
            dependencies=installed(),
            historical_endpoint_witnesses=dict(
                file="artifacts/cycle22/diagnosis/endpoints.json",
                hash=sha(ROOT / "artifacts/cycle22/diagnosis/endpoints.json"),
                cases=[
                    dict(
                        case=r["case"],
                        arm=r["arm"],
                        query=r["query"],
                        endpoints=r["endpoints"],
                    )
                    for r in read_json(
                        ROOT / "artifacts/cycle22/diagnosis/endpoints.json"
                    )["rows"]
                ],
            ),
        ),
    )


def preservation():
    out = OUT / "preservation"
    s = read_json(out / "verified.json")
    assert s["source_head"] == SCIENCE and s["passed"] and s["checkout_clean"]
    assert (
        s["legal_shards"],
        s["legal_rows"],
        s["classification_changes"],
        s["negative_controls"],
        s["history_controls"],
        s["recoveries"],
        s["holdouts"],
    ) == (206, 584112, 0, 287, 27, 2, 76) and s["exact_native_proof_parity"]
    assert s["proof_parity_sha256"] == sha(out / "proof-parity.json")
    cmds = {}
    for f in (out / "commands").glob("*.json"):
        r = read_json(f)
        assert (
            r["source_head"] == SCIENCE
            and r["returncode"] == 0
            and sha(Path(r["log"])) == r["log_sha256"]
        )
        cmds[f.stem] = sha(f)
    assert len(cmds) == 209
    tests = ElementTree.parse(out / "tests.xml").getroot()
    counts = {
        k: sum(int(a.get(k, 0)) for a in tests.iter("testsuite"))
        for k in ("tests", "failures", "errors", "skipped")
    }
    assert counts["tests"] == s["tests"] and not (
        counts["failures"] or counts["errors"]
    )
    timing = (OUT / "history-time.log").read_text()

    def field(name):
        return re.search(
            r"^\s*" + re.escape(name) + r":\s*(.*?)\s*$", timing, re.M
        ).group(1)

    cost = dict(
        user=float(field("User time (seconds)")),
        system=float(field("System time (seconds)")),
        wall=field("Elapsed (wall clock) time (h:mm:ss or m:ss)"),
        peak_rss_kib=int(field("Maximum resident set size (kbytes)")),
    )
    return record(
        ART / "verification/preservation.json",
        dict(
            **s,
            test_results=counts,
            commands=cmds,
            frozen_tree=git("rev-parse", SCIENCE + "^{tree}"),
            historical_cost=cost,
        ),
    )


def resources():
    meter = Meter(OUT / "meter", "accounting")
    summary = meter.summary()
    assert "reserved" not in summary["statuses"] and all(
        summary["used"][k] <= v for k, v in summary["limits"].items()
    )
    phases = {}
    exceptions = []
    with meter.connect() as db:
        for i, phase, status, bounds, details, *usage in db.execute(
            "select * from attempts order by id"
        ):
            p = phases.setdefault(phase, Counter())
            p.update(
                dict(
                    zip(
                        (
                            "starts",
                            "derivations",
                            "frames",
                            "selected",
                            "selectors",
                            "cpu",
                        ),
                        usage,
                    )
                )
            )
            d = json.loads(details)
            if "file" in d:
                assert digest(read_json(meter.root / d["file"])) == d["native_receipt"]
            if status not in ("complete", "cache-hit"):
                exceptions.append(dict(id=i, phase=phase, status=status, details=d))
    return record(
        ART / "verification/resources.json",
        dict(**summary, phases=phases, exceptions=exceptions),
    )


def package():
    target = ROOT / "publication/cycle23/manifest.json"
    store = OUT / "packs"
    if target.exists() or store.exists():
        raise ValueError("Choose an unused pack generation")
    store.mkdir()
    entries = []
    objects = {}
    for p in sorted(OUT.rglob("*")):
        if not p.is_file() or p.is_relative_to(store):
            continue
        if p.is_symlink():
            raise ValueError(f"Unexpected symlink {p}")
        h = sha(p)
        objects.setdefault(h, p)
        entries.append(
            dict(
                path=str(p.relative_to(OUT)),
                sha256=h,
                bytes=p.stat().st_size,
                mode=0o644,
            )
        )
    assets = []
    names = {}
    used = 0
    pack = None
    limit = 512 * 1024**2
    try:
        for h, p in sorted(objects.items()):
            size = p.stat().st_size
            needed = 512 + ((size + 511) // 512) * 512
            if needed + 10240 > limit:
                raise ValueError(f"File exceeds registered pack size: {p}")
            if pack is None or used + needed + 10240 > limit:
                if pack:
                    pack.close()
                name = f"cycle23-evidence-{len(assets) + 1:03}.tar"
                assets.append(dict(name=name))
                pack = tarfile.open(store / name, "w", format=tarfile.USTAR_FORMAT)
                used = 0
            info = tarfile.TarInfo("objects/" + h)
            info.size = size
            info.mode = 0o644
            with p.open("rb") as stream:
                pack.addfile(info, stream)
            names[h] = name
            used += needed
    finally:
        if pack:
            pack.close()
    for a in assets:
        path = store / a["name"]
        a.update(sha256=sha(path), bytes=path.stat().st_size)
    for r in entries:
        r["asset"] = names[r["sha256"]]
    counts = dict(
        files=len(entries),
        unique_objects=len(objects),
        original_bytes=sum(x["bytes"] for x in entries),
        pack_bytes=sum(a["bytes"] for a in assets),
    )
    manifest = dict(
        schema=packs.SCHEMA,
        scope="Cycle 23 native and historical preservation evidence",
        original_local_root=str(OUT),
        remote_publication=False,
        assets=assets,
        counts=counts,
        files=entries,
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n"
    )
    m = packs.load(target)
    assert packs.verify(OUT, m)["passed"]
    restored = OUT.parent / (OUT.name + "-restored")
    assert not restored.exists()
    result = packs.restore(restored, store, m)
    return record(
        ART / "verification/restoration.json",
        dict(
            **result,
            counts=counts,
            manifest_sha256=sha(target),
            restored=str(restored),
            packs=str(store),
        ),
    )


def links_content():
    paths = set()
    for d in ("docs", "artifacts", "publication", "research", "knowledge"):
        paths.update(
            p
            for p in (ROOT / d / "cycle23").rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        )
    paths.update(ROOT.glob("scripts/cycle23*.py"))
    paths.update(ROOT.glob("tests/test_cycle23*.py"))
    paths.add(ROOT / SHARED)
    dest = ROOT / "publication/cycle23/content.json"
    for p in (ROOT / "docs/cycle23").glob("*.md"):
        for link in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", p.read_text()):
            if "://" not in link:
                target = (p.parent / link).resolve()
                assert target == dest or target.is_file(), (p, link)
    paths.discard(dest)
    return record(
        dest,
        dict(
            start=START,
            branch=BRANCH,
            science=SCIENCE,
            sha256={str(p.relative_to(ROOT)): sha(p) for p in sorted(paths)},
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=["protection", "preservation", "resources", "package", "content"],
    )
    {
        "protection": protection,
        "preservation": preservation,
        "resources": resources,
        "package": package,
        "content": links_content,
    }[parser.parse_args().action]()
