"""同进程交替运行两个版本；保留每次调用耗时（不是整机转录时间）。"""
import argparse
import json
import platform
import runpy
import statistics
import time
import wave
from pathlib import Path

from replay import HERE, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("current_gate", type=Path)
    args = parser.parse_args()
    modules = {"backup1126": HERE / "baseline_gate.py", "refactor/1126": args.current_gate}
    gates = {key: runpy.run_path(str(path))["has_speech"] for key, path in modules.items()}
    results = []
    for name in ("keyboard", "greeting", "typing"):
        with wave.open(str(HERE / "fixtures" / f"{name}.wav"), "rb") as wav:
            data = wav.readframes(wav.getnframes())
            rate = wav.getframerate()
        for gate in gates.values():
            for _ in range(3):
                gate(data, rate)
        timings = {key: [] for key in modules}
        for round_id in range(16):
            order = list(gates) if round_id % 2 == 0 else list(reversed(gates))
            for label in order:
                start = time.perf_counter_ns()
                gates[label](data, rate)
                timings[label].append(time.perf_counter_ns() - start)
        results.append(dict(recording=name, pcm_sha256=digest(data), samples=len(data)//2,
                            sample_rate=rate, ns=timings,
                            median_ms={k: statistics.median(ns)/1e6 for k, ns in timings.items()}))
    print(json.dumps(dict(python=platform.python_version(), system=platform.system(),
                          os_release=platform.release(), machine=platform.machine(), warmup=3, rounds=16,
                          module_sha256={k:digest(v.read_bytes()) for k,v in modules.items()},
                          runner_sha256=digest(Path(__file__).read_bytes()), results=results), indent=2))


if __name__ == "__main__":
    main()
