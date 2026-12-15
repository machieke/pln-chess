"""Join immutable scoped decisions to the original target and receipt identities."""

from collections import Counter
from pln_chess.common import ROOT, read_json
from research.cycle19.records import record
from .study import manifest


def attribution(out):
    m = manifest()
    lab = read_json(out / "diagnosis/summary.json")
    h = read_json(ROOT / "artifacts/cycle20/combined-workloads.json")
    losses = []
    scopes = []
    for old in h:
        i, case = next(
            (i, c)
            for i, c in enumerate(m["development"])
            if c["state"]["id"] == old["state"] and len(c["rays"]) == old["size"]
        )
        p = {
            k: read_json(out / "development/rows" / f"{i}-{old['arm']}-{k}.json")
            for k in ("L1", "P2", "G")
        }
        diag = [r for r in lab["runs"] if r["case"] == i and r["arm"] == old["arm"]]
        for j, c in enumerate(old["c"]):
            local = p["L1"]["targets"][j]
            global_ = p["G"]["targets"][j]
            t = dict(
                state=old["state"],
                arm=old["arm"],
                size=old["size"],
                ray=local["ray"],
                target=local["target"],
                legacy=c["local"],
                mapped_single=local["classification"],
                combined_64=c["combined"],
                pair=p["P2"]["targets"][j]["classification"],
                combined_equal_allowance=global_["classification"],
                legacy_receipt=old["fresh_separate_receipts"][4 * (j // 2) + 2 + j % 2],
                baseline_receipt=old["receipt"],
                mapping_changed=c["local"] != local["classification"],
            )
            scopes.append(t)
            if c["local"] == c["combined"]:
                continue
            sources = {}
            recovery = []
            cap_effects = []
            for run in diag:
                for cp in run["checkpoints"]:
                    if (
                        run["caps"] == [128, 256]
                        and cp["allowance"] > 64
                        and cp["targets"][j]["classification"] == c["local"]
                    ):
                        recovery.append(cp["receipt"])
            g = p["G"]["groups"].get(global_.get("group"), {})
            if g:
                r = read_json(
                    out / "development/groups" / global_["group"] / "result.json"
                )
                for cp in r["checkpoints"]:
                    if (
                        r["capacities"] == [128, 256]
                        and cp["allowance"] > 64
                        and cp["targets"][j]["classification"] == c["local"]
                    ):
                        recovery.append(cp["receipt"])
            if len(diag) == 2:
                for base in diag[0]["checkpoints"]:
                    w = next(
                        (
                            v
                            for v in diag[1]["checkpoints"]
                            if v["allowance"] == base["allowance"]
                        ),
                        None,
                    )
                    if (
                        w
                        and base["targets"][j]["classification"]
                        != w["targets"][j]["classification"]
                    ):
                        cap_effects.append([base["receipt"], w["receipt"]])
            sources["additional_work"] = dict(
                evidence="direct" if recovery else "unestablished",
                receipts=sorted(set(recovery)),
            )
            sources["capacity"] = dict(
                evidence="direct" if cap_effects else "unestablished",
                receipts=cap_effects,
            )
            sources["scope"] = dict(
                evidence="direct"
                if local["classification"] != c["combined"]
                else "unestablished",
                mapped_single_receipt=p["L1"]["groups"]
                .get(local.get("group"), {})
                .get("receipt"),
                combined_64_receipt=old["receipt"],
            )
            sources["evidence_restriction"] = "unestablished for this exact input"
            sources["execution_failure"] = any(
                r["status"] != "executed" for r in p.values()
            )
            losses.append(
                dict(
                    **t,
                    flags=sources,
                    additional_work_recovered=bool(recovery),
                    matched_capacity_changed=bool(cap_effects),
                    unresolved_recovery=not recovery and not cap_effects,
                )
            )
    assert len(losses) == 302 and len(scopes) == 600
    record(out / "attribution/scopes.json", scopes)
    record(out / "attribution/losses.json", losses)
    return record(
        out / "attribution/summary.json",
        dict(
            losses=len(losses),
            directions=dict(Counter(r["legacy"] for r in losses)),
            recovered=sum(r["additional_work_recovered"] for r in losses),
            capacity_changed=sum(r["matched_capacity_changed"] for r in losses),
            unresolved=sum(r["unresolved_recovery"] for r in losses),
            exact_evidence_restrictions=0,
            mapping_classification_changes=sum(r["mapping_changed"] for r in scopes),
            scope_changes=sum(r["mapped_single"] != r["combined_64"] for r in scopes),
        ),
    )


def checkpoint_times(out):
    """First observed support on the checkpoint grid, using native frame wall time."""
    lab = read_json(out / "diagnosis/summary.json")
    rows = []
    for run in lab["runs"]:
        bases = run["checkpoints"][0]["targets"]
        for i, target in enumerate(bases):
            wall = 0.0
            interval = None
            previous = 0
            for cp in run["checkpoints"]:
                before = wall
                wall += cp["cost"]["wall"]
                current = cp["targets"][i]
                if current["classification"].startswith("supported"):
                    interval = dict(
                        selected=[previous, cp["selected"]],
                        native_wall_seconds=[before, wall],
                        endpoint=current["classification"],
                        receipt=cp["receipt"],
                    )
                    break
                previous = cp["selected"]
            rows.append(
                dict(
                    case=run["case"],
                    arm=run["arm"],
                    caps=run["caps"],
                    ray=target["ray"],
                    target=target["target"],
                    first_observed=interval,
                    censored=interval is None,
                )
            )
    return dict(
        boundary="Summed native frame wall; excludes process startup, decoding and receipt writes. Checkpoint intervals. No serving early stop.",
        targets=rows,
    )
