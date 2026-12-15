"""Publish the verified feature branch and exercise an independently fetched exact SHA."""

import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import time
from urllib.request import Request, urlopen
from pln_chess.common import ROOT, read_json, write_json
from research.cycle19.records import sha
from research.cycle21.meter import Ledger
from scripts.cycle21_baseline import BRANCH, OUT, git
from scripts.cycle21_delivery import verify
from scripts.cycle21_review import review


def fetch(url):
    for i in range(5):
        try:
            with urlopen(
                Request(url, headers={"User-Agent": "Cycle21-publication"}), timeout=40
            ) as response:
                return response.read()
        except OSError:
            if i == 4:
                raise
            time.sleep(i + 1)


def run(args, cwd, **kwargs):
    return subprocess.run(list(map(str, args)), cwd=cwd, check=True, **kwargs)


def main():
    audit = review()
    verify()
    head = git("rev-parse", "HEAD")
    ref = "refs/heads/" + BRANCH
    assert not git("status", "--porcelain")
    a = ROOT / "artifacts/cycle21"
    assert (
        read_json(a / "restoration.json")["passed"]
        and read_json(a / "preservation.json")["passed"]
    )
    dest = Path("/data") / ("pln-chess-cycle21-publication-" + head)
    dest.mkdir(exist_ok=True)
    if git("ls-remote", "--heads", "origin", ref).split()[:1] != [head]:
        run(
            [
                "git",
                "-c",
                "push.followTags=false",
                "-c",
                "push.recurseSubmodules=no",
                "push",
                "-u",
                "origin",
                "HEAD:" + ref,
            ],
            ROOT,
        )
    remote = git("ls-remote", "--exit-code", "origin", ref).split()[0]
    api = json.loads(
        fetch("https://api.github.com/repos/machieke/pln-chess/git/ref/heads/" + BRANCH)
    )
    assert remote == head == api["object"]["sha"] and api["ref"] == ref
    paths = [
        "docs/cycle21/engineering-report.md",
        "docs/cycle21/reproduction.md",
        "research/cycle21/owner.py",
        "research/cycle21/policy.py",
        "artifacts/cycle21/witnesses/crossing-128.json",
        "artifacts/cycle21/decision/final.json",
    ]
    for p in paths:
        assert hashlib.sha256(
            fetch(
                "https://raw.githubusercontent.com/machieke/pln-chess/" + head + "/" + p
            )
        ).hexdigest() == sha(ROOT / p)
    clone = dest / "checkout"
    if not clone.exists():
        run(["git", "init", "-q", clone], dest)
        run(["git", "remote", "add", "origin", audit["urls"]], clone)
        run(["git", "config", "remote.origin.promisor", "true"], clone)
        run(["git", "config", "remote.origin.partialclonefilter", "blob:none"], clone)
    run(
        ["git", "fetch", "--no-tags", "--depth=1", "--filter=blob:none", "origin", ref],
        clone,
    )
    run(["git", "sparse-checkout", "init", "--cone"], clone)
    run(
        [
            "git",
            "sparse-checkout",
            "set",
            "src",
            "research",
            "scripts",
            "knowledge",
            "configs",
            "vendor",
            "training",
            "evaluation",
            "artifacts/cycle19/learning",
            "artifacts/cycle20",
            "artifacts/cycle21",
            "docs/cycle21",
            "docs/cycle20",
            "tests",
            "publication",
        ],
        clone,
    )
    run(["git", "checkout", "--detach", head], clone)
    for d in (".venv", ".runtime"):
        if not (clone / d).exists():
            (clone / d).symlink_to((ROOT / d).resolve(), target_is_directory=True)
    excludes = clone / ".git/info/exclude"
    if "/.runtime" not in excludes.read_text():
        with excludes.open("a") as f:
            f.write("\n/.runtime\n/.venv\n")
    env = {
        **os.environ,
        "PLN_CHESS_ROOT": str(clone),
        "PYTHONPATH": f"{clone}/src:{clone}",
    }
    env.pop("C21_OUT", None)
    guard = """from pathlib import Path
import sys,runpy
from pln_chess.common import ROOT
from pln_chess.pln import Runtime
from research.cycle21 import policy
assert ROOT.resolve()==Path.cwd().resolve() and Path(policy.__file__).resolve().is_relative_to(ROOT)
Runtime().verify()
def guard(event,args):
    if event=='open' and isinstance(args[0],str) and any(p in args[0] for p in ('cycle19-evidence-','cycle20-evidence-','cycle21-evidence/','artifacts/cycle14/','.pgn')):
        raise RuntimeError('Unexpected bulk data access')
sys.addaudithook(guard)
sys.argv=['research.cycle21',*sys.argv[1:]]
runpy.run_module('research.cycle21',run_name='__main__')
"""
    meter = dest / "meter"
    meter.mkdir(exist_ok=True)
    if not (meter / "usage.sqlite").exists():
        with (
            sqlite3.connect(OUT / "meter/usage.sqlite") as old,
            sqlite3.connect(meter / "usage.sqlite") as new,
        ):
            old.backup(new)
    for mode, filename in [
        ("continuation", "verified.json"),
        ("diagnose", "summary.json"),
        ("evaluate", "result.json"),
    ]:
        out = dest / mode
        if not (out / filename).exists():
            with (dest / (mode + ".log")).open("a") as f:
                run(
                    [
                        clone / ".venv/bin/python",
                        "-c",
                        guard,
                        mode,
                        "--out",
                        out,
                        "--meter",
                        meter,
                        "--phase",
                        "publish-reproduction",
                    ],
                    clone,
                    env=env,
                    stdout=f,
                    stderr=subprocess.STDOUT,
                )
    observed = read_json(dest / "continuation/verified.json")
    local = read_json(a / "witnesses/continuation.json")
    assert all(
        observed[k] == local[k]
        for k in (
            "early_unknown_to_supported",
            "strict_chunk_and_fresh",
            "cache_hit",
            "capacity_change_rejected",
            "stale_rejected",
            "closed",
        )
    )
    for r, s in zip(
        read_json(dest / "continuation/frames.json"),
        read_json(a / "witnesses/native-frames.json"),
        strict=True,
    ):
        assert r["stdout"] == s["stdout"]
    diag = read_json(dest / "diagnose/summary.json")["runs"][0]["checkpoints"]
    refdiag = next(
        r
        for r in read_json(a / "diagnosis/checkpoints.json")["runs"]
        if r["case"] == 30 and r["arm"] == "D-AB"
    )["checkpoints"]
    for r, s in zip(diag, refdiag, strict=True):
        assert all(
            r[k] == s[k]
            for k in ("targets", "selected", "pending", "retained", "changes")
        )
    pol = read_json(dest / "evaluate/result.json")
    rows = read_json(a / "development" / (pol["policy"] + ".json"))["requests"]
    refpol = next(
        r
        for r in rows
        if (r["state"], r["arm"], r["size"]) == (pol["state"], pol["arm"], pol["size"])
    )
    assert refpol["targets"] == pol["targets"]
    for path in (ROOT / "docs/cycle21").glob("*.md"):
        for link in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", path.read_text()):
            if "://" not in link:
                assert (clone / path.relative_to(ROOT).parent / link).exists(), (
                    path,
                    link,
                )
    for f in [*(a.rglob("*.json")), *(ROOT / "publication/cycle21").glob("*.json")]:
        assert sha(f) == sha(clone / f.relative_to(ROOT))
    assert (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=clone, text=True
        ).strip()
        == head
    )
    assert not subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=clone, text=True
    )
    result = dict(
        passed=True,
        head=head,
        fresh_git=remote,
        github_api=api["object"]["sha"],
        branch=BRANCH,
        range_audit=audit,
        hashes={p: sha(ROOT / p) for p in paths},
        fresh_checkout=str(clone),
        compact=[
            "continuation",
            "derived read",
            "stale and historical",
            "coverage diagnosis",
            "frozen policy",
        ],
        reused_dependencies_verified=True,
        working_tree_clean=True,
        resource_total=Ledger(meter, "audit").summary(),
    )
    write_json(dest / "verified.json", result)
    print(dest / "verified.json")


if __name__ == "__main__":
    main()
