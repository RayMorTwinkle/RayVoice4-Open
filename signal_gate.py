"""用短窗能量与持续时间判断单声道 PCM 是否有语音活动迹象。"""
from __future__ import annotations

import math
import struct
import sys

SPEECH_MIN_RMS = 180
SPEECH_MIN_MS = 200
FRAME_MS = 30
ACTIVITY_BLOCK_MS = 5
MIN_CONTINUOUS_MS = 100


def _energy(pcm: memoryview) -> int:
    # 3.12+ 的整数点积保留精度。大端机器与旧版 Python 均显式解码 s16le。
    if sys.byteorder == "little" and hasattr(math, "sumprod"):
        samples = pcm.cast("h")
        return math.sumprod(samples, samples)
    return sum(value * value for (value,) in struct.iter_unpack("<h", pcm))


def _levels(pcm: memoryview, frame_samples: int):
    """30 ms 粗窗估计底噪，窗内细分只负责计时。每个完整样本只读取一次。"""
    floor_levels = []
    blocks = []
    sample_count = len(pcm) // 2
    subdivisions = FRAME_MS // ACTIVITY_BLOCK_MS
    for start in range(0, sample_count, frame_samples):
        stop = min(sample_count, start + frame_samples)
        frame_energy = 0
        begin = start
        for part in range(1, subdivisions + 1):
            end = min(stop, start + frame_samples * part // subdivisions)
            if end > begin:
                chunk = pcm[begin * 2:end * 2]
                energy = _energy(chunk)
                blocks.append((energy, end - begin))
                frame_energy += energy
                begin = end
            if end == stop:
                break
        floor_levels.append(math.sqrt(frame_energy / (stop - start)))
    return floor_levels, blocks


def _threshold(levels: list[float]) -> float:
    levels.sort()
    position = (len(levels) - 1) * 0.2
    lower = int(position)
    upper = min(lower + 1, len(levels) - 1)
    floor = levels[lower] + (levels[upper] - levels[lower]) * (position - lower)
    return max(SPEECH_MIN_RMS, floor * 3)


def has_speech(pcm: bytes, sample_rate: int) -> bool:
    """累计至少 200 ms 高能量，且至少一段连续达到 100 ms。

    输入为 s16le，小于一个样本的尾字节忽略。短促、轻声或缺少能量
    对比的语句可能漏检；强持续噪声也可能通过。该判断不识别内容。
    """
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    min_total = (sample_rate * SPEECH_MIN_MS + 999) // 1000
    if len(pcm) // 2 < min_total:
        return False
    frame_samples = max(1, sample_rate * FRAME_MS // 1000)
    levels, blocks = _levels(memoryview(pcm), frame_samples)
    threshold_squared = _threshold(levels) ** 2
    min_run = (sample_rate * MIN_CONTINUOUS_MS + 999) // 1000
    total = run = longest = 0
    for energy, samples in blocks:
        if energy > threshold_squared * samples:
            total += samples
            run += samples
            longest = max(longest, run)
            if total >= min_total and longest >= min_run:
                return True
        else:
            run = 0
    return False
