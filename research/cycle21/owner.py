"""One authoritative native prefix per named consumer, with atomic set replacement."""

from copy import deepcopy
from dataclasses import dataclass, field, replace
from threading import Lock, RLock, Thread
from uuid import uuid4
from pln_chess.common import digest
from research.cycle20.native import fresh_input, resume, decode
from research.cycle20.observations import COMBINED
from research.cycle20.state import validate, query_list, export
from .transport import Resident, SerializedFrame


@dataclass(frozen=True)
class Ticket:
    name: str
    epoch: int
    generation: str
    snapshot: str
    session: str


@dataclass
class Entry:
    ticket: Ticket
    identity: object
    state: dict
    live: Resident
    request: Lock = field(default_factory=Lock)
    cache: dict = field(default_factory=dict)
    retired: bool = False


class Stale(ValueError):
    pass


class Owner:
    def __init__(self, meter, hook=None):
        self.meter = meter
        self.hook = hook or (lambda *args: None)
        self.lock = RLock()
        self.current = {}
        self.epochs = {}
        self.dependencies = {}
        self.history = {}

    def _checked(self, ticket):
        e = self.current.get(ticket.name)
        if e is None or e.retired or e.ticket != ticket:
            raise Stale("Ticket is no longer current")
        return e

    def ticket(self, name):
        with self.lock:
            if name not in self.current:
                raise Stale("Current generation unavailable")
            return self.current[name].ticket

    def _invalidate(self, names):
        old = []
        epochs = {}
        for name in names:
            epochs[name] = self.epochs[name] = self.epochs.get(name, 0) + 1
            e = self.current.pop(name, None)
            if e is not None:
                e.retired = True
                old.append(e)
        return old, epochs

    @staticmethod
    def _retire(entries):
        def after_request(entry):
            with entry.request:
                entry.live.close()

        for e in entries:
            if e.request.acquire(blocking=False):
                try:
                    e.live.close()
                finally:
                    e.request.release()
            else:
                Thread(target=after_request, args=(e,), daemon=True).start()

    def replace(
        self,
        workspaces,
        *,
        steps=64,
        caps=(128, 256),
        initial_queries=None,
        model=None,
        observation=None,
    ):
        if not workspaces or not 0 <= steps <= 64:
            raise ValueError("Invalid raw generation request")
        with self.lock:
            if model is not None or observation is not None:
                affected = {
                    k
                    for k, (m, obs) in self.dependencies.items()
                    if m == model or observation in obs
                }
                if affected != set(workspaces):
                    raise ValueError("Replacement must cover every affected consumer")
            old, epochs = self._invalidate(workspaces)
            for name, w in workspaces.items():
                self.dependencies[name] = (
                    w.identity.model,
                    tuple(w.lineage["source_events"]),
                )
        self._retire(old)
        entries = {}
        try:
            for name, w in workspaces.items():
                qs = query_list((initial_queries or {}).get(name, w.queries))
                live = Resident(self.meter).__enter__()
                try:
                    r = live.load(
                        w,
                        qs,
                        replace(COMBINED, steps=steps, tasks=caps[0], beliefs=caps[1]),
                    )
                    state = self._validate_native(w.identity, r, qs, None, steps, live)
                    ids, _ = fresh_input(w.facts, w.rules)
                    if state["inputs"] != ids:
                        raise ValueError("Changed raw input identities")
                    t = Ticket(
                        name,
                        epochs[name],
                        digest(state["identity"]),
                        state["snapshot"],
                        uuid4().hex,
                    )
                    entries[name] = Entry(t, w.identity, state, live)
                except BaseException:
                    live.close()
                    raise
            with self.lock:
                if any(
                    self.epochs[k] != v or k in self.current for k, v in epochs.items()
                ):
                    raise Stale("Raw replacement superseded")
                self.current.update(entries)
                for e in entries.values():
                    self.history[e.ticket.snapshot] = (e.identity, e.state)
                return {k: e.ticket for k, e in entries.items()}
        except BaseException as exc:
            for e in entries.values():
                e.live.close()
            self.meter.event("replacement-discarded", error=repr(exc))
            raise

    @staticmethod
    def _validate_native(identity, r, qs, parent, steps, live):
        s = r["state"]
        receipt = r["receipt"]
        if live.current is not s or live.frames[-1] is not receipt:
            raise ValueError("Unowned native result")
        validate(s, identity, s["snapshot"])
        queues, selected, answers, _ = decode(receipt, qs, 1)
        if not (
            s["native_receipt"] == digest(receipt)
            and r["derivations"] == 1
            and queues == s["queues"]
            and selected == r["selected"]
            and len(selected) <= steps
            and r["readouts"]
            == [
                dict(
                    query=q,
                    answer=a,
                    snapshot=s["snapshot"],
                    generation=s["identity"],
                    native_receipt=s["native_receipt"],
                )
                for q, a in zip(qs, answers)
            ]
        ):
            raise ValueError("Decoded result disagrees with producing frame")
        if s["parent"] != (parent["snapshot"] if parent else None) or s[
            "selected_steps"
        ] != len(selected) + (parent["selected_steps"] if parent else 0):
            raise ValueError("Invalid native prefix lineage")
        if parent and any(
            s[k] != parent[k] for k in ("identity", "capacities", "inputs")
        ):
            raise ValueError("Continuation changed inputs")
        return s

    def _operate(self, t, queries, steps):
        qs = query_list(queries)
        try:
            with self.lock:
                e = self._checked(t)
        except Stale:
            self.meter.event("rejected", reason="stale ticket", snapshot=t.snapshot)
            raise
        with e.request:
            try:
                with self.lock:
                    self._checked(t)
                    if steps is None and (t, tuple(qs)) in e.cache:
                        value = deepcopy(e.cache[t, tuple(qs)])
                    else:
                        value = None
                if value is not None:
                    self.meter.event("cache-hit", snapshot=t.snapshot, queries=qs)
                    with self.lock:
                        self._checked(t)
                        return value, True
                self.hook("before-native", t)
                e.live.dispatched = lambda: self.hook("native-dispatched", t)
                if steps is None:
                    if e.live.proc is None:
                        rows = self.historic(t.snapshot, qs)["readouts"]
                        for row in rows:
                            row["snapshot"] = t.snapshot
                    else:
                        rows = e.live.read(e.identity, t.snapshot, qs)
                else:
                    if e.live.proc is None:
                        raise ValueError("Closed session cannot continue")
                    r = e.live.advance(e.identity, t.snapshot, qs, steps)
                    child = self._validate_native(
                        e.identity, r, qs, e.state, steps, e.live
                    )
                self.hook("after-native", t)
                with self.lock:
                    self._checked(t)
                    if steps is None:
                        e.cache[t, tuple(qs)] = deepcopy(rows)
                        return deepcopy(rows), False
                    new = replace(t, snapshot=child["snapshot"])
                    e.ticket = new
                    e.state = child
                    e.cache.clear()
                    self.history[new.snapshot] = (e.identity, child)
                    return new
            except Stale:
                self.meter.event("superseded", snapshot=t.snapshot)
                raise
            except BaseException as exc:
                e.live.close()
                self.meter.event(
                    "operation-failed", error=repr(exc), snapshot=t.snapshot
                )
                raise

    def read(self, t, queries):
        return self._operate(t, queries, None)

    def advance(self, t, queries, steps, *, capacities=None):
        if capacities is not None or type(steps) is not int or not 0 <= steps <= 64:
            self.meter.event(
                "rejected", reason="capacity or allowance", snapshot=t.snapshot
            )
            raise ValueError("Continuation requires fixed capacities and 0–64 steps")
        return self._operate(t, queries, steps)

    def historic(self, snapshot, queries):
        with self.lock:
            identity, state = self.history[snapshot]
        return resume(
            state, identity, snapshot, queries, reasoner=SerializedFrame(self.meter)
        )

    def export(self, snapshot, path):
        with self.lock:
            identity, state = self.history[snapshot]
        export(path, state, identity)

    def close(self):
        with self.lock:
            old, _ = self._invalidate(tuple(self.epochs))
            self.dependencies.clear()
        self._retire(old)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
