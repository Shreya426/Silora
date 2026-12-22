"""Run from services/api with python -m tests.evaluate_privacy or PYTHONPATH=."""

import ctypes
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from time import perf_counter

from app.services.governance.detection import Detector

# Label, expected exact span, entity. Empty entities are negative controls.
CASES = [
    ("Employee: ", "Mira Example", "PERSON"),
    ("Signed by ", "Tavi Sample", "PERSON"),
    ("Phone: ", "6000000000", "PHONE"),
    ("Mobile ", "+91 70000 00000", "PHONE"),
    ("Email: ", "test@example.invalid", "EMAIL"),
    ("Home address: ", "7 Synthetic Lane", "RESIDENTIAL_ADDRESS"),
    ("PAN: ", "ZZZPZ0000Z", "PAN"),
    ("Aadhaar: ", "2345 0000 0000", "AADHAAR"),
    ("Aadhaar: ", "XXXX XXXX 0000", "AADHAAR"),
    ("GSTIN: ", "99ZZZPZ0000Z1Z0", "GSTIN"),
    ("IFSC: ", "TEST0000001", "IFSC"),
    ("A/C: ", "000000000001", "ACCOUNT"),
    ("UPI: ", "sample@upi", "UPI"),
    ("Payment: ", "example@unsupported", "UPI"),
    ("Business name: ", "Example Trading Ltd", ""),
    ("PO: ", "6000000001", ""),
    ("Reference: ", "ALPHA", ""),
]


def peak() -> int:
    if not hasattr(ctypes, "windll"):
        return 0
    counters = (ctypes.c_size_t * 10)()
    ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(-1), ctypes.byref(counters), ctypes.sizeof(counters)
    )
    return counters[1]


def evaluate() -> None:
    print("before_model", peak())
    detector = Detector()
    print("after_model", peak())
    lock = Lock()

    def measure(_: int) -> tuple[Counter[str], Counter[str], Counter[str]]:
        tp: Counter[str] = Counter()
        fp: Counter[str] = Counter()
        fn: Counter[str] = Counter()
        with lock:
            for prefix, value, kind in CASES:
                expected = {(kind, len(prefix), len(prefix + value))} if kind else set()
                actual = {
                    (hit.entity, hit.start, hit.end) for hit in detector.detect(prefix + value)
                }
                for counts, items in (
                    (tp, expected & actual),
                    (fp, actual - expected),
                    (fn, expected - actual),
                ):
                    counts.update(x[0] for x in items)
        return tp, fp, fn

    start = perf_counter()
    with ThreadPoolExecutor(4) as pool:
        runs = list(pool.map(measure, range(8)))
    assert all(result == runs[0] for result in runs)
    print("four_lanes", peak(), "seconds", perf_counter() - start)
    tp, fp, fn = runs[0]
    for key in sorted(tp.keys() | fp.keys() | fn.keys()):
        print(key, tp[key], fp[key], fn[key])
    print(
        "precision",
        tp.total() / (tp.total() + fp.total()),
        "recall",
        tp.total() / (tp.total() + fn.total()),
    )


if __name__ == "__main__":
    evaluate()
