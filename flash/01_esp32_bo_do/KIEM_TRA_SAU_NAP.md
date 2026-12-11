# Kiểm tra sau khi nạp — BO ĐO (ESP32 DevKit 38 chân)

Sau khi nạp `main.py` (thư mục `01_esp32_bo_do/`) và bấm Ctrl+D (hoặc nút Stop/Restart
trong Thonny), Shell phải in banner như sau:

```
=== HE THONG DO AM DAT - NHIET DO - PH (SMART SOIL ADVISOR) ===
Firmware: measure v1.0 | Device: ESP32_MEASURE_01
I2C devices: ['0x48']
So cam bien DS18B20 tim thay: 1
Hieu chuan: A = pH 7.000 @ 3.83540 V | B = pH 4.000 @ 3.84430 V | confirmed = True
Cua so do: 10.0 s @ 10.0 Hz | bo dau: 3.0 s | nguong on dinh: 0.0030 V
...
Huong dan: nhan nut BOOT (GPIO0) de bat dau 1 lan do, hoac gui lenh tu dashboard.
```

## Đối chiếu từng dòng

| Dòng banner | Hiện thế nào là OK | Nếu sai thì sao |
| --- | --- | --- |
| `Firmware: measure v1.0` | in đúng | nạp nhầm file S3 → nạp lại `01_esp32_bo_do/main.py` |
| `I2C devices: ['0x48']` | thấy `0x48` = ADS1115 được nhận | `[]` → kiểm dây SDA (GPIO21)/SCL (GPIO22), GND chung |
| `So cam bien DS18B20 tim thay: 1` | số ≥ 1 | 0 → dây GPIO4, điện trở 4.7 kΩ kéo lên 3.3 V |
| `Hieu chuan: … confirmed = True` | in ra hệ số hiệu chuẩn | `confirmed = False` → chưa `CAL_SAVE`; làm quy trình hiệu chuẩn |
| `Cua so do: 10.0 s @ 10.0 Hz …` | in đúng tham số cửa sổ đo | sai số liệu → nạp nhầm file cũ |

> Chưa nối cảm biến cũng **không sao**: banner sẽ in cảnh báo
> `Canh bao: Khong tim thay ADS1115 (0x48)` / `Khong tim thay DS18B20 (GPIO4)` và
> firmware vẫn chạy bình thường — dùng để test trước khi có phần cứng đầy đủ.

## Đo thử bằng nút BOOT

1. Nhấn (giữ ~0.5 s) nút **BOOT** trên DevKit → Shell in
   `[Nut BOOT] Bat dau 1 cua so do...`.
2. Chờ ~11 giây (10 s cửa sổ đo + phụ) → in khối kết quả:
   ```
   ---------------------------------------------------------
   Mau: AUTO-001 | NSD: OP1
   Do am dat: 43.0 % (ADC: 2250)
   Nhiet do : 27.94 °C
   pH (baseline): 6.91 (gần trung tính)
   Dac trung ML: V=3.8368 std=0.0009 ...
   => Da gui RESULT qua UART sang ESP32-S3
   ```
3. Mã mẫu `AUTO-001` là tự đánh số khi chưa `SET_SAMPLE_ID` — bình thường.
   Dòng cuối xác nhận bản ghi đã đẩy ra UART về bo S3.

## Sau bước này

- Đã nối bo S3? Đo tiếp bằng checklist bên bo S3 để xác nhận nhận liên thông.
- Có dung dịch đệm? Làm hiệu chuẩn 2 điểm: xem `flash/HUONG_DAN_NAP_FIRMWARE.md` Bước 6.
