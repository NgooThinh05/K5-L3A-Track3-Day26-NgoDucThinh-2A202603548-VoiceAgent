"""Google Translate TTS miễn phí cho Pipecat (không cần API key, không phụ thuộc gói ngoài).

Dùng ``httpx.AsyncClient`` (keep-alive) gọi endpoint TTS tiếng Việt (``tl=vi``)
và giải mã MP3 sang PCM 16-bit mono 24 kHz bằng ``av`` (PyAV có sẵn trong Pipecat).
Tự động tách câu dài (> 180 ký tự) để không vượt giới hạn độ dài mỗi request.
"""

from __future__ import annotations

import asyncio
import io
import re
from collections.abc import AsyncGenerator, AsyncIterator

import httpx
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService
from pipecat.utils.tracing.service_decorators import traced_tts

GTTS_ENDPOINT = "https://translate.google.com/translate_tts"
PCM_SAMPLE_RATE = 24000
PCM_CHUNK_BYTES = 4800  # ~100 ms ở 24 kHz, 16-bit mono
MAX_CHUNK_CHARS = 180


def split_text_chunks(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Tách văn bản dài thành các đoạn <= ``max_chars`` theo dấu câu/khoảng trắng."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    chunks: list[str] = []
    remaining = cleaned
    while len(remaining) > max_chars:
        window = remaining[:max_chars]
        cut = max(window.rfind(". "), window.rfind("! "), window.rfind("? "), window.rfind(", "))
        if cut >= max_chars // 3:
            cut += 1
        else:
            cut = window.rfind(" ")
        if cut <= 0:
            cut = max_chars
        chunks.append(remaining[:cut].strip())
        remaining = remaining[cut:].strip()
    if remaining:
        chunks.append(remaining)
    return chunks


def decode_mp3_to_pcm(mp3_bytes: bytes, sample_rate: int = PCM_SAMPLE_RATE) -> bytes:
    """Giải mã MP3 sang PCM 16-bit signed mono (little-endian) bằng PyAV."""
    if not mp3_bytes:
        return b""
    import av

    resampler = av.AudioResampler(format="s16", layout="mono", rate=sample_rate)
    pcm = bytearray()
    with av.open(io.BytesIO(mp3_bytes), format="mp3") as container:
        for frame in container.decode(audio=0):
            for resampled in resampler.resample(frame):
                pcm.extend(resampled.to_ndarray().tobytes())
        for resampled in resampler.resample(None):
            pcm.extend(resampled.to_ndarray().tobytes())
    return bytes(pcm)


class GoogleFreeTTSService(TTSService):
    """Pipecat TTSService miễn phí qua Google Translate TTS (không cần API key)."""

    Settings = TTSSettings
    _settings: TTSSettings

    def __init__(
        self,
        *,
        language: str = "vi",
        speed: float = 1.0,
        sample_rate: int = PCM_SAMPLE_RATE,
        **kwargs,
    ) -> None:
        settings = TTSSettings(model="gtts", voice=language, language=None)
        super().__init__(
            push_start_frame=True,
            push_stop_frames=True,
            sample_rate=sample_rate,
            settings=settings,
            **kwargs,
        )
        self._lang = (language or "vi").strip()
        self._ttsspeed = "0.24" if speed < 0.75 else "1"
        self._pcm_sample_rate = sample_rate
        self._client: httpx.AsyncClient | None = None

    def can_generate_metrics(self) -> bool:
        return True

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=15.0,
            )
        return self._client

    async def stop(self, frame) -> None:
        await super().stop(frame)
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()

    async def _fetch_mp3(self, text: str) -> bytes:
        client = self._get_client()
        resp = await client.get(
            GTTS_ENDPOINT,
            params={
                "ie": "UTF-8",
                "client": "tw-ob",
                "tl": self._lang,
                "ttsspeed": self._ttsspeed,
                "q": text,
            },
        )
        resp.raise_for_status()
        return resp.content

    @traced_tts
    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        parts = split_text_chunks(text)
        if not parts:
            return
        try:
            await self.start_ttfb_metrics()
            await self.start_tts_usage_metrics(text)

            async def _pcm_stream() -> AsyncIterator[bytes]:
                for part in parts:
                    mp3_bytes = await self._fetch_mp3(part)
                    pcm_bytes = await asyncio.to_thread(
                        decode_mp3_to_pcm, mp3_bytes, self._pcm_sample_rate
                    )
                    for offset in range(0, len(pcm_bytes), PCM_CHUNK_BYTES):
                        yield pcm_bytes[offset : offset + PCM_CHUNK_BYTES]

            async for frame in self._stream_audio_frames_from_iterator(
                _pcm_stream(),
                in_sample_rate=self._pcm_sample_rate,
                context_id=context_id,
            ):
                await self.stop_ttfb_metrics()
                yield frame
        except Exception as exc:
            logger.error("GoogleFreeTTSService lỗi: {}", exc)
            yield ErrorFrame(error=f"GoogleFreeTTS lỗi: {exc}")
        finally:
            await self.stop_ttfb_metrics()
