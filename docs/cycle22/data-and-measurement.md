# Population and independent measurements

The outcome-blind scan examined 47 games in the licensed TCEC Season 26 Division P archive. It admitted 24 distinct archived roots, one per game. Each original position and hypothetical successor stay together in their split. Development and held-out evaluation each also include three constructed families. Raw states, PGN hash, acquisition receipt, split, source move prefixes, original FENs, fixed endpoints, displacement and queried actor are recorded in the manifest. Each original has a real archived side to move. The hypothetical successor has no observed game turn. [Census, source and paired states](../../artifacts/cycle22/registration/roots.json) · [Structural selection](../../research/cycle22/registration.py)

| Archived split | Games | States | Blocker removed | Blocker inserted | Irrelevant move |
|---|---:|---:|---:|---:|---:|
| Development | 12 | 24 | 3 | 5 | 4 |
| Held out | 12 | 24 | 1 | 7 | 4 |

There was zero game-identity overlap with Cycle 19 learned-rule training or Cycle 21 panel roots. All 24 game identities had appeared in the earlier Cycle 16 or 17 corpus. Three games in each split also match the Cycle 10 legal archive inventory. The same publisher, engines and openings can occur throughout. Different displacements were selected through the preregistered structural fallback when a preferred change was unavailable. [Registration and overlap procedure](registration.md)

The offline reference reconstructs fixed-source influence using python-chess. Clearance uses independent path occupancy. Exposure asks whether any **admitted opposing source** attacks the observed king owned by the original actor, using that same completion for every source. Incorrect actor/king bindings are recorded as schema-inapplicable. Raw states and native results are produced before scoring. The evaluator supplies no grouping, inference or stopping input. [Reference implementation](../../research/cycle22/reference.py) · [Evaluation driver](../../research/cycle22/study.py)

For a fixed observed rook and fixed observed endpoint, influence depends only on occupied intervening squares. Unknown piece identities are therefore unnecessary for this question. Up to four unknown occupancies produce at most sixteen empty/occupied completions. A query is measured only if every completion agrees. The audit retains completion hashes and two opposing witnesses when outcomes differ. These completions describe structural occupancy. They make no claim about every legal board, other possible attackers or complete king safety. [Partial-state records](../../artifacts/cycle22/measurements/cycle21-partial.json)

| Previously unmeasured Cycle 21 target | Count | New reference result |
|---|---:|---|
| Supported Attack | 12 | All 12 unanimously true |
| Unknown Attack | 12 | 6 unanimously true, 6 ambiguous |
| Unknown Clear | 6 | All 6 ambiguous |

This diagnostic resolves 18 of 30 historical observations. It preserves the other 12 as ambiguous and keeps all 30 outside the new held-out counts. [Historical audit](../../artifacts/cycle22/measurements/cycle21-partial.json)
