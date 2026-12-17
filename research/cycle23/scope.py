"""Construct C23 raw scopes with the shared C20 entity map and C22 probes."""
from dataclasses import asdict, replace
from pln_chess.common import digest
from research.cycle20.native import fresh_input
from research.cycle20.observations import build
from research.cycle20.state import query_list
from research.cycle22.exposure import Query, Scope
from .geometry import eligible
from .model import model, compile_model


def prepare(state, rays, arm, *, legacy=False, withhold=(), probe_roles=False, generation=None):
    admitted = set(eligible(state))
    rays = sorted(set(map(tuple, rays)))
    if not rays or set(rays) - admitted:
        raise ValueError(
            "Expected observed rook and target separated by two or three orthogonal cells"
        )
    compiled = model(arm) if generation is None else compile_model(arm, generation)
    w = build(state, rays)
    w.rules = list(compiled.rules)
    w.identity = replace(w.identity, model=compiled.version)
    omitted = set(withhold)
    removed = [
        asdict(s)
        for s in w.facts + w.rules
        if s.term in omitted or omitted.intersection(s.stamps)
    ]
    if omitted:
        if not omitted.issubset(
            {v for s in removed for v in [s["term"], *s["stamps"]]}
        ):
            raise ValueError("Unknown input named for withdrawal")
        w.facts = [
            s
            for s in w.facts
            if s.term not in omitted and not omitted.intersection(s.stamps)
        ]
        w.rules = [
            s
            for s in w.rules
            if s.term not in omitted and not omitted.intersection(s.stamps)
        ]
        w.identity = replace(
            w.identity, evidence=digest([w.identity.evidence, removed])
        )
    pieces = {p["id"]: p for p in state["pieces"]}
    probes = []
    kings = {}
    for (a, k), clear, attack, no in zip(
        rays, w.queries[::3], w.queries[1::3], w.queries[2::3], strict=True
    ):
        probes.extend([Query("Clear", clear, k, a), Query("Attack", attack, k, a, no)])
        if not legacy and (pieces[k]["kind"] == "king" or probe_roles):
            exposed = (
                f"(KingExposed {w.lineage['pieces'][k]} {state['actor']} {state['id']})"
            )
            probes.append(
                Query("Conditional", f"(Implication {attack} {exposed})", k, a)
            )
            kings[k] = Query("KingExposed", exposed, k)
    probes.extend(kings.values())
    w.queries = query_list(
        list(dict.fromkeys(q for p in probes for q in (p.term, p.contrary) if q))
    )
    inputs, _ = fresh_input(w.facts, w.rules)
    key = digest(
        [asdict(w.identity), inputs, w.queries, rays, state["actor"], arm, legacy]
    )
    return Scope(
        w, probes, state["actor"], key, digest(state), arm, {"withheld": removed}
    )
