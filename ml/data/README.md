# Thư mục dữ liệu của pipeline ML

## Cảnh báo quan trọng

- `simulated/` là **bộ dữ liệu GIẢ LẬP (fixture)** — chỉ dùng để kiểm tra code
  `label_data.py` → `train.py` chạy đúng. **KHÔNG** dùng số liệu trong
  `simulated/` để báo cáo hoặc bảo vệ, vì đề xuất (cam kết K) yêu cầu dữ liệu
  đo thật ≥ 500 bản ghi do nhóm tự thu.
- Dữ liệu đo thật phải được đặt trực tiếp trong thư mục này (hoặc thư mục bạn
  cấu hình) dưới dạng `records.csv` + `samples.csv`, rồi chạy
  `ml/label_data.py` để tạo `labeled.csv`.

## Định dạng tệp

### `samples.csv` — bảng mã mẫu (nhập 1 lần khi pha/đo mẫu)

| Cột | Ý nghĩa |
| --- | --- |
| `sample_id` | Mã mẫu độc lập, ví dụ `M001`, hoặc `BUF401` cho dung dịch đệm |
| `reference_ph` | pH tham chiếu: đệm thì lấy theo nhãn chai; đất thì theo máy đo pH tham chiếu |
| `ph_source` | `buffer` (dung dịch đệm) / `reference_meter` (máy đo chuẩn) / `declared` (khai báo) |
| `is_buffer` | `1` với mẫu đệm — bị tách riêng khỏi tập kiểm thử (đề xuất F6) |
| `note` | Ghi chú: loại đất, địa điểm, ngày pha… |

### `records.csv` — bản ghi đo (mỗi lượt đo 1 dòng, ≥ 20 lần/mẫu)

Cột theo `PROTOCOL.md` mục 4.1: `sample_id, operator_id, measured_at, window_s,
sample_rate_hz, n_samples, raw_adc_voltage, adc_std, adc_min, adc_max,
adc_amplitude, slope_v_per_s, stabilization_time_s, temperature_c,
moisture_pct, moisture_adc, baseline_ph, is_simulated`.

### `labeled.csv` — do `ml/label_data.py` sinh ra (không nhập tay)

= `records.csv` + `reference_ph`, `ph_group`, `is_buffer`.

## Quy trình lấy dữ liệu thật

1. Đăng ký mẫu lên server (dashboard → tab Đăng ký mẫu, hoặc `POST /api/samples`).
2. Với mỗi mẫu: `SET_SAMPLE_ID` → đo lặp ≥ 20 lần (`START_MEASURE` trên dashboard
   hoặc nút BOOT trên bo đo) → dữ liệu tự lưu vào SQLite.
3. Khi đủ ≥ 25 mẫu × ≥ 20 lần (≥ 500 bản ghi): chạy
   `python ml/export_from_db.py --db server/soil.db --out ml/data`
4. `python ml/label_data.py --records ml/data/records.csv --samples ml/data/samples.csv --out ml/data/labeled.csv`
5. `python ml/train.py --data ml/data/labeled.csv --out ml/results`
6. Kết quả thật nằm trong `ml/results/` (metrics.json + biểu đồ). Đừng xóa
   `test_sample_ids.json` — đó là danh sách mẫu kiểm thử đã khóa (đề xuất F6).
