"""Validate the independently versioned extension after the intact parent."""

from dataclasses import asdict, dataclass
from functools import lru_cache
from pln_chess.common import ROOT, digest, read_json
from research.cycle15.knowledge import load_rules, templates
from research.cycle15.native_reasoner import Sentence
from research.cycle19.learning import PATH
from research.cycle19.records import sha
from .baseline import ART

EXTENSION = ROOT / "knowledge/cycle23/clear_three.metta"
TERM = (
    "(Implication (RayPath $a $t (Cons $c1 (Cons $c2 (Cons $c3 Nil))) $shape $s) "
    "(Implication (Empty $c1 $s) (Implication (Empty $c2 $s) "
    "(Implication (Empty $c3 $s) (Clear $a $t $shape $s)))))"
)
ARMS = ("Z3", "S3", "L3-D", "L3-S")
BASE_HASH = "0c1fd0e7a640f06528b0c1dd2889e24dc93a7c3dd3142e79f14a80f3de67ee51"
PARENTS = {
    "D-AB": "f456f4ce99c65d284c65ee5c9e9f8ddf2b26948e14efe88b370a58308d6a92a0",
    "S-AA": "54a62e052a006ce3817bfdf015040370749f7e476b3fa0640a973f087707d729",
}


def component(tv, ancestry=(), evidence=(), origin="supplied-domain-rule-template"):
    value = dict(
        name="clear-three",
        declaration=TERM,
        origin=origin,
        truth_value=tv,
        ancestry=list(ancestry),
        evidence=list(evidence),
    )
    return dict(**value, generation=digest(value))


@dataclass(frozen=True)
class Model:
    rules: tuple
    manifest: dict
    version: str


def validated_generation(name):
    value = read_json(ART / f"learning/{name}.json")
    log = read_json(ART / "learning/receipts.json")
    steps = log["refit" if name == "refit" else "revisions"]
    annotations = {digest(a): a for a in log["annotations"]}
    used = {}
    before = {"strength": 0.5, "confidence": 0.0}
    for step in steps:
        a = annotations[step["annotation"]]
        tv = step["output"]
        if (
            not a["admitted"]
            or a["ancestry"] != step["ancestry"]
            or a["ancestry"] in used
            or step["before"] != before
            or tv[0] != "LearnedBelief"
            or tv[1][0] != "stv"
            or list(map(float, tv[1][1:]))
            != [step["after"]["strength"], step["after"]["confidence"]]
        ):
            raise ValueError("Broken native revision provenance")
        used[a["ancestry"]] = step["annotation"]
        before = step["after"]
    ancestry = sorted(used)
    expected = component(
        before, ancestry, [used[a] for a in ancestry], "learned-rule-truth-value"
    )
    if value != expected:
        raise ValueError("Extension differs from its measured revision chain")
    return value


def compile_model(arm, generation=None, *, extension=EXTENSION):
    if arm not in (*ARMS, "prior", "refit", "all-supplied"):
        raise ValueError("Unregistered arm")
    parent_name = "S-AA" if arm == "L3-S" else "D-AB"
    supplied = arm == "all-supplied"
    parent = (
        None
        if supplied
        else read_json(ROOT / "artifacts/cycle19/learning/models.json")[parent_name][
            "model"
        ]
    )
    if sha(PATH) != BASE_HASH or (parent and parent["version"] != PARENTS[parent_name]):
        raise ValueError("Unexpected base rules or checkpoint")
    base = load_rules(parent, path=PATH)
    if len(base) != 12 or templates(extension) != {"clear-three": TERM}:
        raise ValueError("Unexpected composite structure")
    imports = []
    for (name, term), s in zip(templates(PATH).items(), base, strict=True):
        original = parent["rules"].get(name) if parent else None
        payload = dict(
            declaration=term,
            native=s.metta(),
            sentence=asdict(s),
            checkpoint_component=original,
        )
        imports.append(dict(name=name, payload=digest(payload), **payload))
    rules = list(base)
    if arm in ("L3-D", "L3-S", "refit"):
        if generation is None:
            filename = "refit" if arm == "refit" else "learned"
            generation = validated_generation(filename)
        tv = generation["truth_value"]
        ancestry = generation["ancestry"]
        evidence = generation["evidence"]
        expected = component(tv, ancestry, evidence, "learned-rule-truth-value")
        if (
            generation != expected
            or sorted(set(ancestry)) != ancestry
            or len(ancestry) != len(set(evidence))
            or len(ancestry) != len(evidence)
            or not all(a.startswith("tcec_game_") for a in ancestry)
        ):
            raise ValueError("Invalid learned generation")
    elif generation is not None:
        raise ValueError("Unexpected learning generation")
    elif arm != "Z3":
        generation = component(
            dict(strength=0.5, confidence=0.0)
            if arm == "prior"
            else dict(strength=1.0, confidence=0.95)
        )
    if generation:
        tv = generation["truth_value"]
        ancestry = tuple(generation["ancestry"])
        rules.append(
            Sentence(
                TERM,
                tv["strength"],
                tv["confidence"],
                ("rule_clear-three",)
                + tuple("train_" + digest(a)[:24] for a in ancestry),
                generation["origin"],
                ancestry,
            )
        )
    manifest = dict(
        domain="c23-relative-rook-v1",
        admission="orthogonal-two-or-three-v1",
        lengths=[2, 3],
        parent_version=parent["version"] if parent else "supplied",
        parent_hash=digest(parent),
        structure_hash=digest(templates(PATH)),
        file_hash=sha(PATH),
        extension_file=sha(extension),
        imported=imports,
        extension=generation,
        compiled=digest([r.metta() for r in rules]),
        runtime=digest(read_json(ROOT / "configs/runtime-lock.json")),
    )
    return Model(tuple(rules), manifest, digest(manifest))


@lru_cache(maxsize=7)
def model(arm):
    return compile_model(arm)
