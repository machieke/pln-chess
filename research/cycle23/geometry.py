"""Observation admission. Inputs contain no evaluation labels."""

from research.cycle15.observations import ray, validate_state


def eligible(state):
    validate_state(state)
    return {
        (a["id"], t["id"]): len(cells)
        for a in state["pieces"]
        if a["kind"] == "rook"
        for t in state["pieces"]
        for shape, cells in [ray(a["cell"], t["cell"])]
        if shape == "orthogonal" and len(cells) in (2, 3)
    }
