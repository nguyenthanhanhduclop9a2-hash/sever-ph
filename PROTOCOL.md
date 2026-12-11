# PROTOCOL — Giao thức chung của hệ thống Smart Soil Advisor

> Tài liệu này là **nguồn chuẩn duy nhất** về định dạng dữ liệu trao đổi giữa 3 thành phần:
> Bo đo (ESP32 38 chân) ⇄ Bo giao diện (ESP32-S3 Combo) ⇄ Máy chủ (FastAPI) ⇄ Dashboard (Streamlit).
> Mọi mã nguồn trong dự án phải tuân theo schema trong file này.

---

## 1. Bản ghi đo (Record) — `ssa.record.v1`

Do **bo đo** tạo ra sau mỗi cửa sổ đo, truyền qua UART sang bo S3, rồi bo S3 `POST /api/records` lên máy chủ.

| Trường | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `schema` | str | Hằng `"ssa.record.v1"` |
| `device_id` | str | Mã bo đo, ví dụ `"ESP32_MEASURE_01"` |
| `sample_id` | str | Mã mẫu độc lập (`M001`, `BUF401`, …) |
| `operator_id` | str | Người đo luân phiên (`OP1`…`OP5`) |
| `uptime_s` | float | Giây từ lúc bo đo khởi động (bo S3 sẽ đóng dấu `measured_at` khi nhận) |
| `window_s` | float | Độ dài cửa sổ đo (mặc định 10.0) |
| `sample_rate_hz` | float | Tần số lấy mẫu trong cửa sổ (mặc định 10.0) |
| `n_samples` | int | Số mẫu ADC dùng tính đặc trưng (sau khi bỏ giai đoạn đầu) |
| `skip_s` | float | Số giây đầu bị bỏ (dò vừa tiếp xúc mẫu) |
| `raw_adc_voltage` | float | **Đặc trưng 1** — điện áp trung bình A0 (V, thô, chưa hiệu chuẩn) |
| `adc_std` | float | **Đặc trưng 2** — độ lệch chuẩn điện áp trong cửa sổ |
| `adc_min` | float | **Đặc trưng 3** — điện áp nhỏ nhất |
| `adc_max` | float | **Đặc trưng 4** — điện áp lớn nhất |
| `adc_amplitude` | float | **Đặc trưng 5** — `adc_max - adc_min` |
| `temperature_c` | float | **Đặc trưng 6** — nhiệt độ trung bình DS18B20 (°C) |
| `slope_v_per_s` | float | **Đặc trưng 7** — độ dốc tín hiệu theo thời gian (V/s, hồi quy tuyến tính) |
| `stabilization_time_s` | float | **Đặc trưng 8** — thời gian từ bắt đầu cửa sổ (sau skip) tới khi tín hiệu ổn định |
| `moisture_pct` | float | Độ ẩm đất (%) từ cảm biến trên GPIO34 (phục vụ gợi ý cây trồng, KHÔNG dùng cho ML pH) |
| `moisture_adc` | int | Giá trị ADC thô độ ẩm đất |
| `baseline_ph` | float | pH suy ra bằng hiệu chuẩn tuyến tính 2 điểm của firmware (baseline, không đưa vào đầu vào ML) |
| `ph_group` | str | `"axit"` / `"gần trung tính"` / `"kiềm"` — suy ra từ `baseline_ph` |
| `is_simulated` | bool | `true` nếu bản ghi là dữ liệu giả lập (fixture kiểm thử) |
| `firmware` | str | Phiên bản firmware, ví dụ `"measure v1.0"` |

**Ngưỡng phân nhóm pH (theo đề xuất mục F1):** axit: pH < 6.5; gần trung tính: 6.5 ≤ pH ≤ 7.5; kiềm: pH > 7.5.

**Lưu ý chống rò rỉ nhãn:** đầu vào mô hình ML chỉ gồm 8 đặc trưng trên. Không đưa `baseline_ph`/`ph_group` vào đầu vào.

---

## 2. UART giữa hai bo — 115200 baud, JSON mỗi dòng (newline-delimited)

### 2.1 Bo đo → Bo S3

```json
{"type": "RESULT", "record": { ...bản ghi đo theo mục 1... }}
{"type": "STATUS", "code": "BOOT | SENSOR_ERROR | I2C_ERROR | DS_ERROR", "detail": "…"}
{"type": "ACK", "cmd": "START_MEASURE", "ok": true, "detail": "…"}
{"type": "CAL", "payload": {"point": "A", "ph": 6.86, "voltage": 2.5251}}
```

### 2.2 Bo S3 → Bo đo

```json
{"type": "CMD", "cmd": "START_MEASURE", "args": {"sample_id": "M001", "operator_id": "OP1"}}
```

### 2.3 Danh sách lệnh hợp lệ (whitelist — bo chỉ nhận lệnh sau)

