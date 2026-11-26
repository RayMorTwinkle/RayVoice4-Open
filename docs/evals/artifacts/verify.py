"""离线重放两个版本，逐条对齐输入哈希、标签、决定和分组计数。"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("current_gate", type=Path)
    args = parser.parse_args()
    expected_inputs = None
    for name, gate in (("before", HERE / "baseline_gate.py"), ("after", args.current_gate)):
        saved = json.loads((HERE / f"{name}.json").read_text())
        fresh = json.loads(subprocess.check_output(
            [sys.executable, str(HERE / "replay.py"), str(gate), "--label", saved["label"]]
        ))
        for key in ("runner_sha256", "module_sha256", "cases", "groups"):
            if fresh[key] != saved[key]:
                raise SystemExit(f"{name}: 与归档的 {key} 不符")
        inputs = [{k: v for k, v in row.items() if k != "actual"} for row in fresh["cases"]]
        if expected_inputs is not None and inputs != expected_inputs:
            raise SystemExit("前后输入、分组或标签不一致")
        expected_inputs = inputs
        print(f"{name}: {len(inputs)} 条结果与归档一致")


if __name__ == "__main__":
    main()
