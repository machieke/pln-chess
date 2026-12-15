"""Atomic per-operation admission for file and resident transports."""

from contextlib import contextmanager, closing
from pathlib import Path
import json
import re
import sqlite3
import time
from unittest.mock import patch
from pln_chess.common import ROOT, digest, read_json
from research.cycle15.native_reasoner import NativeReasoner
from research.cycle19.records import record

FIELDS = ("starts", "derivations", "frames", "selected", "selectors", "cpu")
LIMITS = (6000, 4000, 6000, 250000, 60000, 18000)
ORIGINAL = NativeReasoner.execute_program


class Refusal(RuntimeError):
    pass


class Ledger:
    def __init__(self, root, phase):
        self.root = Path(root).resolve()
        manifest = ROOT / "publication/cycle21/manifest.json"
        if manifest.is_file():
            sealed = Path(read_json(manifest)["original_local_root"]).resolve()
            if self.root.is_relative_to(sealed):
                raise ValueError(
                    "The published evidence ledger is sealed; choose a fresh output directory"
                )
        self.phase = phase
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "usage.sqlite"
        with closing(self.connect()) as db:
            db.execute(
                "create table if not exists attempts (id integer primary key, phase text, status text, requested text, details text, "
                + ", ".join(k + " real" for k in FIELDS)
                + ")"
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=60, isolation_level=None)

    def admit(self, starts, derivations, frames, selected, selectors, cpu):
        demand = (starts, derivations, frames, selected, selectors, cpu)
        if any(v < 0 for v in demand):
            raise ValueError("Negative demand")
        reserve = 1 if self.phase.startswith(("verify", "publish")) else 0.8
        with closing(self.connect()) as db:
            db.execute("begin immediate")
            total = db.execute(
                "select "
                + ",".join("coalesce(sum(" + k + "),0)" for k in FIELDS)
                + " from attempts"
            ).fetchone()
            refused = any(
                t + d > cap * reserve for t, d, cap in zip(total, demand, LIMITS)
            )
            row = db.execute(
                "insert into attempts values(NULL,?,?,?,?,?,?,?,?,?,?)",
                (
                    self.phase,
                    "refused" if refused else "reserved",
                    json.dumps(demand),
                    "{}",
                    *((0,) * 6 if refused else demand),
                ),
            ).lastrowid
            db.commit()
        if refused:
            raise Refusal(f"Native resource admission denied at attempt {row}")
        return row

    def finish(self, row, details, selected=None, cpu=None, status="complete"):
        with closing(self.connect()) as db:
            db.execute(
                "update attempts set details=?,status=?,selected=coalesce(?,selected),cpu=coalesce(?,cpu) where id=?",
                (json.dumps(details), status, selected, cpu, row),
            )

    def event(self, status, **details):
        row = self.admit(0, 0, 0, 0, 0, 0)
        self.finish(row, details, status=status)

    def save(self, row, receipt):
        start = time.perf_counter()
        record(self.root / "native" / f"{row:06d}.json", receipt)
        return dict(
            native_receipt=digest(receipt),
            file=f"native/{row:06d}.json",
            persist_seconds=time.perf_counter() - start,
        )

    def file(self, reasoner, program, timeout):
        # Budget arguments are the final three integers of each top-level native request.
        bounds = re.findall(
            r"\(PLN\.(Derive|Query)\s+.*?\s(\d+) (\d+) (\d+)\)", program
        )
        calls = len(bounds)
        steps = sum(int(b[1]) for b in bounds)
        if "(PLN.Derive " in program and not calls:
            raise ValueError("Unknown native program budget")
        reads = (
            program.count("(C20READ ")
            + program.count("(C15ANSWER ")
            + program.count("(C15CONTRARY ")
        )
        row = self.admit(1, calls, 1, steps, reads, timeout + 2)
        host = time.thread_time()
        try:
            r = ORIGINAL(reasoner, program, timeout)
            info = self.save(row, r)
            info.update(
                wall=r["wall_seconds"],
                host_cpu=time.thread_time() - host,
                rss=r["peak_rss_kib"],
                input_bytes=len(program.encode()),
                output_bytes=r["output_bytes"],
                observed_selected=r["stdout"].count("(SELECTED "),
            )
            self.finish(
                row,
                info,
                None if r["incomplete"] else info["observed_selected"],
                r["cpu_seconds"],
                "interrupted" if r["incomplete"] else "complete",
            )
            return r
        except BaseException as e:
            self.finish(row, dict(error=repr(e)), status="failed")
            raise

    @contextmanager
    def files(self):
        def execute(reasoner, program, timeout=10):
            return self.file(reasoner, program, timeout)

        with patch.object(NativeReasoner, "execute_program", execute):
            yield

    def summary(self):
        with closing(self.connect()) as db:
            rows = db.execute(
                "select id,phase,status,requested,details,"
                + ",".join(FIELDS)
                + " from attempts order by id"
            ).fetchall()
        return dict(
            limits=dict(zip(FIELDS, LIMITS)),
            used={
                k: round(sum(r[i + 5] for r in rows), 4) for i, k in enumerate(FIELDS)
            },
            statuses={
                s: sum(r[2] == s for r in rows) for s in sorted({r[2] for r in rows})
            },
            attempts=len(rows),
        )