| Lệnh | Args | Nơi xử lý | Mô tả |
| --- | --- | --- | --- |
| `START_MEASURE` | `sample_id`, `operator_id` | Bo đo | Thực hiện 1 cửa sổ đo, gửi `RESULT` |
| `AUTO_MEASURE` | `sample_id`, `operator_id`, `count`, `interval_s` | Bo đo | Đo tự động nhiều cửa sổ liên tiếp |
| `REPEAT_MEASURE` | — | Bo đo | Đo lại với `sample_id`/`operator_id` gần nhất |
| `SET_SAMPLE_ID` | `sample_id` | Bo đo | Đặt mã mẫu mặc định cho đo tự động |
| `SET_LED_MODE` | `mode` ∈ `off\|solid\|blink\|rainbow` | Bo S3 | Đổi hiệu ứng LED |
| `CAL_POINT` | `point` ∈ `A\|B`, `ph` | Bo đo | Hiệu chuẩn 1 điểm: đo điện áp trong dung dịch đệm |
| `CAL_SAVE` | — | Bo đo | Lưu hệ số hiệu chuẩn 2 điểm vào flash (`cal.json`) |
| `CAL_CLEAR` | — | Bo đo | Xóa hiệu chuẩn, trả về hằng số mặc định trong mã |
| `PING` | — | Bo đo | Kiểm tra đường UART |

> Theo đề xuất (mục G): "Thiết bị chỉ nhận lệnh hợp lệ; không có lệnh điều khiển hóa chất." — máy chủ từ chối mọi lệnh ngoài whitelist trên.

---

## 3. REST API của máy chủ (FastAPI, cổng 8000)

Cơ sở dữ liệu: SQLite (`server/soil.db`), 4 bảng: `samples`, `records`, `commands`, `explanations`.

| Method & đường dẫn | Mục đích |
| --- | --- |
| `GET /api/health` | Kiểm tra sống, số bản ghi |
| `POST /api/samples` | Đăng ký mẫu: `{sample_id, reference_ph, ph_source, is_buffer, note}` |
| `GET /api/samples` | Danh sách mẫu (bảng mã mẫu → pH tham chiếu) |
| `POST /api/records` | Bo S3 gửi bản ghi đo (mục 1); máy chủ đóng dấu `measured_at`, `received_at`, suy ra nhóm pH |
| `GET /api/records?sample_id=&limit=&offset=` | Lịch sử đo cho dashboard |
| `GET /api/records/latest` | Bản ghi mới nhất |
| `GET /api/export/records.csv` | Xuất CSV bản ghi (kèm `reference_ph`, `ph_group` nếu mẫu đã đăng ký) — đầu vào cho `ml/label_data.py` |
| `GET /api/export/samples.csv` | Xuất bảng mẫu |
| `POST /api/commands` | Dashboard gửi lệnh xuống thiết bị (whitelist mục 2.3) |
| `GET /api/commands/next?device_id=` | Thiết bị poll lấy 1 lệnh (FIFO, lấy xong đánh dấu đã gửi) |
| `GET /api/commands?pending=true` | Dashboard xem số lệnh chờ |
| `POST /api/explain` | `{record_id}` → lời giải thích tiếng Việt bằng LLM (cache vào bảng `explanations`) |
| `GET /api/explain/{record_id}` | Đọc lại lời giải thích đã cache |

---

## 4. Định dạng CSV (trao đổi với pipeline ML)

### 4.1 `records.csv` (đầu vào `ml/label_data.py`)

Cột bắt buộc (đúng tên): `sample_id, operator_id, measured_at, window_s, sample_rate_hz, n_samples, raw_adc_voltage, adc_std, adc_min, adc_max, adc_amplitude, slope_v_per_s, stabilization_time_s, temperature_c, moisture_pct, moisture_adc, baseline_ph, is_simulated`

### 4.2 `samples.csv` (bảng gán nhãn)

Cột: `sample_id, reference_ph, ph_source, is_buffer, note`
- `ph_source` ∈ `buffer` | `reference_meter` | `declared`
- `is_buffer` = `true` với các mẫu hiệu chuẩn đệm (pH 4.01, 6.86) — được **tách riêng khỏi tập kiểm thử** (đề xuất mục F6).

### 4.3 `labeled.csv` (đầu ra `ml/label_data.py`, đầu vào `ml/train.py`)

= `records.csv` + 3 cột: `reference_ph, ph_group, is_buffer`.

---

## 5. Chữ tiếng Việt

- Code, Serial REPL, JSON, dashboard, lời giải thích AI: **có dấu UTF-8 đầy đủ**.
- Màn hình LCD ST7789 dùng font 8×8 ASCII của MicroPython, **không hiển thị được dấu** → firmware S3 tự bỏ dấu khi vẽ màn hình (hàm `bo_dau()`). Đây là giới hạn phần cứng, không phải lựa chọn nội dung.
- Web TTS (dashboard) dùng `speechSynthesis` ngôn ngữ `vi-VN` — phương án phát tiếng Việt dự phòng theo đề xuất mục J (nếu loa tích hợp không hỗ trợ TTS).
