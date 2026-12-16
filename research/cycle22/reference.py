"""Independent offline evaluation of scoped fixed-rook propositions."""

from itertools import product
import chess
from pln_chess.common import digest, ROOT, read_json
from research.cycle15.observations import validate_state
from research.cycle19.measurements import bindings
from research.cycle19.records import record

VERSION = "c22-fixed-rook-completions-v1"


def measure(state, rays, kind, target, source=None):
    validate_state(state)
    pieces = {p["id"]: p for p in state["pieces"]}
    common = dict(
        contract=VERSION,
        implementation=chess.__version__,
        state=digest(state),
        kind=kind,
        target=target,
        source=source,
        scope=rays,
        actor=state["actor"],
    )

    def empty(status):
        return dict(**common, status=status, value=None, completions=0, witnesses=[])

    if kind == "Conditional":
        return empty("native-conditional-probe")
    if target not in pieces:
        return empty("role-refusal")
    candidates = [a for a, t in rays if t == target and (source is None or a == source)]
    if not candidates or any(bindings(state, a, target)[0] is None for a in candidates):
        return empty("role-refusal")
    if kind == "KingExposed":
        if (
            pieces[target]["kind"] != "king"
            or pieces[target]["owner"] != state["actor"]
        ):
            return empty("schema-inapplicable")
        candidates = [a for a in candidates if pieces[a]["owner"] != state["actor"]]
        if not candidates:
            return empty("schema-inapplicable")
    elif kind not in ("Clear", "Attack"):
        raise ValueError("Unknown reference contract")
    holes = sorted(set(map(tuple, state["unknown"])))
    if len(holes) > 4:
        return empty("completion-limit-refusal")
    board = chess.Board(None)
    for p in pieces.values():
        board.set_piece_at(
            chess.square(*p["cell"]),
            chess.Piece(getattr(chess, p["kind"].upper()), p["owner"] == "white"),
        )
    target_sq = chess.square(*pieces[target]["cell"])
    hashes = []
    examples = {}
    values = []
    for bits in product((False, True), repeat=len(holes)):
        for cell, occupied in zip(holes, bits):
            board.set_piece_at(
                chess.square(*cell),
                chess.Piece(chess.PAWN, chess.WHITE) if occupied else None,
            )
        if kind == "Clear":
            cells = bindings(state, source, target)[0]["cells"]
            value = all(board.piece_at(chess.square(*c)) is None for c in cells)
        else:
            value = any(
                target_sq in board.attacks(chess.square(*pieces[a]["cell"]))
                for a in candidates
            )
        h = digest([common["state"], holes, bits])
        hashes.append(h)
        values.append(value)
        examples.setdefault(
            value,
            dict(occupied=[c for c, b in zip(holes, bits) if b], value=value, hash=h),
        )
    determinate = len(examples) == 1
    return dict(
        **common,
        status="measured" if determinate else "ambiguous",
        value=values[0] if determinate else None,
        completions=len(hashes),
        completion_hashes=hashes,
        witnesses=list(examples.values()),
    )


def historical(out):
    old = ROOT / "artifacts/cycle21"
    states = {
        r["state"]["id"]: r["state"]
        for r in read_json(old / "registration/workloads.json")["held"]
    }
    rows = []
    for req in read_json(old / "holdout/P2.json")["requests"]:
        for t in req["targets"]:
            if t["reference"] is not None:
                continue
            a, k = t["ray"]
            ref = measure(states[req["state"]], [t["ray"]], t["target"], k, a)
            rows.append(
                dict(
                    state=req["state"],
                    arm=req["arm"],
                    ray=t["ray"],
                    kind=t["target"],
                    prior=t["classification"],
                    query=t["query"],
                    group=t["group"],
                    ref=ref,
                )
            )
    assert (
        len(rows) == 30
        and sum(
            t["kind"] == "Attack" and t["prior"].startswith("supported") for t in rows
        )
        == 12
    )
    return record(out, rows)
