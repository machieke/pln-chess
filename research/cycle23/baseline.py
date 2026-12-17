"""Starting identities, protected range and separate native accounting."""

import os
from pathlib import Path
from pln_chess.common import ROOT, digest, read_json
from pln_chess.pln import Runtime
from pln_chess.cycle6.inference import production_code_hash
from research.cycle19.records import record, sha
from research.cycle22.baseline import Meter as HistoricalMeter, git
from research.cycle22.__main__ import default_request
from research.cycle22.resident import Workspaces

START = "f976e9b89211e634821175f74998592492d137b9"
BRANCH = "cycle23-native-path-length-transfer"
ART = ROOT / "artifacts/cycle23"
OUT = Path(os.environ.get("C23_OUT", "/data/pln-chess-cycle23-evidence"))
SHARED = "research/cycle22/resident.py"


class Meter(HistoricalMeter):
    def __init__(self, root, phase):
        manifest = ROOT / "publication/cycle23/manifest.json"
        if manifest.exists() and Path(root).resolve().is_relative_to(
            Path(read_json(manifest)["original_local_root"]).resolve()
        ):
            raise ValueError("Choose a fresh ledger outside sealed Cycle 23 evidence")
        super().__init__(root, phase)


def inventory():
    rt = Runtime()
    rt.verify()
    base = read_json(ROOT / "artifacts/cycle22/registration/baseline.json")
    assert rt.manifest == base["runtime"]
    assert (
        sha(ROOT / "artifacts/cycle12/model/C12-default.json")
        == base["legal_checkpoint"]
    )
    assert production_code_hash() == base["operational_source"]
    assert git("branch", "--show-current") == BRANCH
    assert (
        git("remote", "get-url", "origin")
        == git("remote", "get-url", "--push", "origin")
        == "ssh://git@github.com/machieke/pln-chess"
    )
    files = {
        p: sha(ROOT / p)
        for p in git("ls-tree", "-r", "--name-only", START).splitlines()
    }
    return files, dict(
        start=START,
        branch=BRANCH,
        tracked=len(files),
        digest=digest(files),
        shared=files[SHARED],
        runtime=rt.manifest,
        checkpoint=base["legal_checkpoint"],
        manifests={
            p: h
            for p, h in files.items()
            if p.startswith("publication/") and p.endswith("/manifest.json")
        },
        models=base["models"],
        operational_source=base["operational_source"],
    )


def smoke():
    req = default_request("root_development_mixed", "before", "F", "P2")
    state = req["state"]
    with Workspaces(Meter(OUT / "meter", "baseline-smoke")) as host:
        (t,) = host.replace(state, [("b", "k")], initial=[f"(State {state['id']})"])
        scope, s, frame = host.capture(t)
        q = next(p.term for p in scope.probes if p.kind == "KingExposed")
        rows, hit = host.read(t, [q])
        assert rows[0]["answer"] and not hit and host.read(t, [q])[1]
        assert host.historic(t.native.snapshot, [q])[0]["answer"] == rows[0]["answer"]
        return dict(
            snapshot=s["snapshot"],
            native=digest(frame),
            read=rows[0],
            cached=True,
            historical=True,
        )


if __name__ == "__main__":
    files, summary = inventory()
    assert not git("diff", START, "--diff-filter=MDCRT")
    record(OUT / "baseline/files.json", files)
    record(ART / "registration/baseline.json", dict(**summary, smoke=smoke()))
