# Voice Agent Architecture Record — Trợ lý Ký túc xá Sinh viên

Tài liệu mô tả kiến trúc, cơ chế grounding, thí nghiệm tuning và khả năng tái lập cho voice agent hỏi đáp. `voice-agent submission-check` chỉ báo đạt khi toàn bộ mục `TODO` (số liệu đo thực tế ở CP4/CP5) đã được điền từ lần chạy thật.

## 1. System overview

- **Domain:** Trợ lý hỏi đáp nội quy, chi phí và dịch vụ **Ký túc xá Sinh viên** ([`knowledge/faq.md`](knowledge/faq.md), 18 mục).
- **Người dùng mục tiêu:** Sinh viên nội trú hoặc tân sinh viên cần tra cứu nhanh bằng giọng nói trên trình duyệt (laptop/điện thoại).
- **Phạm vi trả lời:** Giờ đóng mở cổng, đăng ký ở, tiền phòng, tiền đặt cọc, điện nước, quy định nấu ăn, tiếp khách, về muộn, xin nghỉ qua đêm, gửi xe, giặt ủi, Wi-Fi, báo sửa thiết bị, mất thẻ/chìa khóa, giờ giữ trật tự, chuyển phòng, hỗ trợ y tế ban đêm, thủ tục trả phòng.
- **Ngoài phạm vi:** Học phí, điểm thi, đăng ký môn học tín chỉ, thời tiết, giá vàng… → từ chối lịch sự và gợi ý liên hệ Phòng Đào tạo (với câu hỏi học vụ) hoặc hỏi chủ đề nội trú khác.

```mermaid
flowchart LR
    U(["🧑 Sinh viên"]) -->|giọng nói| T1["WebRTC<br/>localhost:7860/client"]
    T1 --> VAD["Silero VAD<br/>stop_secs / confidence"]
    VAD --> STT["Faster-Whisper STT (local)<br/>small · vi"]
    STT --> LLM["OpenRouter LLM<br/>openai/gpt-6-luna"]
    LLM <-->|search_knowledge| KB[("📚 knowledge/faq.md<br/>18 mục")]
    LLM --> TTS["Google Free TTS (gtts)<br/>vi · 24kHz PCM"]
    TTS --> T2["WebRTC"] -->|giọng nói| U
    LLM -.-> LOG[("📝 logs/transcript-*.jsonl")]
    OBS["⏱️ TurnLatencyObserver<br/>(Nâng cao C)"] -.->|"latency_s"| LOG

    classDef io fill:#e3f2fd,stroke:#1e88e5,color:#0d47a1
    classDef ai fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef data fill:#fff8e1,stroke:#f9a825,color:#5d4037
    class T1,T2 io
    class VAD,STT,LLM,TTS,OBS ai
    class KB,LOG data
```

