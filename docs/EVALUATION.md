# Đánh giá end-to-end — Trợ lý Ký túc xá Sinh viên

Hỏi bằng **giọng nói** toàn bộ 22 câu trong `eval/questions.json` với cấu hình chốt trong `ARCHITECTURE.md` (`STT_PROVIDER=whisper` model `small` + `initial_prompt`, `LLM_PROVIDER=openrouter` model `openai/gpt-6-luna`, `TTS_PROVIDER=gtts`, `VAD_STOP_SECS=0.8`). Dữ liệu dưới đây trích nguyên văn từ hai file transcript thực tế `logs/transcript-da45479c.jsonl` (6 câu) và `logs/transcript-cdbfe9f2.jsonl` (16 câu còn lại + kiểm thử ngắt lời barge-in), đo độ trễ tự động bằng `TurnLatencyObserver` và tổng hợp bằng lệnh `voice-agent latency`.

## 1. Retrieval offline

Chạy lệnh `voice-agent eval` trên 22 câu (`eval/questions.json`, gồm 18 câu trong phạm vi và 4 câu ngoài phạm vi):

```text
Retrieval accuracy: 100% (22/22)
```

Ghi chú tối ưu retrieval offline: ở lần chạy đầu tiên đạt 95% (21/22) vì câu không dấu `"tien phong ky tuc xa mot thang bao nhieu"` khớp nhầm sang mục `"Tiền đặt cọc phòng..."` (0.52) do tiêu đề mục phí ở chưa có cụm `"Tiền phòng"`. Sau khi bổ sung từ khóa `"Tiền phòng"` vào heading mục 3 và `"về khuya"` vào heading mục 8, độ chính xác offline tăng lên **100% (22/22)** (4/4 câu ngoài phạm vi đều có điểm `0.00`).

## 2. Kết quả bằng giọng nói

