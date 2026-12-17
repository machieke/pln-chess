"""Fresh default-factory replay against hash-verified published C22 native frames."""

from concurrent.futures import ThreadPoolExecutor
from pln_chess.common import ROOT, digest, read_json
from research.cycle19.records import record, sha
from research.cycle22.resident import Workspaces
from .baseline import ART, OUT, Meter
from pathlib import Path


def replay_job(job, root, expected, meter):
    result = []
    rays = [ray for group in job["groups"] for ray in group]
    with Workspaces(meter) as host:
        ts = host.replace(root[job["state"]], rays, job["arm"], job["policy"])
        for t, ref in zip(ts, expected, strict=True):
            for i, checkpoint in enumerate(ref["frames"]):
                if i:
                    t = host.advance(t)
                scope, s, frame = host.capture(t)
                assert [list(v) for v in scope.workspace.rays] == ref["rays"]
                assert (
                    digest(s["inputs"]) == ref["inputs"]
                    and s["identity"] == ref["identity"]
                )
                assert (
                    digest(frame["program"]) == checkpoint["program"]
                    and digest(frame["stdout"]) == checkpoint["stdout"]
                )
                result.append(
                    dict(
                        receipt=digest(frame),
                        program=checkpoint["program"],
                        stdout=checkpoint["stdout"],
                    )
                )
    return result


def all_requests():
    c22 = ROOT / "artifacts/cycle22"
    manifest = read_json(ROOT / "publication/cycle22/manifest.json")
    directory = Path(manifest["original_local_root"])
    hashes = {v["path"]: v["sha256"] for v in manifest["files"]}

    def verified(path):
        assert sha(directory / path) == hashes[str(path)]
        return read_json(directory / path)

    index = verified("accounting/receipt-index.json")
    jobs = read_json(c22 / "registration/jobs.json")["jobs"]
    roots = {r["id"]: r for r in read_json(c22 / "registration/roots.json")["roots"]}
    meter = Meter(OUT / "meter", "verify-c22-serial")

    def exercise(args):
        n, j = args
        dst = OUT / "replay" / f"{n:04d}.json"
        if dst.exists():
            return read_json(dst)
        previous = verified(
            Path(j["split"])
            / "64"
            / j["root"]
            / j["state"]
            / j["arm"]
            / j["policy"]
            / "native.json"
        )
        expected = []
        for g in previous["groups"]:
            frames = []
            for c in g["checkpoints"]:
                raw = verified(Path("meter") / index[c["receipt"]])
                assert (
                    digest(raw) == c["receipt"]
                    and digest(raw["stdout"]) == c["payload"]
                )
                frames.append(dict(program=digest(raw["program"]), stdout=c["payload"]))
            expected.append(
                dict(
                    rays=g["rays"],
                    inputs=digest(g["inputs"]),
                    identity=g["identity"],
                    frames=frames,
                )
            )
        fresh = replay_job(j, roots[j["root"]], expected, meter)
        return record(dst, dict(job=j, expected=expected, fresh=fresh))

    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(exercise, enumerate(jobs)))
    counts = dict(
        requests=len(rows),
        groups=sum(len(r["expected"]) for r in rows),
        prefixes=sum(len(r["fresh"]) for r in rows),
    )
    assert tuple(counts.values()) == (360, 528, 636)
    record(
        ART / "verification/replay.json",
        dict(
            **counts,
            passed=True,
            all_receipts=digest(rows),
            compact={k: rows[0][k] for k in ("job", "expected")},
            endpoint_witnesses=sha(c22 / "verification/interpretation.json"),
        ),
    )


if __name__ == "__main__":
    all_requests()
