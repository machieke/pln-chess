"""Role, observation, source and rule interventions on a registered constructed family."""

from copy import deepcopy
from pln_chess.common import digest, read_json
from research.cycle19.records import record
from research.cycle20.observations import build
from .baseline import ART
from .service import serve


def run(out, meter, compact=False):
    root = next(
        r
        for r in read_json(ART / "registration/roots.json")["roots"]
        if r["id"] == "root_development_mixed"
    )
    rays = [("a", "k"), ("b", "k")]
    before = root["before"]
    after = root["after"]
    variants = []

    def add(name, state, roles=rays, withhold=(), probe=False):
        variants.append((name, state, roles, withhold, probe))

    add("mixed", before)
    add("two-open", after)
    add("single-blocked", before, rays[:1])
    add("single-open", before, rays[1:])
    w = build(before, rays)
    props = [s.term for s in w.facts]

    def path(source):
        return next(
            p
            for p in props
            if p.startswith("(RayPath " + w.lineage["pieces"][source] + " ")
        )

    add("withdraw-blocked-path", before, withhold=[path("a")])
    add("withdraw-open-path", before, withhold=[path("b")])
    add("withdraw-both", before, withhold=[path("a"), path("b")])
    if not compact:

        def change(name, edit, scope=rays, probe=False):
            s = deepcopy(before)
            edit(s)
            s["id"] = "state_" + digest([name, s])[:24]
            add(name, s, scope, probe=probe)

        def piece(s, name):
            return next(p for p in s["pieces"] if p["id"] == name)

        change("wrong-attacker", lambda s: piece(s, "b").update(owner="white"))
        change("wrong-king-owner", lambda s: piece(s, "k").update(owner="black"))
        change("nonking", lambda s: piece(s, "k").update(kind="queen"), probe=True)
        change("wrong-actor", lambda s: s.update(actor="black"))
        change("partial-path", lambda s: s["unknown"].append([4, 3]))
        add(
            "missing-actor",
            before,
            withhold=[next(p for p in props if p.startswith("(OriginalActor "))],
        )
        add(
            "missing-owner",
            before,
            withhold=[
                next(
                    p
                    for p in props
                    if p.startswith("(Owner " + w.lineage["pieces"]["b"] + " ")
                )
            ],
        )
        add("withheld-exposure-rule", before, withhold=["rule_exposure-white"])
        add("irrelevant-ray", before, [*rays, ("a", "x")])

        def mirror(s):
            for p in s["pieces"]:
                p["cell"][0] = 7 - p["cell"][0]

        change("reflected", mirror)

        def rename(s):
            for p in s["pieces"]:
                p["id"] = "n_" + digest(p["id"])[:20]

        change(
            "renamed",
            rename,
            [("n_" + digest(a)[:20], "n_" + digest(k)[:20]) for a, k in rays],
        )
        change("remove-piece", lambda s: s["pieces"].remove(piece(s, "b")), [rays[0]])
    results = {}
    for name, state, scope, omit, roles in variants:
        p = out / name
        raw = serve(
            state, scope, "F", "P2", 128, meter, out=p, withhold=omit, probe_roles=roles
        )
        results[name] = [
            dict(
                rays=g["rays"],
                scope=g["scope"],
                receipt=g["receipt"],
                snapshot=g["snapshot"],
                records=[
                    {
                        k: v
                        for k, v in r.items()
                        if k
                        in (
                            "kind",
                            "source",
                            "target",
                            "term",
                            "classification",
                            "answer",
                            "contrary_answer",
                        )
                    }
                    for r in g["records"]
                ],
            )
            for g in raw["groups"]
        ]
    if not compact:
        missing = deepcopy(before)
        missing["pieces"] = [p for p in before["pieces"] if p["id"] != "k"]
        try:
            serve(missing, rays, "F", "P2", 64, meter)
        except ValueError as e:
            refusal = str(e)
        else:
            raise AssertionError("Missing endpoint was admitted")
    else:
        refusal = None

    def status(name, kind, source=None):
        items = [
            r["classification"]
            for g in results[name]
            for r in g["records"]
            if r["kind"] == kind and r["source"] == source
        ]
        if len(items) != 1:
            raise ValueError((name, kind, source))
        return items[0]

    pos = "supported-positive"
    neg = "supported-negative"
    checks = dict(
        blocked_source=status("mixed", "Attack", "a") == neg,
        open_source=status("mixed", "Attack", "b") == pos,
        shared=status("mixed", "KingExposed") == pos,
        surviving_other=status("withdraw-blocked-path", "KingExposed") == pos,
        last_support_removed=status("withdraw-open-path", "KingExposed") == "unknown",
        both_withheld=status("withdraw-both", "KingExposed") == "unknown",
        after_both_open=all(status("two-open", "Attack", i) == pos for i in ("a", "b")),
    )
    if not compact:
        checks["role_and_input_controls"] = all(
            status(n, "KingExposed") == "unknown"
            for n in (
                "wrong-attacker",
                "wrong-king-owner",
                "nonking",
                "wrong-actor",
                "partial-path",
                "missing-actor",
                "missing-owner",
                "withheld-exposure-rule",
            )
        )
        checks["symmetry"] = all(
            status(n, "KingExposed") == pos for n in ("reflected", "renamed")
        )
    return record(
        out / "summary.json",
        dict(
            checks=checks,
            examples=results,
            missing_endpoint_refusal=refusal,
            before=before["id"],
            after=after["id"],
            transition=root["transition"],
            scope="Host comparison of independent native states",
        ),
    )
