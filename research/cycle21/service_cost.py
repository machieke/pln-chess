"""Time the separate native and cached request paths on the same registered fixture."""

import time
from research.cycle19.records import record
from research.cycle20.observations import fixture, build, models
from research.cycle20.demonstrations import corrected
from .owner import Owner


def run(out, meter):
    values = []

    def measure(label, fn):
        t = time.perf_counter()
        cpu = time.thread_time()
        result = fn()
        values.append(
            dict(
                mode=label,
                wall=time.perf_counter() - t,
                host_cpu=time.thread_time() - cpu,
            )
        )
        return result

    for rep in range(7):
        s, rays = fixture()
        model = models()["D-AB"]
        with Owner(meter) as owner:
            w = measure("construct", lambda: build(s, rays, model))
            t = measure("cold_load", lambda: owner.replace({"fixture": w}))["fixture"]
            rows, hit = measure("resident_read", lambda: owner.read(t, w.queries))
            assert not hit
            assert measure("cache_hit", lambda: owner.read(t, w.queries)) == (
                rows,
                True,
            )
            replay = measure(
                "serialized_restore", lambda: owner.historic(t.snapshot, w.queries)
            )
            assert [r["answer"] for r in rows] == [
                r["answer"] for r in replay["readouts"]
            ]
            measure(
                "correction_rebuild",
                lambda: owner.replace(
                    {"fixture": build(corrected(s, "occupied"), rays, model)}
                ),
            )
        for v in values[-6:]:
            v["rep"] = rep
    return record(out / "samples.json", values)
