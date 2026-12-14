# Thư mục dữ liệu của pipeline ML

## Nguồn dữ liệu và giới hạn

- CSV giả lập cũ đã được xóa. `ml/train.py` và `ml/train_measured.py` từ chối dữ
  liệu nằm trong `simulated/` hoặc có `is_simulated=true`.
- Dữ liệu đo mới hiện nằm trong `measured/`; dùng `ml/train_measured.py` để train.
- Dữ liệu từ API/SQLite theo schema đầy đủ có thể tiếp tục dùng
  `ml/export_from_db.py` → `ml/label_data.py` → `ml/train.py`, nhưng chỉ với bản
  ghi thực tế.
- Workbook có 20 mẫu đất độc lập; khi có CSV mẫu đăng ký, nhãn `reference_meter`
  được giữ làm pH tham chiếu. Mẫu `declared` và nhãn suy ra từ hiệu chuẩn không
  được dùng để train.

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
6. Kết quả nằm trong `ml/results/`; không dùng kết quả từ bất kỳ dữ liệu giả lập nào.

## Workbook đo thực tế và hiệu chuẩn hai điểm

Workbook `maudo.xlsx` có các phép đo `F004` (đệm pH 4), `F007` (đệm pH 7)
và các mẫu đất `D001`–`D020`. Để chuyển workbook thành CSV và tạo mô hình thử
nghiệm bằng các cột thực sự có trong file:

```powershell
python ml/import_measurements.py --input C:\Users\admin\Desktop\maudo.xlsx --registered-samples C:\Users\admin\Desktop\dangkymau.csv --out ml/data/measured
python ml/train_measured.py --data ml/data/measured/labeled.csv --out ml/data/measured
```

Importer dùng trung bình số đo `baseline_ph` của F004/F007 để tính hiệu chuẩn
tuyến tính làm baseline. Khi truyền `--registered-samples`, pH tham chiếu và
`ph_source` đã đăng ký được giữ nguyên và gắn vào từng lượt đo. Chỉ mẫu đất có
`ph_source=reference_meter` được dùng làm nhãn huấn luyện/kiểm thử; mẫu `declared`
và nhãn suy ra từ `two_point_calibration` bị loại. Mô hình dùng `baseline_ph`,
nhiệt độ, độ ẩm và thời gian ổn định; dữ liệu được gộp theo mã mẫu trước khi
chia train/test để không coi các lần đo lặp là mẫu độc lập.

**Giới hạn:** chỉ nhãn được đo bằng máy tham chiếu độc lập phù hợp làm ground
truth. Nhãn khai báo hoặc suy ra từ chính cảm biến không dùng để huấn luyện.
Cần thêm mẫu độc lập và nhãn máy đo chuẩn để đánh giá khách quan. Bộ CSV giả
lập cũ đã được xóa; `tools/simulate_data.py` chỉ là công cụ
kiểm thử, và dữ liệu sinh ra từ đó không thể dùng để train.

Nếu bỏ `--registered-samples`, importer vẫn xuất pH suy ra từ hiệu chuẩn để
tham khảo, nhưng `train_measured.py` sẽ từ chối các nhãn này làm dữ liệu train.
Giá trị `ph_source` thiếu trong CSV đăng ký được coi là `declared`, không phải
nhãn đo độc lập.
