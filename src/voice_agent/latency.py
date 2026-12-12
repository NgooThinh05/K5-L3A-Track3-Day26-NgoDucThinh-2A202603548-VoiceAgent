"""Đo độ trễ hội thoại tự động (Bài nâng cao C).

Ghi nhận mốc ``UserStoppedSpeakingFrame`` và ``BotStartedSpeakingFrame`` qua
Pipecat observer, tính latency từng lượt (giây) và lưu vào transcript JSONL.
Phần tổng hợp số liệu (trung bình, p50, p90) thuần Python để CLI chạy offline.
"""

from __future__ import annotations

import glob
import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from .transcript import TranscriptLogger, read_transcript


@dataclass(frozen=True)
class LatencySummary:
    count: int
    mean: float
    p50: float
    p90: float
    minimum: float
    maximum: float


def percentile(sorted_values: list[float], p: float) -> float:
    """Tính phân vị ``p`` (0..100) bằng nội suy tuyến tính trên danh sách đã sắp xếp."""
    if not sorted_values:
        raise ValueError("Danh sách rỗng")
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (p / 100.0) * (len(sorted_values) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return sorted_values[lo]
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (rank - lo)


def summarize_latencies(values: Iterable[float]) -> LatencySummary | None:
    """Tổng hợp danh sách latency (giây). Trả về ``None`` nếu không có mẫu."""
    data = sorted(float(v) for v in values)
    if not data:
        return None
    return LatencySummary(
        count=len(data),
        mean=sum(data) / len(data),
        p50=percentile(data, 50),
        p90=percentile(data, 90),
        minimum=data[0],
        maximum=data[-1],
    )


def resolve_transcript_paths(patterns: Iterable[str | Path]) -> list[Path]:
    """Mở rộng glob (hữu ích trên Windows PowerShell) và giữ thứ tự không trùng lặp."""
    seen: set[Path] = set()
    resolved: list[Path] = []
    for raw in patterns:
        raw_str = str(raw)
        matches = sorted(glob.glob(raw_str))
        candidates = [Path(m) for m in matches] if matches else [Path(raw_str)]
        for path in candidates:
            if path.is_file() and path not in seen:
                seen.add(path)
                resolved.append(path)
    return resolved


def extract_latencies(paths: Iterable[Path]) -> list[float]:
    """Đọc mọi bản ghi ``role == 'latency'`` có trường ``latency_s`` từ các file JSONL."""
    values: list[float] = []
    for path in paths:
        for row in read_transcript(path):
            if row.get("role") == "latency" and isinstance(row.get("latency_s"), (int, float)):
                values.append(float(row["latency_s"]))
    return values


def build_latency_observer(
    transcript: TranscriptLogger,
    *,
    monotonic: Callable[[], float] = time.monotonic,
    wall_clock: Callable[[], float] = time.time,
):
    """Tạo Pipecat ``BaseObserver`` đo latency từ lúc user ngừng nói đến lúc bot bắt đầu nói."""
    from pipecat.frames.frames import (
        BotStartedSpeakingFrame,
        UserStartedSpeakingFrame,
        UserStoppedSpeakingFrame,
    )
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    class TurnLatencyObserver(BaseObserver):
        def __init__(self) -> None:
            super().__init__(observe_every_push=False)
            self._stopped_mono: float | None = None
            self._stopped_wall: float | None = None

        async def on_push_frame(self, data: FramePushed) -> None:
            if not data.first_push:
                return
            frame = data.frame
            if isinstance(frame, UserStartedSpeakingFrame):
                # User bắt đầu nói lại (hoặc chen ngang): xoá mốc cũ để tránh ghép nhầm lượt.
                self._stopped_mono = None
                self._stopped_wall = None
            elif isinstance(frame, UserStoppedSpeakingFrame):
                self._stopped_mono = monotonic()
                self._stopped_wall = wall_clock()
            elif isinstance(frame, BotStartedSpeakingFrame) and self._stopped_mono is not None:
                bot_wall = wall_clock()
                latency_s = round(max(0.0, monotonic() - self._stopped_mono), 3)
                transcript.write(
                    "latency",
                    f"{latency_s:.3f}s",
                    latency_s=latency_s,
                    user_stopped_ts=round(self._stopped_wall or bot_wall, 3),
                    bot_started_ts=round(bot_wall, 3),
                )
                logger.info("Turn latency: {:.3f}s", latency_s)
                self._stopped_mono = None
                self._stopped_wall = None

    return TurnLatencyObserver()
