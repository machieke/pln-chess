"""Inventory every blocked antecedent visited during the registered training scan."""

import chess, chess.pgn
from pln_chess.common import digest, read_json
from research.cycle19.corpus import SOURCE
from research.cycle19.records import record, sha
from research.cycle23.analysis import compressed
from research.cycle23.baseline import ART


def run():
    manifest = read_json(ART / "registration/cohort.json")
    assert sha(SOURCE) == manifest["source_sha256"]
    training = {r["game_index"]: r for r in manifest["training"]}
    logs = {
        r["index"]: r for r in manifest["scan"] if r["c19"] == "A" and r["examined"]
    }
    excluded = []
    with SOURCE.open() as stream:
        for index in range(1, max(logs) + 1):
            game = chess.pgn.read_game(stream)
            if index not in logs:
                continue
            log = logs[index]
            board = game.board()
            moves = list(game.mainline_moves())
            assert (
                digest(
                    [
                        game.headers.get("Event"),
                        game.headers.get("Round"),
                        [m.uci() for m in moves],
                    ]
                )
                == log["game"]
            )
            count = 0
            selected = False
            for ply, m in enumerate(moves[: log["examined"]], 1):
                board.push(m)
                for a, p in sorted(board.piece_map().items()):
                    if p.piece_type != chess.ROOK:
                        continue
                    for t in sorted(board.piece_map()):
                        if sorted(
                            (
                                abs(chess.square_file(a) - chess.square_file(t)),
                                abs(chess.square_rank(a) - chess.square_rank(t)),
                            )
                        ) != [0, 4]:
                            continue
                        blockers = board.occupied & chess.between(a, t)
                        if not blockers:
                            selected = True
                            root = training[index]
                            assert (ply, board.fen()) == (root["ply"], root["fen"])
                            assert [
                                [chess.square_file(s), chess.square_rank(s)]
                                for s in (a, t)
                            ] == root["endpoint_locations"]
                            break
                        excluded.append(
                            dict(
                                game=log["game"],
                                index=index,
                                ply=ply,
                                source=chess.square_name(a),
                                target=chess.square_name(t),
                                occupied=[
                                    chess.square_name(sq)
                                    for sq in chess.scan_forward(blockers)
                                ],
                                reason="false-antecedent",
                                admitted=False,
                            )
                        )
                        count += 1
                    if selected:
                        break
                if selected:
                    break
            assert (
                selected == (index in training) and count == log["blocked_candidates"]
            )
    path = ART / "verification/blocked-exclusions.json.gz"
    h = compressed(path, excluded)
    return record(
        ART / "verification/training-scan.json",
        dict(
            blocked=len(excluded),
            index=path.name,
            sha256=h,
            unknown_archived=0,
            distinct_admitted=len(training),
            source_hash=manifest["source_sha256"],
        ),
    )


if __name__ == "__main__":
    run()