**Tính năng nâng cao đã cài đặt (Bài nâng cao C — Đo latency tự động):**
- Thêm [`TurnLatencyObserver`](src/voice_agent/latency.py) kế thừa `pipecat.observers.base_observer.BaseObserver` (`observe_every_push=False`), gắn vào `PipelineWorker` trong [`bot.py`](src/voice_agent/bot.py).
- Tự động ghi nhận mốc `UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame` cho từng lượt hội thoại, tính `latency_s` và ghi trực tiếp vào `logs/transcript-*.jsonl` (bỏ qua lời chào đầu phiên và tự reset khi người dùng ngắt lời / nói tiếp).
- Thêm lệnh CLI `voice-agent latency logs/transcript-*.jsonl` tính `mean`, `p50`, `p90`, `min`, `max` tự động từ các file transcript thật, kèm 5 unit test trong [`tests/test_latency.py`](tests/test_latency.py).

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Faster-Whisper local (`STT_PROVIDER=whisper`, `small`) | `AGENT_LANGUAGE=vi`, `device=cpu`, `compute_type=int8`, `initial_prompt` tiếng Việt | Chạy local miễn phí, không cần API key; chính xác hơn `base` rõ rệt cho tiếng Việt (6/6 ngay lần đầu vs phải hỏi lại ở `base`) |
| LLM | OpenRouter `openai/gpt-6-luna` | `LLM_PROVIDER=openrouter`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150` | Gọi qua `OpenRouterLLMService`, temperature thấp bám sát tài liệu, giới hạn 150 token giúp câu đọc ngắn gọn |
| TTS | Google Translate TTS miễn phí (`TTS_PROVIDER=gtts`) | `AGENT_LANGUAGE=vi`, `TTS_SPEED=1.0`, keep-alive `httpx` + giải mã PyAV 24 kHz | Miễn phí, không cần API key, TTFB ~0.2s sau khi giữ kết nối, đọc tiếng Việt rõ ràng |
| VAD / turn-taking | Silero VAD | `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | Chạy local bằng ONNX, hỗ trợ barge-in; `0.8s` triệt tiêu lỗi cắt lời ở baseline `0.2s` với latency ổn định nhất |
| Knowledge base | 18 mục nội quy & dịch vụ KTX (`knowledge/faq.md`) | `KB_TOP_K=2`, `KB_MIN_SCORE=0.2` | Tìm kiếm từ khóa có IDF + bỏ dấu tiếng Việt, đạt 100% (22/22) trên `eval/questions.json`; top-2 đủ ngữ cảnh và giảm độ dài prompt |

## 3. Grounding và an toàn

```mermaid
flowchart TD
    Q["Câu hỏi từ STT"] --> C{"Chào hỏi /<br/>cảm ơn?"}
    C -->|Có| R1["Trả lời tự nhiên<br/>không gọi tool"]
    C -->|Không| S["Gọi search_knowledge(query)"]
    S --> F{"found == true?"}
    F -->|Có| R2["Trả lời ≤ 3 câu ngắn<br/>chỉ từ kết quả tool, không markdown"]
    F -->|Không| R3["Từ chối lịch sự theo mẫu<br/>+ gợi ý chủ đề KTX / Phòng Đào tạo"]

    classDef ok fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    classDef no fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef gate fill:#fff3e0,stroke:#fb8c00,color:#e65100
    class R1,R2 ok
    class R3 no
    class C,F gate
```

- **System prompt ([`prompts.py`](src/voice_agent/prompts.py)):** Bắt buộc trả lời bằng tiếng Việt, không dùng markdown/emoji/gạch đầu dòng, tối đa 3 câu ngắn phù hợp đọc thành giọng nói.
- **Cơ chế gọi tool ([`tools.py`](src/voice_agent/tools.py)):** Với mọi câu hỏi kiến thức, LLM bắt buộc gọi `search_knowledge(query)` trước khi trả lời và chỉ dùng thông tin trong `results`.
- **Xử lý ngoài phạm vi (`found=false`):** Khi không có mục nào đạt ngưỡng `KB_MIN_SCORE=0.2`, tool trả `{"found": false, "results": []}`; LLM nói câu từ chối chuẩn *"Xin lỗi, mình chưa có thông tin này trong tài liệu."* và theo `AGENT_PERSONA` sẽ gợi ý liên hệ Phòng Đào tạo (nếu hỏi học phí/điểm thi/đăng ký môn học) hoặc hỏi chủ đề ký túc xá khác.
- **An toàn log & bí mật:** `TranscriptLogger` chỉ ghi văn bản lượt nói (`user`/`assistant`) và số đo độ trễ (`latency`) ra `logs/transcript-*.jsonl`; tuyệt đối không ghi audio, không ghi API key; `.env` và `logs/*` đều nằm trong `.gitignore` và được kiểm tra tự động trong [`tests/test_release_safety.py`](tests/test_release_safety.py).

## 4. Thí nghiệm tuning

