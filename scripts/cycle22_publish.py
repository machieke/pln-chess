"""Feature-ref-only publication and exact-SHA compact reproduction from GitHub."""

import hashlib, json, os, re, sqlite3, subprocess, sys, time
from pathlib import Path
from urllib.request import Request, urlopen
from pln_chess.common import read_json, write_json
from research.cycle19.records import sha
from research.cycle22.baseline import ROOT, START, BRANCH, ART, OUT, git, Meter, FIELDS
from scripts.cycle22_delivery import verify

URL = "ssh://git@github.com/machieke/pln-chess"
REF = "refs/heads/" + BRANCH


def audit(staged=False):
    assert git("branch", "--show-current") == BRANCH
    for extra in ([], ["--push"]):
        assert git("remote", "get-url", *extra, "--all", "origin").splitlines() == [URL]
    rewrite = subprocess.run(
        ["git", "config", "--get-regexp", r"url\..*\.(insteadof|pushinsteadof)"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert rewrite.returncode in (0, 1) and all(
        "dhall-lang" in line for line in rewrite.stdout.splitlines()
    )
    head = git("rev-parse", "HEAD")
    tip = (
        git(
            "commit-tree",
            git("write-tree"),
            "-p",
            head,
            "-m",
            "Cycle 22 projected tree",
        )
        if staged
        else head
    )
    allowed = re.compile(
        r"A\t(?:(?:research|docs|artifacts|publication)/cycle22/[\w./-]+|scripts/cycle22[\w-]*\.py|tests/test_cycle22[\w-]*\.py)$"
    )
    pattern = rb"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{25,}|sk-proj-[A-Za-z0-9_-]{40,}|https?://[^/\s:]+:[^/\s@]+@"
    reviewed = set()
    result = {}
    for commit in git("rev-list", "--reverse", START + ".." + tip).splitlines():
        paths = git("diff", "--name-status", START, commit).splitlines()
        assert paths and all(allowed.fullmatch(p) for p in paths), paths
        ids = [
            line.split()[0]
            for line in git("rev-list", "--objects", START + ".." + commit).splitlines()
        ]
        info = subprocess.check_output(
            [
                "git",
                "cat-file",
                "--batch-check=%(objectname) %(objecttype) %(objectsize)",
            ],
            cwd=ROOT,
            input="\n".join(ids) + "\n",
            text=True,
        )
        sizes = {}
        largest = 0
        for line in info.splitlines():
            obj, kind, size = line.split()
            size = int(size)
            sizes[kind] = sizes.get(kind, 0) + size
            if kind == "blob":
                largest = max(largest, size)
                assert size < 5 * 1024**2, (commit, obj, size)
                if obj not in reviewed:
                    data = subprocess.check_output(
                        ["git", "cat-file", "blob", obj], cwd=ROOT
                    )
                    assert not re.search(pattern, data), obj
                    reviewed.add(obj)
        assert sum(sizes.values()) <= 32 * 1024**2
        result[commit] = dict(
            objects=len(ids),
            unique_bytes=sum(sizes.values()),
            sizes=sizes,
            largest_blob=largest,
        )
    return dict(
        start=START,
        tip=tip,
        range_by_prefix=result,
        credential_scan_blobs=len(reviewed),
    )


def fetch(url):
    for attempt in range(5):
        try:
            with urlopen(
                Request(url, headers={"User-Agent": "pln-chess-cycle22"}), timeout=30
            ) as response:
                return response.read()
        except OSError:
            if attempt == 4:
                raise
            time.sleep(attempt + 1)


def publish():
    review = audit()
    verify()
    head = review["tip"]
    assert not git("status", "--porcelain")
    content = read_json(ROOT / "publication/cycle22/content.json")["sha256"]
    assert all(sha(ROOT / f) == v for f, v in content.items())
    assert (
        read_json(ART / "verification/restoration.json")["passed"]
        and read_json(ART / "verification/preservation.json")["passed"]
    )
    dest = Path("/data") / ("pln-chess-cycle22-publication-" + head)
    dest.mkdir(exist_ok=True)
    commands = []

    def run(argv, cwd, **kw):
        commands.append(list(map(str, argv)))
        return subprocess.run(argv, cwd=cwd, check=True, **kw)

    if git("ls-remote", "--heads", "origin", REF).split()[:1] != [head]:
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
    for path in (
        "artifacts/cycle22/decision/final.json",
        "docs/cycle22/engineering-report.md",
        "research/cycle22/resident.py",
    ):
        assert hashlib.sha256(
            fetch(
                "https://raw.githubusercontent.com/machieke/pln-chess/"
                + head
                + "/"
                + path
            )
        ).hexdigest() == sha(ROOT / path)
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
            "knowledge",
            "configs",
            "vendor",
            "training",
            "evaluation",
            "artifacts/cycle19/learning",
            "artifacts/cycle20",
            "artifacts/cycle21",
            "artifacts/cycle22",
            "docs/cycle22",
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
    assert all(sha(clone / f) == v for f, v in content.items()) and sha(
        clone / "publication/cycle22/content.json"
    ) == sha(ROOT / "publication/cycle22/content.json")
    for p in (clone / "docs/cycle22").glob("*.md"):
        for link in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", p.read_text()):
            if "://" not in link:
                assert (p.parent / link).is_file(), link
    meter = dest / "meter"
    meter.mkdir(exist_ok=True)
    if not (meter / "usage.sqlite").exists():
        with (
            sqlite3.connect(OUT / "meter/usage.sqlite") as old,
            sqlite3.connect(meter / "usage.sqlite") as new,
        ):
            old.backup(new)
    env = {
        **os.environ,
        "PYTHONPATH": f"{clone}/src:{clone}",
        "PLN_CHESS_ROOT": str(clone),
    }
    env.pop("C22_OUT", None)
    guard = """from pathlib import Path
import runpy,sys
from pln_chess.common import ROOT,read_json
from pln_chess.pln import Runtime
from research.cycle20.observations import models
from research.cycle22 import resident
assert ROOT.resolve()==Path.cwd().resolve() and Path(resident.__file__).resolve().is_relative_to(ROOT)
rt=Runtime();rt.verify()
baseline=read_json(ROOT/'artifacts/cycle22/registration/baseline.json')
assert rt.manifest==baseline['runtime'] and {k:v['version'] for k,v in models().items() if v}==baseline['models']
def guard(event,args):
    if event=='open' and isinstance(args[0],str) and any(t in args[0] for t in ('cycle22-evidence/','cycle21-evidence/','cycle20-evidence-','cycle19-evidence-','artifacts/cycle14/','.pgn')):
        raise RuntimeError('Unexpected bulk evidence access')
sys.addaudithook(guard)
sys.argv=['research.cycle22',*sys.argv[1:]]
runpy.run_module('research.cycle22',run_name='__main__')"""
    c = dest / "compact"
    if not (c / "compact.json").exists():
        with (dest / "compact.log").open("a") as log:
            run(
                [
                    clone / ".venv/bin/python",
                    "-c",
                    guard,
                    "compact",
                    "--out",
                    c,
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
    expected = read_json(clone / "artifacts/cycle22/witnesses/compact.json")
    assert read_json(c / "compact.json") == expected and expected["passed"]
    fresh = run(
        ["git", "rev-parse", "HEAD"], clone, capture_output=True, text=True
    ).stdout.strip()
    assert (
        fresh == head
        and not run(["git", "status", "--porcelain"], clone, capture_output=True).stdout
    )
    resources = Meter(meter, "audit").summary()
    assert (
        all(resources["used"][k] <= resources["limits"][k] for k in FIELDS)
        and "reserved" not in resources["statuses"]
    )
    receipt = dict(
        passed=True,
        head=head,
        remote=remote,
        github_api=api["object"]["sha"],
        checkout=fresh,
        branch=BRANCH,
        clean=True,
        reused_verified_dependencies=True,
        compact_signature=expected["signature"],
        outcome=read_json(ART / "decision/final.json"),
        verified_files=len(content),
        commands=commands,
        resources=resources,
        range_audit=review,
    )
    write_json(dest / "verified.json", receipt)
    print(dest / "verified.json", flush=True)


if __name__ == "__main__":
    if "--stage" in sys.argv:
        print(audit(True))
    else:
        publish()
