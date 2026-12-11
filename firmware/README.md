# Firmware — hướng dẫn nạp & cấu hình

> ⚡ Nạp nhanh 2 bo: dùng gói `flash/` kèm hướng dẫn từng bước
> **`flash/HUONG_DAN_NAP_FIRMWARE.md`** (đã có sẵn .bin MicroPython, wifi_config mẫu,
> checklist sau nạp cho từng bo). Tài liệu dưới đây mô tả chi tiết từng firmware.

## 1. Nạp MicroPython

| Bo | Firmware MicroPython | Cách nạp |
| --- | --- | --- |
| ESP32 DevKit 38 chân | bản **ESP32** chuẩn | Thonny (Tools → Options → Interpreter → MicroPython ESP32) hoặc esptool |
| ESP32-S3 Combo | bản **ESP32-S3** | Như trên, chọn ESP32-S3 |

Cách nạp bằng Thonny: mở file → **File → Save as… → MicroPython device** → đặt tên `main.py`
(tự chạy khi boot). Mỗi bo copy đúng file trong thư mục tương ứng.

## 2. Bo đo (`esp32_measure/main.py`)

- Không cần file cấu hình riêng — sửa hằng số ngay đầu file nếu cần
  (`WINDOW_S`, `RATE_HZ`, `SKIP_S`, `ADC_KHO/ADC_UOT`, hiệu chuẩn mặc định).
- Kết nối phần cứng: xem bảng chân ở **README.md mục 3.1** (thư mục gốc).
- Nút **BOOT (GPIO0)**: bắt đầu một cửa sổ đo thủ công với mã mẫu hiện tại.
- File tạo tự động trên flash: `cal.json` (kết quả `CAL_SAVE`).
- Serial in kết quả có dấu — bật UTF-8 trong Thonny.

## 3. Bo giao diện (`esp32s3_combo/`)

| File | Vai trò |
| --- | --- |
| `main.py` | Vòng lặp chính: UART ⇄ hiển thị/LED/chuông ⇄ Wi-Fi (POST bản ghi, GET lệnh), đệm offline |
| `display_st7789.py` | Driver ST7789 SPI tối giản (dùng khi `DISPLAY_DRIVER="st7789"`) |
| `wifi_config.example.py` | Sao chép thành `wifi_config.py` rồi điền Wi-Fi + SERVER_URL |

Cần chỉnh trong `main.py` theo bo thực tế (khối `CAU HINH`):
- Chân UART (`UART_TX/UART_RX`) — TX của bo đo nối vào `UART_RX` của S3.
- `LED_NP_PIN` (WS2812) và `BUZZER_PIN` — đặt `None` nếu bo không có.
- `DISPLAY_DRIVER` + `ST7789_CFG` — mặc định `"none"` để chắc chắn chạy được mọi bo;
  khi biết chính xác chân màn hình thì đổi sang `"st7789"`.

File tạo tự động: `buffer.txt` (đệm offline khi mất mạng, tự flush khi có Wi-Fi).

## 4. Kiểm tra nhanh sau khi nạp

1. Bo đo: banner in ra `I2C devices: ['0x48']`, số DS18B20, hệ số hiệu chuẩn, thông số
   cửa sổ đo → phần cứng đã được nhận diện.
2. Nối 2 bo qua UART, reset bo S3: S3 in `Wi-Fi da ket noi` (hoặc cảnh báo và vào chế
   độ offline).
3. Nút BOOT trên bo đo → ~11 giây sau (10 s cửa sổ + phụ) S3 hiện kết quả pH/độ ẩm/
   nhiệt độ, LED đổi màu theo nhóm pH, chuông "ok".
4. Mở dashboard → thẻ chỉ số cập nhật bản ghi mới nhất.

## 5. Ghi chú font màn hình

LCD dùng font 8×8 ASCII của MicroPython nên không vẽ được dấu tiếng Việt —
`main.py` tự bỏ dấu khi vẽ (`bo_dau()`). Chuỗi UART/JSON giữ nguyên dấu; Serial và
dashboard hiển thị đầy đủ. Đây là giới hạn phần cứng, đã nêu trong PROTOCOL.md mục 5.
