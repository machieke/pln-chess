"""Meter the existing PeTTa frame and file interfaces without changing their programs."""

import os
from pathlib import Path
import re
import time
from research.cycle15.native_reasoner import NativeReasoner
from research.cycle20.resident import Session


class FileRunner(NativeReasoner):
    def __init__(self, meter):
        super().__init__()
        self.meter = meter

    def execute_program(self, program, timeout=10):
        return self.meter.file(self, program, timeout)


def usage(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    rss = re.search(r"VmHWM:\s+(\d+)", Path(f"/proc/{pid}/status").read_text())
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK"), int(rss[1])


class Resident(Session):
    def __init__(self, ledger):
        super().__init__()
        self.ledger = ledger

    def __enter__(self):
        row = self.ledger.admit(1, 0, 1, 0, 0, 17)
        try:
            t = time.perf_counter()
            super().__enter__()
            cpu, rss = usage(self.proc.pid)
            self.start_cost = dict(cpu=cpu, rss=rss, wall=time.perf_counter() - t)
            self.ledger.finish(
                row,
                dict(
                    pid=self.proc.pid,
                    rss=rss,
                    wall=self.start_cost["wall"],
                    shutdown_allowance_seconds=1,
                ),
                0,
                cpu + 1,
            )
            return self
        except BaseException as e:
            self.ledger.finish(row, dict(error=repr(e)), status="failed")
            raise

    def _until(self, end, timeout):
        if end.startswith(b"C20DONE") and hasattr(self, "dispatched"):
            self.dispatched()
        return super()._until(end, timeout)

    def _request(self, program, timeout):
        derive = re.findall(r"\(PLN\.Derive .*? 1 (\d+) \d+ \d+\)", program)
        row = self.ledger.admit(
            0,
            len(derive),
            1,
            sum(map(int, derive)),
            program.count("(C20READ "),
            timeout + 1,
        )
        host = time.thread_time()
        pid = self.proc.pid
        sequence = len(self.frames) + 1
        cpu, _ = usage(pid)
        try:
            r = super()._request(program, timeout)
            after, rss = usage(self.proc.pid)
            info = self.ledger.save(row, r)
            info.update(
                wall=r["wall_seconds"],
                rss=rss,
                host_cpu=time.thread_time() - host,
                input_bytes=r["input_bytes"],
                output_bytes=r["output_bytes"],
                pid=r["pid"],
                sequence=r["sequence"],
            )
            self.ledger.finish(row, info, r["stdout"].count("(SELECTED "), after - cpu)
            self.last_cost = dict(**info, cpu=after - cpu)
            return r
        except BaseException as e:
            failed = dict(
                program=program,
                pid=pid,
                sequence=sequence,
                incomplete=True,
                error=repr(e),
                observed_output=None,
                selected_count=None,
                runtime=self.runtime.manifest,
            )
            info = self.ledger.save(row, failed)
            self.last_failure = info["native_receipt"]
            self.ledger.finish(
                row,
                dict(
                    **info,
                    pid=pid,
                    sequence=sequence,
                    error=repr(e),
                    program_bytes=len(program.encode()),
                    host_cpu=time.thread_time() - host,
                ),
                status="interrupted",
            )
            raise


class SerializedFrame:
    """Use a fresh PeTTa process with the verified library already loaded."""

    def __init__(self, meter):
        from pln_chess.pln import Runtime

        self.runtime = Runtime()
        self.meter = meter

    def execute_program(self, program, timeout=30):
        prefix = f'!(import! &self "{self.runtime.library}")\n'
        if not program.startswith(prefix):
            raise ValueError("Unexpected serialized program library")
        with Resident(self.meter) as live:
            return live._request(program[len(prefix) :], timeout)
