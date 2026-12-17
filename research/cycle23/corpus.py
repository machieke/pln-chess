"""Outcome-blind registered archive scan and structural displacements."""

from collections import Counter
import chess
import chess.pgn
from pln_chess.common import ROOT, digest, read_json
from research.cycle19.corpus import SOURCE, root_record, roots as prior_roots
from research.cycle19.records import record, sha
from research.cycle22.registration import transition
from .baseline import ART
from .geometry import eligible


def history():
    prior = {r["game_identity"]: r["split"] for r in prior_roots()}
    old = {
        f"c{c}": {
            r["game_identity"]
            for r in read_json(ROOT / f"artifacts/cycle{c}/corpus-registration.json")[
                "roots"
            ]
        }
        for c in (16, 17)
    }
    c22 = read_json(ROOT / "artifacts/cycle22/registration/roots.json")["roots"]
    old["c22"] = {r["game"] for r in c22 if r["population"] == "archive"}
    law = read_json(ROOT / "artifacts/cycle10/datasets/dataset.json")["games"]
    old["c10"] = {
        digest([g["headers"].get("Event"), g["headers"].get("Round"), g["moves"]])
        for g in law
    }
    c21 = read_json(ROOT / "artifacts/cycle21/registration/workloads.json")
    used = {r["state"]["root"] for s in ("development", "held") for r in c21[s]}
    return prior, old, used


def scan():
    prior, old, used = history()
    receipt = read_json(SOURCE.parent / "receipt.json")
    assert sha(SOURCE) == receipt["downloads"]["data"]["sha256"]
    training, candidates, logs, seen = [], [], [], set()
    with SOURCE.open() as stream:
        for index in range(1, 241):
            game = chess.pgn.read_game(stream)
            if game is None:
                break
            if game.errors:
                raise ValueError("Malformed archive")
            moves = list(game.mainline_moves())
            gid = digest(
                [
                    game.headers.get("Event"),
                    game.headers.get("Round"),
                    [m.uci() for m in moves],
                ]
            )
            split = prior.get(gid)
            log = dict(
                index=index, game=gid, c19=split, examined=0, blocked_candidates=0
            )
            logs.append(log)
            if gid in seen or split == "B" or (split == "A" and len(training) >= 12):
                log["status"] = "duplicate-or-ineligible"
                continue
            seen.add(gid)
            board = game.board()
            for ply, move in enumerate(moves[:200], 1):
                board.push(move)
                log["examined"] = ply
                targets = (
                    sorted(board.piece_map())
                    if split == "A"
                    else [board.king(board.turn)]
                )
                rooks = board.pieces(chess.ROOK, not board.turn)
                if split == "A":
                    rooks = rooks | board.pieces(chess.ROOK, board.turn)
                selected = None
                for a in sorted(rooks):
                    for t in targets:
                        if t is None or sorted(
                            (
                                abs(chess.square_file(a) - chess.square_file(t)),
                                abs(chess.square_rank(a) - chess.square_rank(t)),
                            )
                        ) != [0, 4]:
                            continue
                        if split == "A" and board.occupied & chess.between(a, t):
                            log["blocked_candidates"] += 1
                            if "blocked_example" not in log:
                                log["blocked_example"] = dict(
                                    ply=ply, fen=board.fen(), source=a, target=t
                                )
                            continue
                        selected = (a, t)
                        break
                    if selected:
                        break
                if selected is None:
                    continue
                r = root_record(
                    game, moves, board, gid, index, ply, *selected, "orthogonal"
                )
                r.pop("coarse_geometry")
                if split == "A":
                    training.append(r)
                    log["status"] = "training"
                    break
                state = r["state"]
                main = (r["attacker"], r["target"])
                preferred = ("remove-blocker", "insert-blocker", "irrelevant")[
                    len(candidates) % 3
                ]
                try:
                    after, change = transition(state, main, preferred)
                except ValueError:
                    continue
                lengths = eligible(state)
                common = set(lengths) & set(eligible(after))
                pieces = {p["id"]: p for p in state["pieces"]}

                def order(pair):
                    return (
                        pair != main,
                        pair[1] != main[1],
                        lengths[pair] == 3,
                        pieces[pair[1]]["kind"] != "king",
                        pair,
                    )

                overlap = {k: gid in v for k, v in old.items()}
                overlap.update(c19=split, c21=r["id"] in used)
                fallback = any(overlap[k] for k in ("c16", "c17", "c22"))
                candidates.append(
                    dict(
                        **{k: v for k, v in r.items() if k != "state"},
                        before=state,
                        after=after,
                        primary=main,
                        rays=sorted(common, key=order)[:2],
                        transition=change,
                        overlap=overlap,
                        novelty="prior-16-17-or-22"
                        if fallback
                        else "outside-16-17-and-22",
                        population="archive",
                    )
                )
                log["status"] = "candidate"
                break
            else:
                log["status"] = "no-eligible-example"
    ordered = sorted(candidates, key=lambda r: r["novelty"] == "prior-16-17-or-22")[:24]
    for i, r in enumerate(ordered):
        r["split"] = "development" if i < 12 else "held"
    assert len({r["game_identity"] for r in ordered + training}) == len(ordered) + len(
        training
    )
    return dict(
        training=training,
        roots=ordered,
        scan=logs,
        source=str(SOURCE.relative_to(ROOT)),
        source_sha256=sha(SOURCE),
        receipt_sha256=sha(SOURCE.parent / "receipt.json"),
        license=receipt["source"]["license"],
        attribution=receipt["attribution"],
        counts=dict(Counter(r["split"] for r in ordered), training=len(training)),
    )


if __name__ == "__main__":
    record(ART / "registration/cohort.json", scan())
