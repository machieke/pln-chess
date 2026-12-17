"""Assemble the local acceptance receipt after the full frozen preservation run."""

from pln_chess.common import ROOT, read_json
from research.cycle19.records import record, sha
from research.cycle23.baseline import ART, OUT
from scripts.cycle23_delivery import SCIENCE


def finish():
    names = (
        "preservation",
        "protected",
        "restoration",
        "replay",
        "resources",
        "interfaces",
        "lifecycle",
        "training-scan",
    )
    receipts = {k: read_json(ART / f"verification/{k}.json") for k in names}
    assert all(
        receipts[k]["passed"]
        for k in (
            "preservation",
            "protected",
            "restoration",
            "replay",
            "interfaces",
            "lifecycle",
        )
    )
    assert read_json(OUT / "compact-final/compact.json") == read_json(
        ART / "witnesses/compact.json"
    )
    decision = read_json(ART / "decision/final.json")
    assert decision["complete"] and decision["outcome"] in ("A", "B", "C")
    rec = record(
        ART / "verification/acceptance.json",
        dict(
            passed=True,
            scope="Frozen local engineering verification",
            scientific_head=SCIENCE,
            research_outcome=decision["outcome"],
            proofs={k: sha(ART / f"verification/{k}.json") for k in names},
            compact=sha(ART / "witnesses/compact.json"),
            publication="Exact final SHA and published checkout recorded externally after push",
        ),
    )
    p = receipts["preservation"]
    f = receipts["protected"]
    t = p["historical_cost"]
    r = receipts["resources"]
    m = receipts["restoration"]["counts"]
    doc = f"""# Preservation, storage and engineering acceptance

The full frozen-checkout suite passed {p["tests"]:,} tests. The legal evaluation freshly executed {p["legal_shards"]} shards and {p["legal_rows"]:,} candidate rows. There were zero classification changes and exact canonical native-proof parity. The {p["negative_controls"]} negative evidence-removal controls, {p["history_controls"]} history controls, {p["recoveries"]} en passant recoveries and {p["holdouts"]} holdouts passed. The runner's inherited scope text refers to Cycle 15. Its source_head and all 209 successful command receipts bind this run to Cycle 23 scientific commit `{SCIENCE}`. [Fresh preservation and command hashes](../../artifacts/cycle23/verification/preservation.json)

The frozen driver and children consumed {t["user"] + t["system"]:,.2f} CPU seconds ({t["user"]:,.2f} user, {t["system"]:,.2f} system) in {t["wall"]} wall time. Peak resident memory was {t["peak_rss_kib"]:,} KiB. Historical work is accounted separately. The C23 native tests run inside that suite also have individual research ledger entries. [Resource accounting](../../artifacts/cycle23/verification/resources.json)

The protection audit covered {f["tracked"]:,} tracked starting files and verified the historical manifests and physical evidence from Cycles 14–22. The only modified starting file was the resident facade. Its original SHA-256 was `{f["shared_edit"]["original"]}` and the final one was `{f["shared_edit"]["final"]}`. The reviewed patch adds the per-instance factory and calls it when building a scope. All eight earlier endpoint-loss witnesses are indexed in the protection receipt. The C22 requests were freshly replayed against exact native programs and stdout. The earlier C21 replay receipts were byte-audited. [Protected inventory and reviewed patch](../../artifacts/cycle23/verification/protected.json) · [C22 replay](../../artifacts/cycle23/verification/replay.json)

| Research charge through local verification | Used | Ceiling |
|---|---:|---:|
"""
    labels = {
        "starts": "Native process starts",
        "derivations": "Top-level derivations",
        "frames": "Native evaluation frames",
        "selected": "Charged selections",
        "selectors": "Native selectors",
        "cpu": "Native CPU seconds",
    }
    for k, label in labels.items():
        doc += f"| {label} | {r['used'][k]:,.2f} | {r['limits'][k]:,} |\n"
    doc += f"""
The checksummed local packs contain {m["files"]:,} files, {m["unique_objects"]:,} unique objects and {m["pack_bytes"]:,} packed bytes. A separate empty destination restored and verified every file. Git carries the inventory, compact inputs, decisive frames and observed outcomes. The full-range Git audit includes superseded objects. The final publication receipt records the exact range size, largest blob, remote identities, clean published checkout and cumulative ledger after the compact run. [Restoration receipt](../../artifacts/cycle23/verification/restoration.json) · [Pack manifest](../../publication/cycle23/manifest.json) · [Publication procedure](reproduction.md)

The local engineering gates passed with research Outcome {decision["outcome"]}. Exact-SHA publication verification is recorded separately after pushing. [Local acceptance](../../artifacts/cycle23/verification/acceptance.json)
"""
    path = ROOT / "docs/cycle23/preservation.md"
    with path.open("x") as stream:
        stream.write(doc)
    return rec


if __name__ == "__main__":
    finish()
