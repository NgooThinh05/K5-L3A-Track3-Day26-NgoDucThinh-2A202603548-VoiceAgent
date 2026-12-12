"""Unit test cho tính năng đo latency tự động (Bài nâng cao C)."""

from __future__ import annotations

import pytest
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.observers.base_observer import FramePushed
from pipecat.processors.frame_processor import FrameDirection

from voice_agent.cli import main
from voice_agent.latency import (
    build_latency_observer,
    extract_latencies,
    summarize_latencies,
)
from voice_agent.transcript import TranscriptLogger, read_transcript


def _push(frame, *, first_push: bool = True) -> FramePushed:
    return FramePushed(
        source=None,  # type: ignore[arg-type]
        destination=None,  # type: ignore[arg-type]
        frame=frame,
        direction=FrameDirection.DOWNSTREAM,
        timestamp=0,
        first_push=first_push,
    )


async def test_observer_records_turn_latency(tmp_path):
    now = [100.0]
    wall = [1700000000.0]
    transcript = TranscriptLogger("lat1", log_dir=tmp_path)
    observer = build_latency_observer(
        transcript,
        monotonic=lambda: now[0],
        wall_clock=lambda: wall[0],
    )

    # Bot chào đầu phiên (chưa có user nói) -> không ghi latency.
    await observer.on_push_frame(_push(BotStartedSpeakingFrame()))
    assert not transcript.path.exists()

    # Lượt 1: user dừng nói ở 100.0, bot bắt đầu nói ở 101.45 -> 1.450s.
    await observer.on_push_frame(_push(UserStoppedSpeakingFrame()))
    now[0] = 101.45
    wall[0] = 1700000001.45
    await observer.on_push_frame(_push(BotStartedSpeakingFrame()))
    # Frame lặp lại trong cùng lượt bot -> bỏ qua.
    now[0] = 102.0
    await observer.on_push_frame(_push(BotStartedSpeakingFrame()))

    rows = read_transcript(transcript.path)
    assert len(rows) == 1
    assert rows[0]["role"] == "latency"
    assert rows[0]["latency_s"] == pytest.approx(1.45)
    assert rows[0]["user_stopped_ts"] == pytest.approx(1700000000.0)
    assert rows[0]["bot_started_ts"] == pytest.approx(1700000001.45)


async def test_observer_resets_when_user_speaks_again_or_not_first_push(tmp_path):
    now = [10.0]
    transcript = TranscriptLogger("lat2", log_dir=tmp_path)
    observer = build_latency_observer(transcript, monotonic=lambda: now[0], wall_clock=lambda: 1.0)

    await observer.on_push_frame(_push(UserStoppedSpeakingFrame()))
    # User nói tiếp trước khi bot kịp trả lời -> hủy mốc cũ.
    now[0] = 10.5
    await observer.on_push_frame(_push(UserStartedSpeakingFrame()))
    now[0] = 11.5
    await observer.on_push_frame(_push(BotStartedSpeakingFrame()))
    assert not transcript.path.exists()

    # Frame không phải first_push -> bỏ qua.
    await observer.on_push_frame(_push(UserStoppedSpeakingFrame(), first_push=False))
    now[0] = 12.0
    await observer.on_push_frame(_push(BotStartedSpeakingFrame()))
    assert not transcript.path.exists()


def test_summarize_latencies_computes_mean_and_p90():
    summary = summarize_latencies([1.0, 2.0, 1.5, 2.5, 3.0])
    assert summary is not None
    assert summary.count == 5
    assert summary.mean == pytest.approx(2.0)
    assert summary.p50 == pytest.approx(2.0)
    assert summary.p90 == pytest.approx(2.8)
    assert summary.minimum == pytest.approx(1.0)
    assert summary.maximum == pytest.approx(3.0)
    assert summarize_latencies([]) is None


def test_cli_latency_reads_glob_and_prints_stats(tmp_path, capsys):
    t1 = TranscriptLogger("s1", log_dir=tmp_path)
    t1.write("user", "mấy giờ đóng cổng")
    t1.write("latency", "1.200s", latency_s=1.2)
    t1.write("latency", "1.800s", latency_s=1.8)

    t2 = TranscriptLogger("s2", log_dir=tmp_path)
    t2.write("latency", "2.400s", latency_s=2.4)

    assert extract_latencies([t1.path, t2.path]) == [1.2, 1.8, 2.4]
    code = main(["latency", str(tmp_path / "transcript-*.jsonl")])
    out = capsys.readouterr().out
    assert code == 0
    assert "3 lượt đo" in out
    assert "1.800s" in out
    assert "2.280s" in out


def test_cli_latency_fails_when_no_files_or_no_records(tmp_path, capsys):
    assert main(["latency", str(tmp_path / "missing-*.jsonl")]) == 1
    assert "Không tìm thấy" in capsys.readouterr().out

    empty_log = TranscriptLogger("empty", log_dir=tmp_path)
    empty_log.write("user", "xin chào")
    assert main(["latency", str(empty_log.path)]) == 1
    assert "Không có bản ghi latency" in capsys.readouterr().out
