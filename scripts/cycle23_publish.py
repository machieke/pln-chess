"""Audit the entire new range, publish only the feature ref and reproduce via remote fetch."""

import argparse, gzip, json, os, re, sqlite3, subprocess
from pathlib import Path
from pln_chess.common import ROOT, read_json
from research.cycle19.records import record, sha
from research.cycle23.baseline import START, BRANCH, ART, OUT, SHARED, git, Meter
from scripts.cycle22_publish import fetch
from scripts.cycle23_delivery import installed, SCIENCE

URL = "ssh://git@github.com/machieke/pln-chess"
REF = "refs/heads/" + BRANCH


def audit():
    head = git("rev-parse", "HEAD")
    assert git("branch", "--show-current") == BRANCH
    assert (
        git("remote", "get-url", "--all", "origin")
        == git("remote", "get-url", "--push", "--all", "origin")
        == URL
    )
    # Every commit must preserve the baseline allowlist, including intervening commits.
    allowed = re.compile(
        r"A\t(?:(?:research|knowledge|docs|artifacts|publication)/cycle23/[\w./-]+|scripts/cycle23[\w-]*\.py|tests/test_cycle23[\w-]*\.py)$"
    )
    commits = git("rev-list", "--reverse", START + ".." + head).splitlines()
    for c in commits:
        for line in git("diff", "--name-status", START, c).splitlines():
            assert line == "M\t" + SHARED or allowed.fullmatch(line), line
    ids = [
        v.split()[0]
        for v in git("rev-list", "--objects", START + ".." + head).splitlines()
    ]
    stats = subprocess.check_output(
        ["git", "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
        cwd=ROOT,
        input="\n".join(ids) + "\n",
        text=True,
    )
    total = 0
    largest = 0
    blobs = 0
    secret = rb"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{25,}|sk-proj-[A-Za-z0-9_-]{40,}|https?://[^/\s:]+:[^/\s@]+@"
    for row in stats.splitlines():
        obj, kind, n = row.split()
        size = int(n)
        total += size
        if kind != "blob":
            continue
        blobs += 1
        largest = max(largest, size)
        assert size <= 5 * 1024**2, (obj, size)
        data = subprocess.check_output(["git", "cat-file", "blob", obj], cwd=ROOT)
        if data.startswith(b"\x1f\x8b"):
            data = gzip.decompress(data)
        assert not re.search(secret, data), obj
    assert total <= 32 * 1024**2
    return dict(
        start=START,
        head=head,
        commits=commits,
        objects=len(ids),
        blobs_checked=blobs,
        range_bytes=total,
        largest_blob=largest,
    )


def verify_content(root):
    content = read_json(root / "publication/cycle23/content.json")
    assert all(sha(root / p) == h for p, h in content["sha256"].items())
    return len(content["sha256"])


def publish():
    review = audit()
    head = review["head"]
    assert not git("status", "--porcelain")
    assert not git(
        "diff",
        SCIENCE,
        "--",
        "research",
        "tests",
        "knowledge",
        "configs",
        "vendor",
        "src",
    )
    for key in ("preservation", "protected", "restoration", "replay"):
        assert read_json(ART / f"verification/{key}.json")["passed"]
    for directory in ("registration", "learning", "models", "development"):
        assert not git("diff", SCIENCE, "--", "artifacts/cycle23/" + directory)
    for name in (
        "decision/freeze.json",
        "decision/timing-fixtures.json",
        "witnesses/compact.json",
    ):
        assert not git("diff", SCIENCE, "--", "artifacts/cycle23/" + name)
    assert read_json(ART / "verification/acceptance.json")["passed"]
    local = verify_content(ROOT)
    assert installed() == read_json(ART / "verification/protected.json")["dependencies"]
    dest = Path("/data") / ("pln-chess-cycle23-publication-" + head)
    dest.mkdir(exist_ok=True)

    def run(args, cwd, **kw):
        return subprocess.run(args, cwd=cwd, check=True, **kw)

    prior = git("ls-remote", "--heads", "origin", REF)
    if prior.split()[:1] != [head]:
        run(
            [
                "git",
                "-c",
                "push.followTags=false",
                "-c",
                "push.recurseSubmodules=no",
                "push",
                "--set-upstream",
                "origin",
                "HEAD:" + REF,
            ],
            ROOT,
        )
    remote = git("ls-remote", "--exit-code", "--heads", "origin", REF).split()[0]
    api = json.loads(
        fetch("https://api.github.com/repos/machieke/pln-chess/git/ref/heads/" + BRANCH)
    )
    assert api["ref"] == REF and api["object"]["sha"] == remote == head
    clone = dest / "checkout"
    if not clone.exists():
        run(["git", "init", "-q", clone], dest)
        run(["git", "remote", "add", "origin", URL], clone)
        run(["git", "config", "remote.origin.promisor", "true"], clone)
        run(["git", "config", "remote.origin.partialclonefilter", "blob:none"], clone)
    run(
        ["git", "fetch", "--no-tags", "--depth=1", "--filter=blob:none", "origin", REF],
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
            "tests",
            "training",
            "knowledge",
            "evaluation",
            "configs",
            "vendor",
            "artifacts/cycle12/model",
            "artifacts/cycle19/learning",
            "artifacts/cycle22",
            "artifacts/cycle23",
            "docs/cycle23",
            "publication",
        ],
        clone,
    )
    run(["git", "checkout", "--detach", head], clone)
    for name in (".venv", ".runtime"):
        if not (clone / name).exists():
            (clone / name).symlink_to((ROOT / name).resolve(), target_is_directory=True)
    exc = clone / ".git/info/exclude"
    if "/.runtime" not in exc.read_text():
        with exc.open("a") as f:
            f.write("\n/.runtime\n/.venv\n")
    assert verify_content(clone) == local and sha(
        clone / "publication/cycle23/content.json"
    ) == sha(ROOT / "publication/cycle23/content.json")
    env = dict(os.environ, PLN_CHESS_ROOT=str(clone), PYTHONPATH=f"{clone}/src:{clone}")
    env.pop("C23_OUT", None)
    meter = dest / "meter"
    meter.mkdir(exist_ok=True)
    if not (meter / "usage.sqlite").exists():
        with (
            sqlite3.connect(OUT / "meter/usage.sqlite") as old,
            sqlite3.connect(meter / "usage.sqlite") as new,
        ):
            old.backup(new)
    guard = """from pathlib import Path
import runpy,sys
from pln_chess.common import ROOT,read_json
from scripts.cycle23_delivery import installed
from research.cycle23.baseline import ART
from research.cycle23.model import ARMS,model
assert ROOT.resolve()==Path.cwd().resolve() and ART.is_relative_to(ROOT)
assert installed()==read_json(ART/'verification/protected.json')['dependencies']
expected=read_json(ART/'decision/final.json')
assert {a:model(a).version for a in ARMS}==expected['models']
def guard(event,args):
    if event=='open' and isinstance(args[0],str) and ('-evidence/' in args[0] or args[0].endswith('.pgn')):
        raise RuntimeError('Published verification accessed a bulk pack or source archive')
sys.addaudithook(guard)
runpy.run_module('research.cycle23',run_name='__main__')"""
    out = dest / "compact"
    if not (out / "compact.json").is_file():
        if out.exists():
            i = 1
            while (dest / f"incomplete-{i}").exists():
                i += 1
            out.rename(dest / f"incomplete-{i}")
        with (dest / "compact.log").open("a") as log:
            run(
                [
                    clone / ".venv/bin/python",
                    "-c",
                    guard,
                    "compact",
                    "--out",
                    out,
                    "--meter",
                    meter,
                    "--phase",
                    "publish-reproduction",
                ],
                clone,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
    expected = read_json(clone / "artifacts/cycle23/witnesses/compact.json")
    assert read_json(out / "compact.json") == expected and expected["passed"]
    assert (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=clone, text=True
        ).strip()
        == head
    )
    assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=clone)
    summary = Meter(meter, "audit").summary()
    assert "reserved" not in summary["statuses"] and all(
        summary["used"][k] <= v for k, v in summary["limits"].items()
    )
    receipt = dict(
        branch=BRANCH,
        local=head,
        remote=remote,
        github_api=api["object"]["sha"],
        checkout=head,
        clean=True,
        reused_verified_dependencies=True,
        files=local,
        signature=expected["signature"],
        outcome=read_json(ART / "decision/final.json")["outcome"],
        resources=summary,
        range_audit=review,
        passed=True,
    )
    path = dest / "verified.json"
    if path.exists():
        assert read_json(path) == receipt
    else:
        record(path, receipt)
    print(path, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--audit", action="store_true")
    if p.parse_args().audit:
        print(json.dumps(audit()))
    else:
        publish()
