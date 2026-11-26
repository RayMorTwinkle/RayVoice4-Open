"""不依赖 ASR 模型的 PCM 语音活动能量判断。"""
from __future__ import annotations

import math
import struct

SPEECH_MIN_RMS = 180
SPEECH_MIN_MS = 200
FRAME_MS = 30


def has_speech(pcm: bytes, sample_rate: int) -> bool:
    """判断 s16le 单声道 PCM 是否累计有至少 200ms 的高能量帧。

    最后一帧按实际样本数计时，末尾不完整的单个字节忽略。
    阈值是初值，极轻的耳语可能被过滤。
    """
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    frame_samples = max(1, sample_rate * FRAME_MS // 1000)
    frames = []
    for offset in range(0, len(pcm) - len(pcm) % 2, frame_samples * 2):
        frame = pcm[offset:offset + frame_samples * 2]
        frame = frame[:len(frame) - len(frame) % 2]
        count = len(frame) // 2
        energy = sum(sample * sample for (sample,) in struct.iter_unpack("<h", frame))
        frames.append((math.sqrt(energy / count), count))
    if not frames:
        return False

    levels = sorted(rms for rms, _ in frames)
    # 第 20 百分位采用相邻顺序统计量之间的线性插值。
    position = (len(levels) - 1) * 0.2
    lower = int(position)
    upper = min(lower + 1, len(levels) - 1)
    noise_floor = levels[lower] + (levels[upper] - levels[lower]) * (position - lower)
    threshold = max(noise_floor * 3, SPEECH_MIN_RMS)
    speech_samples = sum(count for rms, count in frames if rms > threshold)
    return speech_samples * 1000 >= sample_rate * SPEECH_MIN_MS
