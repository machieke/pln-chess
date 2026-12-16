"""Typed readouts over existing finite native inputs. No evaluation imports."""

from dataclasses import dataclass, replace, asdict
from pln_chess.common import digest
from research.cycle15.native_reasoner import parse, render
from research.cycle20.observations import build, eligible, models
from research.cycle20.native import fresh_input
from research.cycle20.state import query_list
from research.cycle21.policy import classification


@dataclass(frozen=True)
class Query:
    kind: str
    term: str
    target: str
    source: str | None = None
    contrary: str | None = None


@dataclass
class Scope:
    workspace: object
    probes: list
    actor: str
    key: str
    raw: str
    arm: str
    intervention: dict


def prepare(state, rays, arm, *, legacy=False, withhold=(), probe_roles=False):
    admitted = set(eligible(state))
    rays = sorted(set(map(tuple, rays)))
    if not rays or set(rays) - admitted:
        raise ValueError(
            "Expected observed rook and target three orthogonal steps apart"
        )
    w = build(state, rays, models()[arm])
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


def project(scope, ticket, state, receipt, answers):
    qs = scope.workspace.queries
    if len(answers) != len(qs):
        raise ValueError("Incomplete native readouts")
    byterm = dict(zip(qs, answers, strict=True))
    retained = {}
    for row in state["queues"][1]:
        prop, tv = row[1]
        term = render(prop)
        if term in byterm:
            retained.setdefault(term, []).append(row)
    result = []
    for p in scope.probes:
        pos, neg = byterm[p.term], byterm.get(p.contrary)
        status = classification(pos, neg)
        result.append(
            dict(
                **asdict(p),
                answer=pos,
                contrary_answer=neg,
                classification=status,
                presence=pos is not None,
                retained=retained.get(p.term, []),
                contrary_retained=retained.get(p.contrary, []),
                unknown=("pending" if state["queues"][0] else "exhausted")
                if status == "unknown"
                else None,
            )
        )
    return dict(
        raw=scope.raw,
        arm=scope.arm,
        actor=scope.actor,
        rays=scope.workspace.rays,
        scope=scope.key,
        ticket=asdict(ticket),
        identity=state["identity"],
        selected=state["selected_steps"],
        snapshot=state["snapshot"],
        parent=state["parent"],
        pending=len(state["queues"][0]),
        termination=state["completion"],
        receipt=receipt,
        records=result,
    )