Đo latency bằng [`TurnLatencyObserver`](src/voice_agent/latency.py) + lệnh `voice-agent latency logs/transcript-<session>.jsonl` (từ lúc ngừng nói đến lúc nghe tiếng đầu tiên của bot). Mỗi cấu hình chạy **cùng 6 câu hỏi** (ví dụ: giờ đóng cổng, tiền phòng, nấu ăn, về khuya, báo sửa điều hòa, giá vàng).

| # | Thay đổi so với baseline | Latency TB / p90 (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline (`VAD_STOP_SECS=0.2`, `LLM_MAX_TOKENS=300`, `KB_TOP_K=3`, `whisper:small` chưa có `initial_prompt`, phiên `1a1cc23e`) | 2.517 / 3.281 | 1 | 5/6 | Câu tiền phòng bị VAD 0.2s cắt thành "Tạm." khiến bot tưởng chào tạm biệt; STT nghe nhầm "giá vàng" thành "Giá y" |
| 1 | `VAD_STOP_SECS=0.6` + thêm `initial_prompt` tiếng Việt cho Whisper (phiên `9a142454`) | 3.966 / 5.094 | 0 | 6/6 | Hết cắt lời, STT nhận rõ "ký túc xá"/"nấu ăn", từ chối đúng câu "giá vàng"; chậm hơn baseline do VAD + `initial_prompt` |
| 2 | `VAD_STOP_SECS=0.8` + `initial_prompt` (`whisper:small`, phiên `da45479c`) | 2.646 / 2.985 | 0 | 6/6 | Ổn định nhất trong 3 mức VAD (min 2.391s, max 3.172s), nhận chuẩn cả "giá vàng hôm nay bao nhiêu một cây?", 0 cắt lời |
| 3 | `#2` + `STT_MODEL=base`, `LLM_MAX_TOKENS=150`, `LLM_TEMPERATURE=0.2`, `KB_TOP_K=2` (phiên `351ccc39`) | 4.071 / 7.044 *(p50: 2.594)* | 0 | 5/6 *(lần đầu)* | `whisper:base` nghe sai câu tiền phòng thành "Biên phòng, cổ tức xá ba..." nên phải hỏi lại; lượt 1 bị spike mạng 12.359s (6 lượt còn lại TB 2.690s) |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#7e57c2"}}}}%%
xychart-beta
    title "So sánh Latency trung bình theo cấu hình CP4 (giây)"
    x-axis ["#0 VAD 0.2", "#1 VAD 0.6", "#2 VAD 0.8", "#3 base+150tok"]
    y-axis "giây" 0 --> 4.5
    bar [2.517, 3.966, 2.646, 4.071]
```

**Kết luận cấu hình chốt và trade-off:** Chốt **cấu hình kết hợp từ `#2` (`STT_MODEL=small`, `VAD_STOP_SECS=0.8`, có `initial_prompt` tiếng Việt) cùng tham số LLM gọn của `#3` (`LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150`, `KB_TOP_K=2`)**.
- Tăng `VAD_STOP_SECS` từ `0.2s` lên `0.8s` đánh đổi một chút thời gian chờ im lặng nhưng loại bỏ hoàn toàn lỗi cắt lời (giảm từ 1 xuống 0) và giữ độ trễ ổn định (`mean 2.646s`, `p90 2.985s`).
- Giữ `whisper:small` thay vì `base` vì trên CPU `base` không giảm được p50 đáng kể (`2.594s` vs `2.562s` do nút cổ chai chính nằm ở LLM OpenRouter + TTS) nhưng làm giảm chất lượng nhận dạng tiếng Việt (phải hỏi lại câu tiền phòng).
- Bổ sung `initial_prompt` tiếng Việt cho Whisper nâng độ chính xác 6 câu tuning từ `5/6` lên `6/6` (nhận đúng cả câu ngoài phạm vi *"giá vàng"*).

