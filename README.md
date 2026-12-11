# 🌱 Smart Soil Advisor — Mô hình đo pH đất tích hợp AI (Nhóm 6)

Đồ án cuối kỳ học phần **Lập trình Hệ thống nhúng và mạng kết nối vạn vật (71ITNW30403)**
Trường Đại học Văn Lang — Khoa Công nghệ Thông tin.

Hệ thống đo **pH dung dịch chiết đất** (kèm **độ ẩm** và **nhiệt độ**), lưu dữ liệu lên
máy chủ, huấn luyện mô hình học máy so với baseline hiệu chuẩn 2 điểm, hiển thị dashboard
và **giải thích kết quả bằng tiếng Việt qua LLM API** — theo đúng Phiếu đề xuất đã đăng ký.

> 📄 **PROTOCOL.md** là nguồn chuẩn duy nhất về schema bản ghi, giao thức UART, REST API
> và định dạng CSV. Mọi thành phần đều tuân theo tài liệu này.

---

## 1. Kiến trúc (khớp đề xuất mục D)

```
[Điện cực pH PH-4502C]──>[ADS1115 (I2C)]──┐
[DS18B20 (1-Wire)]───────────────────────┤   Bo đo: ESP32 DevKit 38 chân
[Cảm biến độ ẩm đất (ADC GPIO34)]────────┘   firmware/esp32_measure/main.py
                    │
                    │ UART2 115200 (JSON mỗi dòng — PROTOCOL.md)
                    ▼
             ESP32-S3 Combo                     firmware/esp32s3_combo/main.py
   (màn ST7789, LED WS2812, buzzer, Wi-Fi)
                    │
                    │ HTTP: POST /api/records, GET /api/commands/next
                    ▼
        Máy chủ FastAPI + SQLite (server/)  ──> AI giải thích (LLM API tương thích OpenAI)
                    │
                    ▼
        Dashboard Streamlit + Plotly (dashboard/)  ──> 4 widget đúng bảng G + web TTS vi-VN
```

| Thành phần | Công nghệ | Vai trò |
| --- | --- | --- |
| Bo đo | ESP32 DevKit 38 chân, MicroPython | Cửa sổ đo 10 s @ 10 Hz, trích 8 đặc trưng, hiệu chuẩn 2 điểm, gửi UART |
| Bo giao diện | ESP32-S3 Combo, MicroPython | Nhận UART, hiển thị, LED, buzzer, Wi-Fi POST/GET, đệm offline |
| Truyền dữ liệu | UART (2 bo) + Wi-Fi/HTTP (đến server) | Đúng lựa chọn đề xuất (HTTP POST thay vì MQTT) |
| Máy chủ | FastAPI + SQLite | Lưu bản ghi, bảng mẫu, hàng đợi lệnh, xuất CSV, gọi LLM |
| ML | scikit-learn Decision Tree / Random Forest | Dự đoán pH từ 8 đặc trưng; so với baseline tuyến tính 2 điểm |
| Dashboard | Streamlit + Plotly | Thẻ pH, phân nhóm, lịch sử, đánh giá mô hình, gửi lệnh |

---

## 2. Cấu trúc thư mục

```
SmartSoilAdvisor/
├── PROTOCOL.md                # Giao thức chung (schema, UART, API, CSV) — ĐỌC TRƯỚC
├── requirements.txt           # Python deps cho server + ML + dashboard
├── firmware/
│   ├── esp32_measure/main.py  # Bo đo (nâng cấp từ esp32dahieuchuan.py)
│   └── esp32s3_combo/
│       ├── main.py            # Bo giao diện + Wi-Fi
│       ├── display_st7789.py  # Driver LCD tối giản
│       └── wifi_config.example.py
├── server/
│   ├── main.py                # FastAPI: records/samples/commands/explain/export
│   ├── config.py              # Đọc .env
│   ├── database.py            # SQLite: samples/records/commands/explanations
│   ├── llm.py                 # LLM API + luật dự phòng
│   ├── plants.py              # Bảng ~26 cây trồng theo khoảng pH
│   └── .env.example
├── ml/
│   ├── common.py              # 8 đặc trưng + ngưỡng nhóm pH
│   ├── label_data.py          # B1: gán reference_ph theo sample_id (F2)
│   ├── train.py               # B2: baseline 2 điểm vs DT/RF, split theo mẫu (F4–F7)
│   ├── export_from_db.py      # Xuất CSV từ server/soil.db
│   ├── data/                  # CSV thật + README định dạng
│   ├── models/                # Mô hình đã lưu
│   └── results/               # metrics.json + biểu đồ PNG
├── dashboard/app.py           # Streamlit + Plotly
├── tools/simulate_data.py     # Fixture kiểm thử pipeline (KHÔNG dùng báo cáo)
└── tests/smoke_test_api.py    # Kiểm thử API đầu-cuối (không cần phần cứng)
```