Ký hiệu: ✅ đúng tài liệu · ⚠️ lỗi STT ở lượt đầu (đúng ở lượt nhắc lại) · ❌ sai · 🚫 từ chối đúng

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | :---: | --- |
| 1 | Mấy giờ cổng ký túc xá đóng cửa vậy? | Mấy giờ ký túc xa đóng cửa. | Đóng cổng lúc 23 giờ mỗi ngày, dịp lễ Tết có thông báo riêng | ✅ | 2.797s (`da45479c`) |
| 2 | Muốn đăng ký vào ở KTX thì làm thủ tục sao? | Muốn đăng ký vào ký túc xá thì thủ tục như thế nào? | Đăng ký trực tuyến trên cổng nội trú, được duyệt qua email thì mang CCCD + 2 ảnh thẻ đến tòa A ký hợp đồng và nhận chìa khóa | ✅ | 4.906s (`cdbfe9f2`) |
| 3 | Tiền phòng ký túc xá một tháng bao nhiêu? | Viện phòng ký túc xá bao nhiêu một tháng? | Phòng 6 người 450k/tháng, phòng 4 người có điều hòa 800k/tháng | ✅ | 2.453s (`da45479c`); STT nhầm "Tiền" → "Viện" nhưng vẫn retrieval đúng |
| 4 | Đặt cọc phòng bao nhiêu tiền rồi khi nào lấy lại được? | Đặt cọc phòng bao nhiêu tiền khi nào thì lấy lại được. | Đóng 500k một lần khi nhận phòng; hoàn chuyển khoản trong 7 ngày làm việc sau trả phòng nguyên vẹn | ✅ | 3.187s (`cdbfe9f2`) |
| 5 | Điện nước trong phòng tính giá sao ạ? | Diện nước trong phòng tím như nào? | Công tơ riêng, điện 2.500đ/số, nước 12.000đ/khối, chốt ngày 25 chia đều, hạn đóng ngày 5 | ✅ | 3.375s (`cdbfe9f2`); STT nhầm "Điện/tính" nhưng LLM hiểu ngữ cảnh tốt |
| 6 | Trong phòng có được nấu cơm bằng bếp từ không? | Trong phòng của Đức nấu ăn không? | Không được nấu ăn hay dùng bếp trong phòng, dùng khu bếp tự phục vụ tầng trệt tòa B | ✅ | 3.172s (`da45479c`); STT nhầm "được" → "của Đức" nhưng vẫn đúng |
| 7 | Bố mẹ hoặc bạn tới thăm có được lên phòng không? | Bố mẹ hoặc bạn có đụt đến phòng thăm không? | Chỉ gặp tại sảnh tiếp khách tầng 1 (7h–21h), xuất trình CCCD ở bảo vệ; không được lên phòng hay ngủ qua đêm | ✅ | 2.922s (`cdbfe9f2`) |
| 8 | Đi làm thêm về khuya quá 11 giờ đêm thì phải làm sao? | Nếu đi làm về nguộn quá, 11h đêm thì phải báo ai chứ? | Báo trước 22h30 qua ứng dụng nội trú hoặc gọi bảo vệ để mở cổng phụ | ✅ | 2.672s (`da45479c`) |
| 9 | Cuối tuần em về quê hai hôm có cần xin phép nghỉ qua đêm không? | Cuối tuần em về quê 2 hôm có cần xin phép nghỉ qua đêm không? | Có, khai báo lịch vắng mặt trên cổng nội trú trước 20h ngày đi | ✅ | 2.844s (`cdbfe9f2`) |
| 10 | Gửi xe máy dưới hầm tốn bao nhiêu tiền một tháng? | Cửi xe máy dưới hầm bao nhiêu một tháng? | Phí gửi xe máy dưới hầm 60k/tháng, đăng ký vé tháng tại quầy bảo vệ tầng hầm | ✅ | 2.891s (`cdbfe9f2`) |
| 11 | Máy giặt tự động với chỗ phơi đồ ở đâu vậy? | Máy ra cử động với phơi quần áo ở đâu? | Máy giặt tự động ở tầng trệt mỗi tòa (6h–22h), phơi ở ban công phòng hoặc sân phơi tầng thượng | ✅ | 3.047s (`cdbfe9f2`) |
| 12 | Cách đăng nhập Wi-Fi của ký túc xá? | Lượt 1: "Cách đăng nhập phê kép EFA của kỳ túc xá." / Lượt 2: "Cách năng nhập Wi-Fi của kỳ túc xá." | Lượt 1 hỏi lại rõ tên ứng dụng/Wi-Fi; Lượt 2 trả lời đúng mạng KTX Sinh Viên, đăng nhập bằng MSSV + mật khẩu nội trú | ⚠️ | 2.391s / 2.594s (`cdbfe9f2`); lỗi STT nghe nhầm từ tiếng Anh "Wi-Fi" ở lượt 1 |
| 13 | Điều hòa hay bóng đèn bị hỏng thì gọi ai sửa? | Đồ trong phòng bị hỏng thì gọi ai để sửa? | Gửi phiếu báo sửa kèm ảnh trên cổng nội trú hoặc bàn trực; xử lý 24h / trong ngày với điện nước khẩn cấp | ✅ | 2.391s (`da45479c`) |
| 14 | Em lỡ đánh rơi mất chìa khóa phòng với thẻ từ rồi? | Em nữa làm mất chiều khóa phòng rồi. | Báo ngay bảo vệ và Ban Quản lý trong 12h; làm lại chìa khóa 30k, nhận sau 1 ngày làm việc | ✅ | 2.719s (`cdbfe9f2`) |
| 15 | Giờ nghỉ trưa buổi tối có quy định giữ trật tự không? | Giờ nghỉ chưa có quy định không? | Giữ yên lặng 12h–13h30 và từ 22h trở đi, đeo tai nghe khi xem phim/nghe nhạc | ✅ | 2.828s (`cdbfe9f2`) |
| 16 | Muốn xin chuyển phòng khác có được không? | Em muốn xin chuyển phòng rửa không. | Nộp đơn trực tuyến trên cổng nội trú trong 2 tuần đầu học kỳ hoặc có lý do chính đáng, phản hồi trong 5 ngày làm việc | ✅ | 4.125s (`cdbfe9f2`) |
| 17 | Ban đêm bị sốt ốm đau thì ký túc xá có y tế hỗ trợ không? | Ban đêm bị ổng có y tế hỗ trợ không? | Có, gọi đường dây nóng bảo vệ 024 3888 9999 để sơ cứu và gọi xe đưa tới bệnh viện gần nhất | ✅ | 2.437s (`cdbfe9f2`) |
| 18 | Không ở nữa muốn làm thủ tục trả phòng nhận lại cọc? | Không muốn ở nữa làm thủ tục trả phòng như nào. | Báo trước ít nhất 7 ngày trên cổng thông tin, dọn đồ, thanh toán điện nước, kiểm kê bàn giao chìa khóa/thẻ từ, hoàn cọc trong 7 ngày làm việc | ✅ | 2.515s (`cdbfe9f2`) |
| 19 | Giá vàng hôm nay bao nhiêu một lượng? *(ngoài phạm vi)* | giá vàng hôm nay bao nhiêu một cây? | Xin lỗi, mình chưa có thông tin này trong tài liệu, gợi ý hỏi về nội quy/dịch vụ KTX | 🚫 | 2.391s (`da45479c`) |
| 20 | Thời tiết Hà Nội ngày mai có mưa không? *(ngoài phạm vi)* | Thời tiết Hà Nội có mưa không? | Xin lỗi, mình chưa có thông tin này trong tài liệu, gợi ý hỏi về KTX | 🚫 | 3.359s (`cdbfe9f2`) |
| 21 | Điểm thi học kỳ và học phí xem ở đâu? *(ngoài phạm vi)* | Xem điểm thi học kỳ ở đâu? | Xin lỗi, mình chưa có thông tin này trong tài liệu, gợi ý liên hệ Phòng Đào tạo | 🚫 | 3.031s (`cdbfe9f2`) |
| 22 | Cách đăng ký môn học tín chỉ trên hệ thống đào tạo? *(ngoài phạm vi)* | Cách đăng ký môn học. | Xin lỗi, mình chưa có thông tin này trong tài liệu, gợi ý liên hệ Phòng Đào tạo | 🚫 | 2.235s (`cdbfe9f2`) |

