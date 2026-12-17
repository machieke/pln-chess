"""Check the documented CLI/session entry points and the parent/ancestry binding."""

from pathlib import Path
import json, subprocess
from pln_chess.common import ROOT, read_json, digest
from research.cycle19.records import record
from research.cycle20.observations import models
from research.cycle23.baseline import ART, OUT
from research.cycle23.controls import fixture, PRIMARY, MIXED
from research.cycle23.model import ARMS, model


def run():
    base = [str(ROOT / ".venv/bin/python"), "-m", "research.cycle23"]
    out = OUT / "interface"
    meter = OUT / "meter"
    out.mkdir(exist_ok=True)
    byarm = read_json(ART / "models/composites.json")
    for arm in ARMS:
        returned = json.loads(
            subprocess.check_output([*base, "model", "--arm", arm], cwd=ROOT)
        )
        assert returned == byarm[arm]
    request = out / "request.json"
    record(request, dict(state=fixture(), rays=MIXED))
    built = json.loads(
        subprocess.check_output([*base, "build", "--request", request], cwd=ROOT)
    )
    assert len(built) == 1 and len(built[0]["workspace"]["rules"]) == 13
    answer = json.loads(
        subprocess.check_output(
            [
                *base,
                "run",
                "--request",
                request,
                "--out",
                out / "run",
                "--meter",
                meter,
                "--phase",
                "verify-interfaces",
            ],
            cwd=ROOT,
        )
    )
    group = read_json(Path(answer["result"]))["groups"][0]
    assert sum(p["kind"] == "KingExposed" for p in group["records"]) == 1
    log = []
    with subprocess.Popen(
        [*base, "session", "--meter", meter, "--phase", "verify-interfaces"],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as proc:

        def issue(op, ok=True, **args):
            proc.stdin.write(json.dumps(dict(op=op, **args)) + "\n")
            proc.stdin.flush()
            resp = json.loads(proc.stdout.readline())
            assert resp["ok"] == ok, resp
            log.append(dict(op=op, ok=ok, request=digest(args), response=digest(resp)))
            return resp.get("value")

        (t,) = issue("replace", state=fixture(), rays=PRIMARY, arm="L3-D", steps=1)
        assert issue("tickets") == [t]
        new = issue("advance", ticket=t, steps=63)
        issue("inspect", False, ticket=t)
        group = issue("inspect", ticket=new)
        exp = next(p for p in group["records"] if p["kind"] == "KingExposed")
        q = [exp["term"]]
        assert (
            exp["answer"]
            and issue("read", ticket=new, queries=q)["readouts"][0]["answer"]
            == exp["answer"]
        )
        path = str(out / "export.json")
        snap = new["native"]["snapshot"]
        issue("export", snapshot=snap, path=path)
        issue("replace", state=fixture("OEE"), rays=PRIMARY, arm="refit")
        issue("read", False, ticket=new, queries=q)
        assert (
            issue(
                "restore",
                snapshot=snap,
                identity=group["identity"],
                path=path,
                queries=q,
            )[0]["answer"]
            == exp["answer"]
        )
        assert issue("history", snapshot=snap, queries=q)[0]["answer"] == exp["answer"]
        proc.stdin.write('{"op":"close"}\n')
        proc.stdin.flush()
        assert proc.wait(timeout=10) == 0
    roots = read_json(ROOT / "artifacts/cycle19/corpus-registration.json")["roots"]
    training = {
        s: sorted(r["source_ancestry"] for r in roots if r["split"] == s)
        for s in ("A", "B")
    }
    actual = models()
    for arm, terminal in [("D-AB", "B"), ("S-AA", "A")]:
        for rule, split in [("rook-attack", terminal), ("clear-two", "A")]:
            assert actual[arm]["rules"][rule]["ancestry"] == training[split]
    result = dict(
        passed=True,
        sessions=log,
        models={a: model(a).version for a in ARMS},
        parent_training_roots={s: len(g) for s, g in training.items()},
        terminal_disjoint=set(training["A"]).isdisjoint(training["B"]),
    )
    assert result["terminal_disjoint"]
    return record(ART / "verification/interfaces.json", result)


if __name__ == "__main__":
    run()