---

## 3. Phần cứng và kết nối

### 3.1 Bo đo ESP32 DevKit 38 chân

| Chân bo đo | Nối tới | Ghi chú |
| --- | --- | --- |
| GPIO34 | AOUT của cảm biến độ ẩm đất | ADC 12 bit, atten 11 dB (chỉ input) |
| GPIO4 | DQ của DS18B20 | Điện trở kéo lên 4.7 kΩ lên 3.3 V |
| GPIO21 (SDA) / GPIO22 (SCL) | SDA/SCL ADS1115 | Điện trở kéo lên I2C (module thường có sẵn) |
| GPIO17 (TX2) | RX của bo S3 | UART2 115200 |
| GPIO16 (RX2) | TX của bo S3 | UART2 115200 |
| 3V3 / GND | VDD các module | **Chỉ điện áp thấp — tuyệt đối không 220 V** (cam kết đề xuất) |

ADS1115: đo kênh **AIN0** (điện cực pH qua PH-4502C), dải ±4.096 V, địa chỉ `0x48`.
Nối **GND chung** giữa nguồn, PH-4502C, ADS1115 và cả hai bo.

### 3.2 Bo giao diện ESP32-S3 Combo

Sửa khối `CAU HINH` đầu `firmware/esp32s3_combo/main.py` theo bo thực tế:

| Tham số | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `UART_ID / UART_TX / UART_RX` | 1 / 18 / 17 | TX của bo đo → `UART_RX`; `UART_TX` → RX bo đo |
| `LED_NP_PIN` | 48 | WS2812; đặt `None` nếu không có |
| `BUZZER_PIN` | None | Chân buzzer PWM; đặt `None` nếu không có |
| `DISPLAY_DRIVER` | `"none"` | Đổi `"st7789"` và chỉnh `ST7789_CFG` (sck/mosi/dc/rst/cs/bl, w/h) |
| `wifi_config.py` | từ `.example` | SSID/mật khẩu Wi-Fi, `SERVER_URL` (IP máy chạy server), `DEVICE_ID` |

> ⚠️ LCD ST7789 dùng font 8×8 ASCII của MicroPython nên **không hiển thị được dấu**;
> firmware tự bỏ dấu khi vẽ màn hình (`bo_dau()`). Serial/JSON/dashboard/AI giữ dấu đầy đủ.

---

## 4. Cài đặt & chạy

### 4.1 Máy chủ + dashboard (laptop/PC, Python ≥ 3.10)

```bash
cd SmartSoilAdvisor
pip install -r requirements.txt

# Cấu hình bảo mật (cam kết K: KHÔNG commit file này)
cp server/.env.example server/.env        # điền LLM_API_KEY (xem mục 6)

# Chạy máy chủ (từ thư mục gốc dự án)
uvicorn server.main:app --host 0.0.0.0 --port 8000
# API docs tự động: http://localhost:8000/docs

# Cửa sổ khác — chạy dashboard
streamlit run dashboard/app.py
# mở http://localhost:8501
```

Trong dashboard, nhập **Địa chỉ máy chủ** ở sidebar (máy khác thì dùng IP LAN, ví dụ
`http://192.168.1.100:8000`). Firewall của laptop phải cho phép cổng 8000 và 8501.

### 4.2 Nạp firmware

