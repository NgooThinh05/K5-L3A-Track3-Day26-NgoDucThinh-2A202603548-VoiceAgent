"""Factory tạo service STT / LLM / TTS / VAD từ AgentConfig.

Muốn thêm provider mới: thêm nhánh trong hàm tương ứng, thêm tên vào
``*_PROVIDERS`` trong config.py, thêm API key vào ``API_KEY_ENV`` và viết test.
Constructor của Pipecat không mở kết nối mạng, nên test được với key giả.
"""

from __future__ import annotations

from typing import Any

from .config import AgentConfig


def _language(code: str):
    from pipecat.transcriptions.language import Language

    return Language(code)


def _drop_empty(**kwargs: Any) -> dict[str, Any]:
    return {k: v for k, v in kwargs.items() if v not in (None, "")}


def build_stt(cfg: AgentConfig):
    model = cfg.model_for("stt")
    if cfg.stt_provider == "openai":
        from pipecat.services.openai.stt import OpenAISTTService

        return OpenAISTTService(
            api_key=cfg.api_key("openai"),
            settings=OpenAISTTService.Settings(
                **_drop_empty(model=model, language=_language(cfg.language))
            ),
        )
    if cfg.stt_provider == "deepgram":
        from pipecat.services.deepgram.stt import DeepgramSTTService

        return DeepgramSTTService(
            api_key=cfg.api_key("deepgram"),
            settings=DeepgramSTTService.Settings(
                **_drop_empty(model=model, language=_language(cfg.language))
            ),
        )
    if cfg.stt_provider == "whisper":
        from pipecat.services.whisper.stt import WhisperSTTService

        whisper_prompt = (
            "Hội thoại tiếng Việt hỏi đáp ký túc xá sinh viên: giờ mở cửa, đóng cổng, "
            "đăng ký phòng, tiền phòng mỗi tháng, tiền đặt cọc, tiền điện nước, nấu ăn, "
            "bếp từ, tiếp khách, về muộn, về khuya, xin nghỉ qua đêm, gửi xe máy, giặt ủi, "
            "Wi-Fi, điều hòa, bóng đèn bị hỏng, mất thẻ từ, chìa khóa, chuyển phòng, y tế, "
            "trả phòng, giá vàng hôm nay, thời tiết Hà Nội, điểm thi học kỳ, học phí."
            if cfg.language == "vi"
            else None
        )
        return WhisperSTTService(
            device="cpu",
            compute_type="int8",
            settings=WhisperSTTService.Settings(
                **_drop_empty(
                    model=model,
                    language=_language(cfg.language),
                    initial_prompt=whisper_prompt,
                )
            ),
        )
    raise ValueError(f"STT provider không hỗ trợ: {cfg.stt_provider}")


def build_llm(cfg: AgentConfig, system_instruction: str):
    common = _drop_empty(
        model=cfg.model_for("llm"),
        system_instruction=system_instruction,
        temperature=cfg.llm_temperature,
        max_tokens=cfg.llm_max_tokens,
    )
    if cfg.llm_provider == "openai":
        from pipecat.services.openai.llm import OpenAILLMService

        return OpenAILLMService(
            **_drop_empty(api_key=cfg.api_key("openai"), base_url=cfg.llm_base_url),
            settings=OpenAILLMService.Settings(**common),
        )
    if cfg.llm_provider == "anthropic":
        from pipecat.services.anthropic.llm import AnthropicLLMService

        return AnthropicLLMService(
            api_key=cfg.api_key("anthropic"),
            settings=AnthropicLLMService.Settings(**common),
        )
    if cfg.llm_provider == "openrouter":
        from pipecat.services.openrouter.llm import OpenRouterLLMService

        return OpenRouterLLMService(
            **_drop_empty(api_key=cfg.api_key("openrouter"), base_url=cfg.llm_base_url),
            settings=OpenRouterLLMService.Settings(**common),
        )
    raise ValueError(f"LLM provider không hỗ trợ: {cfg.llm_provider}")


def build_tts(cfg: AgentConfig):
    model = cfg.model_for("tts")
    if cfg.tts_provider == "openai":
        from pipecat.services.openai.tts import OpenAIRealtimeTTSService

        return OpenAIRealtimeTTSService(
            api_key=cfg.api_key("openai"),
            settings=OpenAIRealtimeTTSService.Settings(
                **_drop_empty(
                    model=model,
                    voice=cfg.tts_voice,
                    language=_language(cfg.language),
                    speed=cfg.tts_speed,
                    instructions=cfg.tts_instructions,
                )
            ),
        )
    if cfg.tts_provider == "cartesia":
        from pipecat.services.cartesia.tts import CartesiaTTSService

        return CartesiaTTSService(
            api_key=cfg.api_key("cartesia"),
            settings=CartesiaTTSService.Settings(
                **_drop_empty(model=model, voice=cfg.tts_voice, language=_language(cfg.language))
            ),
        )
    if cfg.tts_provider == "gtts":
        from .gtts_service import GoogleFreeTTSService

        return GoogleFreeTTSService(language=cfg.language, speed=cfg.tts_speed)
    raise ValueError(f"TTS provider không hỗ trợ: {cfg.tts_provider}")


def build_vad(cfg: AgentConfig):
    from pipecat.audio.vad.silero import SileroVADAnalyzer
    from pipecat.audio.vad.vad_analyzer import VADParams

    return SileroVADAnalyzer(
        params=VADParams(confidence=cfg.vad_confidence, stop_secs=cfg.vad_stop_secs)
    )
