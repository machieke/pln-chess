"""Versioned partitions over the existing generation-safe native Owner."""

from contextlib import contextmanager
from dataclasses import dataclass, asdict
from threading import RLock, Lock
from pln_chess.common import digest, read_json
from research.cycle20.native import decode, resume
from research.cycle20.state import Identity, export, restore
from research.cycle21.owner import Owner, Ticket, Stale
from research.cycle21.registration import groups
from research.cycle21.transport import SerializedFrame
from .exposure import prepare, project


@dataclass(frozen=True)
class ScopedTicket:
    partition: str
    epoch: int
    group: str
    native: Ticket


@dataclass
class Group:
    owner: Owner
    scope: object
    initial_queries: list
    entry: object
    operations: int = 0

    def alive(self):
        process = self.entry.live.proc
        return process is not None and process.poll() is None


class Workspaces:
    def __init__(self, meter, hook=None, *, scope_factory=prepare):
        self._scope_factory = scope_factory
        self.meter = meter
        self.hook = hook
        self.lock = RLock()
        self.writer = Lock()
        self.active = {}
        self.history = {}
        self.epoch = 0
        self.partition = None
        self.closed = False
        self.retiring = []

    def _retire(self, groups):
        for group in groups:
            group.owner.close()
            if group.entry.live.proc is not None:
                self.retiring.append(group.entry)

    def _make_room(self, active):
        # A retired pipe may still be unwinding a native call. Count it until
        # its process closes, including across successive rapid replacements.
        self.retiring = [
            entry for entry in self.retiring if entry.live.proc is not None
        ]
        while active + len(self.retiring) >= 4:
            entry = self.retiring.pop(0)
            with entry.request:
                entry.live.close()

    def replace(
        self,
        state,
        rays,
        arm="F",
        policy="P2",
        *,
        steps=64,
        caps=(128, 256),
        initial=None,
        legacy=False,
        withhold=(),
        probe_roles=False,
    ):
        if policy not in ("L1", "P2") or not 1 <= len(set(map(tuple, rays))) <= (
            8 if policy == "P2" else 4
        ):
            raise ValueError("Expected bounded L1 or P2 request")
        if type(steps) is not int or not 0 <= steps <= 64:
            raise ValueError("Invalid loading allowance")
        # Construct the complete replacement before invalidating current results.
        specs = {}
        for g in groups(rays, policy):
            scope = self._scope_factory(
                state, g, arm, legacy=legacy, withhold=withhold, probe_roles=probe_roles
            )
            qs = scope.workspace.queries if initial is None else list(initial)
            key = digest([scope.key, steps, caps, qs])
            specs[key] = (scope, qs)
        pid = digest([policy, [(k, s.workspace.rays) for k, (s, _) in specs.items()]])
        with self.writer:
            with self.lock:
                if self.closed:
                    raise ValueError("Partition owner is closed")
                if self.partition == pid and all(
                    g.alive() for g in self.active.values()
                ):
                    return self.tickets()
                self.epoch += 1
                self.partition = None
                previous = self.active
                # A call leased under the old epoch can still publish inside
                # its native Owner. Rebuild that group even if its key matches.
                kept = {
                    k: v
                    for k, v in previous.items()
                    if k in specs and not v.operations and v.alive()
                }
                self.active = {}
            self._retire(v for k, v in previous.items() if k not in kept)
            try:
                for k, (scope, qs) in specs.items():
                    if k in kept:
                        continue
                    self._make_room(len(kept))
                    owner = Owner(self.meter, self.hook)
                    native = owner.replace(
                        {k: scope.workspace},
                        steps=steps,
                        caps=caps,
                        initial_queries={k: qs},
                    )[k]
                    kept[k] = Group(owner, scope, qs, owner.current[k])
                    with self.lock:
                        self.history[native.snapshot] = owner.history[native.snapshot]
                with self.lock:
                    self.active = {k: kept[k] for k in specs}
                    self.partition = pid
                    return self.tickets()
            except BaseException:
                self._retire(kept.values())
                raise

    def tickets(self):
        with self.lock:
            if self.partition is None:
                raise Stale("Partition is unavailable")
            return [
                ScopedTicket(self.partition, self.epoch, k, g.owner.ticket(k))
                for k, g in self.active.items()
            ]

    def _checked(self, t):
        if (
            t.epoch != self.epoch
            or t.partition != self.partition
            or t.group not in self.active
        ):
            self.meter.event(
                "rejected", reason="obsolete partition", snapshot=t.native.snapshot
            )
            raise Stale("Obsolete partition")
        group = self.active[t.group]
        if group.owner.ticket(t.group) != t.native:
            raise Stale("Obsolete prefix")
        return group

    @contextmanager
    def _operation(self, ticket):
        with self.lock:
            group = self._checked(ticket)
            group.operations += 1
        try:
            yield group
        finally:
            with self.lock:
                group.operations -= 1

    def read(self, t, queries):
        with self._operation(t) as g:
            rows, hit = g.owner.read(t.native, queries)
            with self.lock:
                self._checked(t)
                return rows, hit

    def advance(self, t, steps=64):
        with self._operation(t) as g:
            new = g.owner.advance(t.native, g.scope.workspace.queries, steps)
            with self.lock:
                if (self.partition, self.epoch) != (t.partition, t.epoch):
                    raise Stale("Advanced a retired partition")
                self.history[new.snapshot] = g.owner.history[new.snapshot]
                return ScopedTicket(self.partition, self.epoch, t.group, new)

    def capture(self, t):
        """Return the exact native derivation frame and validated snapshot at this ticket."""
        with self.lock:
            g = self._checked(t)
            with g.owner.lock:
                e = g.owner._checked(t.native)
                state = e.state
                frame = next(
                    r
                    for r in reversed(e.live.frames)
                    if "(C20DERIVE)" in r["stdout"]
                    and digest(r) == state["native_receipt"]
                )
            return g.scope, state, frame

    def result(self, t):
        scope, state, frame = self.capture(t)
        qs = scope.workspace.queries
        if state["parent"] is None and self.active_initial(t) != qs:
            rows, _ = self.read(t, qs)
            receipt = rows[0]["native_receipt"]
            answers = [r["answer"] for r in rows]
        else:
            _, _, answers, _ = decode(frame, qs, 1)
            receipt = state["native_receipt"]
        value = project(scope, t, state, receipt, answers)
        with self.lock:
            self._checked(t)
            return value

    def active_initial(self, t):
        with self.lock:
            return self._checked(t).initial_queries

    def export(self, snapshot, path):
        with self.lock:
            i, s = self.history[snapshot]
        export(path, s, i)

    def historic(self, snapshot, queries):
        with self.lock:
            i, s = self.history[snapshot]
        return resume(s, i, snapshot, queries, reasoner=SerializedFrame(self.meter))[
            "readouts"
        ]

    def restore(self, path, identity, snapshot, queries):
        i = Identity(**identity)
        s = restore(path, i, snapshot)
        rows = resume(s, i, snapshot, queries, reasoner=SerializedFrame(self.meter))[
            "readouts"
        ]
        with self.lock:
            self.history[snapshot] = (i, s)
        return rows

    def close(self):
        with self.writer, self.lock:
            self.closed = True
            self.epoch += 1
            self.partition = None
            entries = list(self.active.values())
            self.active = {}
        for entry in entries:
            entry.owner.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