> ⚡ **Gói nạp sẵn sàng:** thư mục `flash/` đã gộp mọi file cần nạp cho 2 bo + 2 file
> `.bin` MicroPython v1.29.0 (ESP32 & ESP32-S3) + `wifi_config.py` mẫu + checklist sau
> nạp. Làm theo **`flash/HUONG_DAN_NAP_FIRMWARE.md`** (hướng dẫn từng bước đầy đủ) là đủ.

1. Cài MicroPython cho cả hai bo (ESP32 & ESP32-S3) theo hướng dẫn
   [micropython.org/download](https://micropython.org/download) (esptool hoặc Thonny).
2. Dùng **Thonny**: copy `firmware/esp32_measure/main.py` vào bo đo; copy 3 file trong
   `firmware/esp32s3_combo/` vào bo S3.
3. Trên bo S3: sao chép `wifi_config.example.py` → `wifi_config.py` và điền Wi-Fi +
   `SERVER_URL` (IP laptop chạy server).
4. Reset hai bo. Bo đo in banner khởi động (bật UTF-8 trong Thonny để hiện dấu);
   bo S3 kết nối Wi-Fi rồi hiện trạng thái.

Kiểm tra nhanh không cần phần cứng:

```bash
python tests/smoke_test_api.py        # 32/32 kiểm tra PASS (TestClient, CSDL tạm)
```

---

## 5. Quy trình hiệu chuẩn 2 điểm (đề xuất F5)

Hệ số đang lưu mặc định trong firmware là kết quả hiệu chuẩn của nhóm trong
`esp32dahieuchuan.py` (pH 7.0 → 3.8354 V; pH 4.0 → 3.8443 V). Khuyến nghị hiệu chuẩn lại
trên máy thật bằng 2 dung dịch đệm theo đề xuất (4.01 và 6.86):

1. Rửa điện cực bằng nước cất, thấm khô.
2. Nhúng vào đệm pH 4.01 → gửi lệnh từ dashboard/UART:
   `{"type":"CMD","cmd":"CAL_POINT","args":{"point":"A","ph":4.01}}` *(A hoặc B, tự chọn)*
3. Nhúng vào đệm pH 6.86 → `CAL_POINT` với `{"point":"B","ph":6.86}`.
4. Gửi `CAL_SAVE` — bo tính slope `pH/V`, lưu `cal.json` trên flash (giữ sau reset).
5. `CAL_CLEAR` trả về hằng số mặc định trong mã.

Bo đo in giá trị điện áp trung bình của từng điểm qua UART (`type: "CAL"`) để đối chiếu.

---

## 6. AI giải thích tiếng Việt (LLM API)

`server/llm.py` gọi **chat/completions tương thích OpenAI**. Điền trong `server/.env`:

```ini
LLM_API_KEY=sk-...                              # bắt buộc để dùng LLM thật
LLM_BASE_URL=https://api.z.ai/api/paas/v4      # hoặc https://api.openai.com/v1 / Ollama
LLM_MODEL=glm-4.5-flash                        # hoặc gpt-4o-mini / llama3.1 (Ollama)
LLM_FALLBACK_RULES=true                        # true = LLM lỗi thì trả luật dự phòng
```

- Prompt cung cấp cho LLM: số đo (pH, nhóm, độ ẩm, nhiệt độ, thời gian ổn định) và bảng
  cây trồng phù hợp từ `server/plants.py` (~26 cây, khoảng pH tham khảo phổ biến).
- Kết quả được **cache** trong bảng `explanations` (`GET /api/explain/{record_id}`).
- Nếu chưa có key/LLM lỗi và `LLM_FALLBACK_RULES=true`: trả lời giải thích theo luật
  (mục J đề xuất — phương án offline), endpoint vẫn 200 và ghi rõ `provider=fallback_rules`.
- Dashboard có nút **🔊 Đọc lời giải thích (TTS vi-VN)** dùng `speechSynthesis` của trình
  duyệt — đúng phương án phát âm thanh tiếng Việt dự phòng trong đề xuất.

---

## 7. Thu dữ liệu thật (≥ 500 bản ghi) và huấn luyện

Thứ tự một phiên thu (đúng kịch bản đề xuất F2):

1. **Đăng ký bảng mẫu**: dashboard → tab *Đăng ký mẫu* (hoặc `POST /api/samples`).
   Mỗi mẫu đất nhập `reference_ph` theo máy đo tham chiếu; 2 mẫu đệm thì
   `ph_source=buffer`, mã gợi ý `BUF401`, `BUF686`.
2. **Đo lặp ≥ 20 lần/mẫu**: chọn mã mẫu + người đo ở sidebar → **▶ Bắt đầu đo**
   (hoặc nút BOOT trên bo đo). `SET_SAMPLE_ID` để thiết bị nhớ mã mẫu cho đo tự động.
3. Ít nhất **25 mẫu đất × 20 lần** (mục tiêu mỗi nhóm pH ≥ 5 mẫu độc lập; nhóm nào thiếu
   ghi rõ trong báo cáo — F2). Thành viên luân phiên đo (`OP1…OP5`).
4. **Xuất dữ liệu**:
   ```bash
   python ml/export_from_db.py --db server/soil.db --out ml/data
   # hoặc: curl http://localhost:8000/api/export/records.csv -o ml/data/records.csv
   ```
5. **Gán nhãn** (script tự động theo sample_id — F2, không gán tay):
   ```bash
   python ml/label_data.py --records ml/data/records.csv \
                           --samples ml/data/samples.csv \
                           --out ml/data/labeled.csv
   ```
6. **Huấn luyện & đánh giá**:
   ```bash
   python ml/train.py --data ml/data/labeled.csv --out ml/results --models-out ml/models
   ```

Kết quả ở `ml/results/`: `metrics.json`, `test_sample_ids.json` (**danh sách mẫu kiểm thử
đã khóa** — F6), 4 biểu đồ PNG (MAE/RMSE, confusion matrix, dự đoán vs tham chiếu, mức độ
quan trọng đặc trưng), `classification_report.txt`; mô hình ở `ml/models/`.

**Điều lệ đánh giá (F7):** tách 20–25% **theo sample_id**, mẫu đệm không nằm trong tập
kiểm thử; MAE của ML phải thấp hơn baseline; Accuracy ≥ 0.80; Macro-F1 ≥ 0.75; std dự
báo giữa các lần đo cùng mẫu ≤ 0.2. Nếu ML không thắng baseline, giữ nguyên kết quả và
làm theo F8 (kiểm tra nhãn, độ ổn định, mất cân bằng lớp, rò rỉ dữ liệu, đặc trưng nhiệt
độ) — `train.py` đã ghi chú điều này trong `metrics.json`.

> ⚠️ `ml/data/simulated/` là **bộ fixture GIẢ LẬP** để kiểm tra code (đã chạy chứng minh
> end-to-end trong repo). Số liệu trong `ml/results/` hiện tại tính trên fixture —
> **không dùng cho báo cáo/bảo vệ**; hãy huấn luyện lại sau khi thu đủ dữ liệu thật.

---

## 8. Bảng lệnh thiết bị (bảng G)

| Lệnh | Gửi từ | Args | Tác dụng |
| --- | --- | --- | --- |
| `START_MEASURE` | Dashboard → server → S3 → bo đo | `sample_id`, `operator_id` | Thực hiện 1 cửa sổ đo, bản ghi về server |
| `AUTO_MEASURE` | Dashboard → server → S3 → bo đo | `sample_id`, `operator_id`, `count`, `interval_s` | Thực hiện nhiều lần đo tự động liên tiếp |
| `REPEAT_MEASURE` | Dashboard | — | Đo lại với mã mẫu/người đo gần nhất |
| `SET_SAMPLE_ID` | Dashboard | `sample_id` | Đặt mã mẫu cho đo tự động (nút BOOT) |
| `SET_LED_MODE` | Dashboard | `off/solid/blink/rainbow` | Hiệu ứng LED trên bo S3 |
| `CAL_POINT` / `CAL_SAVE` / `CAL_CLEAR` | UART (đang dùng Thonny) | `point A/B`, `ph` | Hiệu chuẩn 2 điểm |
| `PING` | UART | — | Kiểm tra đường UART |

Máy chủ **từ chối lệnh ngoài whitelist** (đề xuất G: không có lệnh điều khiển hóa chất).
LED báo nhóm pH: đỏ = axit, xanh lá = gần trung tính, xanh dương = kiềm;
buzzer: chóc lên = có kết quả mới, thấp 2 tiếng = lỗi/mất kết nối.

---

## 9. Độ bền khi trình diễn (mục J đề xuất)

- **Mất Wi-Fi khi triển lãm**: bo S3 vẫn nhận UART, hiển thị, đổi LED và **lưu đệm**
  bản ghi vào `buffer.txt`; có mạng lại sẽ tự flush lên server (tối đa 200 bản ghi).
- **ADS/DS18B20 lỗi**: bo đo gửi `STATUS` lên S3 (hiển thị + chuông lỗi), không crash.
- **LLM lỗi/không có key**: luật dự phòng vẫn trả lời giải thích tiếng Việt.
- **Cam kết 48 giờ**: chạy `uvicorn` + `streamlit` + 2 bo liên tục trước buổi bảo vệ;
  kiểm chứng bằng số bản ghi trong `/api/health` và dashboard.
- **Video dự phòng**: quay trước demo 2 phút (đề xuất tuần 3) phòng mạng/hardware trục trặc.

## 10. Sự cố thường gặp

| Hiện tượng | Nguyên nhân / cách xử lý |
| --- | --- |
| Thonny không hiện dấu tiếng Việt | Bật encoding UTF-8 trong Thonny (View → Options / font hỗ trợ Unicode) |
| Bo S3 không kết nối Wi-Fi | Kiểm `wifi_config.py`, 2.4 GHz, nạp lại; chạy tiếp chế độ offline có đệm |
| Dashboard "Không kết nối được máy chủ" | Nhập đúng IP của laptop chạy server; kiểm firewall cổng 8000 |
| Bo đo "Không tìm thấy ADS1115" | Kiểm I2C scan ở banner boot: dây SDA/SCL, GND chung, địa chỉ 0x48 |
| pH nhảy liên tục | Chưa ổn định nhiệt; rửa điện cực; tăng `STABLE_STD_V` nếu mẫu quá động |
| Hiệu chuẩn slope vô lý (ví dụ −337 pH/V) | Hai điểm đệm cho điện áp quá gần nhau — làm lại `CAL_POINT` 2 đệm |
| `train.py` báo thiếu mẫu đệm | Đăng ký & đo 2 mẫu `is_buffer` trước (baseline 2 điểm cần 2 mốc pH) |
| Kết quả `metrics.json` không đổi | Đang đọc `ml/data/simulated` — huấn luyện lại trên CSV dữ liệu thật |

## 11. Bảo mật & phân công (cam kết K)

- `server/.env`, `firmware/esp32s3_combo/wifi_config.py`, `server/soil.db`, CSV dữ liệu
  đã nằm trong `.gitignore` — **không commit thông tin nhạy cảm**.
- Mọi thành viên commit bằng tài khoản Git của chính mình.
- Phân công khớp đề xuất: Đức (bo đo), Quân (server + CSDL), Hưng (ML), Nhật (kiểm thử/
  báo cáo), Vinh (dashboard) — các module tương ứng đã tách sẵn để mỗi người một phần.

## 12. Bằng chứng kiểm thử đã chạy trong repo

- `python tests/smoke_test_api.py` → **32/32 PASS** (log: `tests/smoke_report.txt`).
- Pipeline trên fixture: 672 bản ghi/32 mẫu → gán nhãn → split theo mẫu (8 test/22 train,
  2 mẫu đệm chỉ train) → baseline MAE 0.053; Decision Tree 0.140; Random Forest 0.111
  → `ml_beats_baseline: false` (trung thực theo F8 — baseline tuyến tính mạnh khi cảm
  biến gần tuyến tính; với dữ liệu thật có trôi/nhiễu, hãy đánh giá lại và báo cáo cả hai).
- Chạy thật `uvicorn + streamlit`: nạp 150 bản ghi qua HTTP, dashboard hiển thị đủ 4
  widget, AI giải thích hoạt động, xuất CSV có cột `reference_ph`, log sạch.