**Số liệu Nâng cao C (so sánh trước/sau):**
- **Trước khi cài `TurnLatencyObserver`:** phải bấm giờ thủ công hoặc tự cộng TTFB từng thành phần trong log terminal, dễ sai lệch ±0.3–0.5s và không có p90 tự động.
- **Sau khi cài `TurnLatencyObserver` + `voice-agent latency`:** đo tự động xuống miligiây vào JSONL cho cả 4 phiên CP4 (`1a1cc23e`: mean `2.517s` / p90 `3.281s`; `9a142454`: mean `3.966s` / p90 `5.094s`; `da45479c`: mean `2.646s` / p90 `2.985s`; `351ccc39`: mean `4.071s` / p90 `7.044s`, p50 `2.594s`) và phiên đánh giá CP5 (`da45479c` + `cdbfe9f2`, 28 lượt: mean `2.948s` / p50 `2.836s` / p90 `3.617s`).

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | `search_knowledge` trả `found=false`; bot từ chối lịch sự và gợi ý chủ đề KTX / Phòng Đào tạo | ✅ Offline: 4/4 trong `voice-agent eval`; Giọng nói: 4/4 câu ngoài phạm vi trong CP5 (`da45479c` + `cdbfe9f2`) |
| STT nghe sai / câu mơ hồ | Bot hỏi lại một câu ngắn để làm rõ (quy tắc 6 trong `prompts.py`) | ✅ Đã kiểm tra thực tế ở `64f220ae`, `351ccc39` và `cdbfe9f2` ("phê kép EFA" → bot hỏi lại rõ ràng tên ứng dụng/Wi-Fi) |
| Người dùng ngắt lời (barge-in) | Với `ALLOW_INTERRUPTIONS=true`, bot dừng phát âm thanh ngay và lắng nghe câu mới; `TurnLatencyObserver` reset mốc cũ | ✅ Đã kiểm tra thực tế ở `cdbfe9f2` (dòng 60 ghi `"interrupted": true` khi chen ngang hỏi tiền đặt cọc → bot dừng câu thủ tục và trả lời đúng tiền cọc 500 nghìn sau `2.672s`) |
| Provider lỗi 401/429/timeout | `voice-agent check --online` phát hiện và báo mã lỗi HTTP 401/403/429 rõ ràng trước khi chạy | Đã kiểm tra: `voice-agent check` báo thiếu key rõ ràng trước khi chạy; `check --online` xác thực `openrouter` qua `/api/v1/key` |
| Người dùng im lặng lâu | Bot giữ im lặng chờ câu hỏi tiếp theo, không tự nói | Đã kiểm tra thực tế ở phiên `f13a2ca2` (bot chào xong giữ im lặng hoàn toàn) |

## 6. Reproducibility

- **Môi trường:** Python `3.11.9`, `pipecat-ai` `1.18.0`, `faster-whisper` `1.2.1`, Windows 11 64-bit (chạy STT `cpu`/`int8` + Silero VAD local trong `.venv`).
- **Phần cứng / mạng khi đo latency:** Laptop HP Victus (CPU local cho Whisper/VAD, micro & tai nghe laptop), mạng Wi-Fi kết nối OpenRouter (`openai/gpt-6-luna`) và Google Translate TTS.
- **Lệnh kiểm tra & chạy:**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ruff check .
  pytest -q
  voice-agent eval
  voice-agent check --online
  voice-agent run
  voice-agent latency logs/transcript-*.jsonl
  ```
- **Cấu hình chốt (`.env`, không ghi API key):**
  `LLM_PROVIDER=openrouter`, `LLM_MODEL=openai/gpt-6-luna`, `LLM_BASE_URL=https://openrouter.ai/api/v1`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150`, `STT_PROVIDER=whisper`, `STT_MODEL=small`, `TTS_PROVIDER=gtts`, `TTS_VOICE=vi`, `TTS_SPEED=1.0`, `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true`, `KB_TOP_K=2`, `KB_MIN_SCORE=0.2`.
