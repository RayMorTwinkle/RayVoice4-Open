"""Replay a gate module on raw PCM. Requires only the Python standard library."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import platform
import random
import struct
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
RATES = (8000, 16000, 24000, 44100, 48000)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pack(samples):
    return struct.pack(f"<{len(samples)}h", *samples)


def corpus():
    # Public recordings are kept whole, including the original leading/trailing silence.
    for name, expected in (("keyboard", False), ("greeting", True)):
        with wave.open(str(HERE / "fixtures" / f"{name}.wav"), "rb") as wav:
            assert (wav.getsampwidth(), wav.getnchannels()) == (2, 1)
            yield name, "recorded", wav.getframerate(), wav.readframes(wav.getnframes()), expected
    held_out = [("typing.wav", False), *((f"digits/{i}_jackson_0.wav", True) for i in range(10))]
    for filename, expected in held_out:
        with wave.open(str(HERE / "fixtures" / filename), "rb") as wav:
            assert (wav.getsampwidth(), wav.getnchannels()) == (2, 1)
            yield Path(filename).stem, "holdout", wav.getframerate(), wav.readframes(wav.getnframes()), expected
    for rate in RATES:
        for shift_ms in (0, 13, 29):
            for width_ms in (1, 3):
                samples = [0] * rate
                for onset_ms in range(90 + shift_ms, 900, 90):
                    start = rate * onset_ms // 1000
                    width = rate * width_ms // 1000
                    # A decaying alternating impact bracketed by actual digital silence.
                    for idx in range(width):
                        samples[start + idx] = round((-1) ** idx * 22000 * (1 - idx / width))
                yield f"impacts-{shift_ms}-{width_ms}", "sparse_impacts", rate, pack(samples), False
        yield "digital-silence", "controls", rate, bytes(2 * rate), False
        rng = random.Random(1126)
        yield "low-noise", "controls", rate, pack([rng.randrange(-90, 91) for _ in range(rate)]), False
        yield "stationary-noise", "controls", rate, pack([600, -600] * (rate // 2)), False
        for ms, expected in ((120, False), (420, True)):
            samples = [0] * rate
            start = rate // 4
            for idx in range(ms * rate // 1000):
                samples[start + idx] = round(4500 * math.sin(2 * math.pi * 280 * idx / rate))
            yield f"tone-{ms}ms", "controls", rate, pack(samples), expected
        # The last partial frame may determine the result by a single PCM sample.
        minimum = rate // 5
        for count, expected in ((minimum - 1, False), (minimum, True)):
            quiet = bytes((rate * 30 // 1000) * 24 * 2)
            yield f"tail-{count}", "controls", rate, quiet + pack([1250] * count) + b"\xaa", expected
        samples = [0] * rate
        for onset in (150, 480):
            start = onset * rate // 1000
            for idx in range(rate * 140 // 1000):
                samples[start + idx] = 2000
        yield "separated-syllables", "controls", rate, pack(samples), True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", type=Path, help="Python module exporting has_speech(pcm, sample_rate)")
    parser.add_argument("--label", required=True)
    parser.add_argument("--check", action="store_true", help="exit nonzero for any mislabeled decision")
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("evaluated_gate", args.module)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = []
    groups = {}
    for name, group, rate, pcm, expected in corpus():
        actual = module.has_speech(pcm, rate)
        rows.append(dict(case=name, group=group, rate=rate, pcm_sha256=digest(pcm),
                         samples=len(pcm) // 2, expected=expected, actual=actual))
        counts = groups.setdefault(group, dict(total=0, correct=0, false_positive=0, false_negative=0))
        counts["total"] += 1
        counts["correct"] += int(expected == actual)
        counts["false_positive"] += int(actual and not expected)
        counts["false_negative"] += int(expected and not actual)
    print(json.dumps(dict(label=args.label, python=platform.python_version(), platform=platform.system(),
                          arch=platform.machine(), module_sha256=digest(args.module.read_bytes()),
                          runner_sha256=digest(Path(__file__).read_bytes()), groups=groups, cases=rows),
                     ensure_ascii=False, indent=2))
    return int(args.check and any(row["actual"] != row["expected"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