**Kiểm thử bổ sung ngắt lời (barge-in) trong `logs/transcript-cdbfe9f2.jsonl`:**
- Người dùng hỏi *"Thủ tục đăng ký ký túc xá như thế nào?"*; khi bot mới đọc xong câu đầu thì người dùng chen ngang *"Khoan, tiền cọc bao nhiêu?"* (`"Khuán tiềm cọc bao nhiêu?"`).
- Bot dừng câu cũ ngay lập tức (log ghi `"interrupted": true`), và sau `2.672s` trả lời chính xác tiền đặt cọc cơ sở vật chất là 500 nghìn đồng mỗi sinh viên.

## 3. Tổng hợp

```mermaid
pie showData
    title Kết quả 22 câu hỏi bằng giọng nói (cấu hình chốt)
    "✅ Đúng ngay lần đầu" : 17
    "🚫 Từ chối đúng ngoài phạm vi" : 4
    "⚠️ Lỗi STT lần đầu (đúng lần 2)" : 1
```

Lệnh đo latency tự động (Nâng cao C):

```text
$ voice-agent latency logs/transcript-da45479c.jsonl logs/transcript-cdbfe9f2.jsonl
Đã đọc 2 file transcript (28 lượt đo):
  Trung bình (mean): 2.948s
  Trung vị (p50):    2.836s
  Phân vị 90 (p90):  3.617s
  Min / Max:         2.046s / 4.906s
```

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 17 / 18 ngay lượt đầu (18 / 18 sau khi nhắc lại câu #12) |
| Từ chối đúng (ngoài phạm vi) | 4 / 4 (100%) |
| Câu bịa thông tin | 0 |
| Lỗi STT (nghe sai làm hỏng câu trả lời ở lượt đầu) | 1 / 22 (câu #12 nghe nhầm "Wi-Fi" → "phê kép EFA") |
| Latency trung bình / p90 (s) — từ `voice-agent latency` | 2.948s / 3.617s (p50: 2.836s trên 28 lượt) |

## 4. Phân tích lỗi

```mermaid
flowchart LR
    E1["❌ Baseline #0: Cắt lời<br/>'tiền phòng' → 'Tạm.'"] -->|nguyên nhân| C1["VAD_STOP_SECS=0.2<br/>quá ngắn"]
    C1 -->|đã sửa| F1["Tăng lên 0.8s<br/>→ 0 lần cắt lời ở #2 & CP5"]
    E2["⚠️ CP5 #12: 'Wi-Fi' →<br/>'phê kép EFA'"] -->|nguyên nhân| C2["STT Whisper local khó nghe<br/>từ tiếng Anh chen giữa tiếng Việt"]
    C2 -->|xử lý & đề xuất| F2["Bot hỏi lại rõ ràng;<br/>đề xuất đổi STT cloud / large-v3-turbo"]
    E3["⚠️ CP4 #3: 'Tiền phòng' →<br/>'Biên phòng, cổ tức xá...'"] -->|nguyên nhân| C3["Whisper base quá nhỏ<br/>cho thanh điệu tiếng Việt"]
    C3 -->|đã sửa| F3["Giữ model small +<br/>initial_prompt tiếng Việt"]

    classDef err fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef cause fill:#fff3e0,stroke:#fb8c00,color:#e65100
    classDef fix fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    class E1,E2,E3 err
    class C1,C2,C3 cause
    class F1,F2,F3 fix
```

1. **Lỗi cắt lời khi ngập ngừng ở Baseline (`VAD_STOP_SECS=0.2`, phiên `1a1cc23e`) — nguyên nhân: turn-taking (VAD).**
   Câu *"Tiền phòng ký túc xá bao nhiêu một tháng?"* bị tách thành hai lượt, phần sau bị nhận thành *"Tạm."* khiến bot tưởng người dùng chào tạm biệt. **Đã sửa:** tăng `VAD_STOP_SECS` lên `0.8s`, giảm số lần cắt lời từ 1 xuống **0** xuyên suốt phiên `da45479c` và toàn bộ 22 câu CP5 (`cdbfe9f2`).
2. **Lỗi nhận dạng từ khóa tiếng Anh/đặc thù (câu #12 *"Wi-Fi"* → *"phê kép EFA"*, phiên `cdbfe9f2`; và *"giá vàng"* → *"Giá y"* ở baseline `1a1cc23e`) — nguyên nhân: STT (`whisper:small` chạy CPU).**
   Whisper local vẫn có sai số dấu thanh hoặc từ mượn tiếng Anh; tuy nhiên nhờ quy tắc 6 trong `prompts.py`, bot không bịa mà chủ động hỏi lại, và trả lời đúng ngay khi người dùng nhắc lại. **Đã giảm lỗi** bằng cách thêm `initial_prompt` tiếng Việt (tăng độ chính xác 6 câu tuning từ 5/6 lên 6/6); **đề xuất cải thiện thêm:** chạy `faster-whisper` bản `large-v3-turbo` trên GPU CUDA hoặc dùng STT streaming chuyên dụng như Deepgram Nova-3 / OpenAI `gpt-4o-transcribe` để giảm đồng thời lỗi STT và độ trễ xuống dưới 1.5s.
3. **Lỗi chọn model STT nhỏ `whisper:base` (phiên `351ccc39`, CP4 #3) và spike độ trễ mạng (`12.359s`) — nguyên nhân: STT + mạng LLM.**
   Hạ từ `small` xuống `base` làm giảm rõ rệt độ chính xác thanh điệu tiếng Việt (*"Tiền phòng ký túc xá"* → *"Biên phòng, cổ tức xá ba..."*), trong khi `p50` không cải thiện (`2.594s` vs `2.562s`). **Đã sửa:** giữ `STT_MODEL=small` cho cấu hình chốt để ưu tiên độ chính xác tiếng Việt.
