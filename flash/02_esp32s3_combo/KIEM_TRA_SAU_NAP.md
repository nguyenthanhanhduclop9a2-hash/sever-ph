# Kiểm tra sau khi nạp — BO GIAO DIỆN (ESP32-S3 Combo)

Sau khi nạp đủ 3 file (`main.py`, `display_st7789.py`, `wifi_config.py`) trong
thư mục `02_esp32s3_combo/` và bấm Ctrl+D trong Thonny, Shell phải in:

```
=== SMART SOIL ADVISOR — ESP32-S3 COMBO ===
Firmware: s3combo v1.0 | Server: http://192.168.1.50:8000
== SMART SOIL ADVISOR ==
| Dang khoi dong...
| http://192.168.1.50:8000
Dang ket noi Wi-Fi: <SSID cua ban>
Wi-Fi da ket noi, IP: 192.168.1.xx
```

## Đối chiếu từng dòng

| Shell in | Ý nghĩa | Nếu sai |
| --- | --- | --- |
| `Firmware: s3combo v1.0` | chương trình nạp đúng bo S3 | bo dùng firmware khác → nạp lại `main.py` của thư mục 02 |
| `Server: http://…` | `wifi_config.py` đã được nạp và đọc | chưa có file → nạp lại 3 file |
| `CANH BAO: chua co wifi_config.py` | **thiếu file cấu hình** | nạp `wifi_config.py` (bản đã sửa) vào bo |
| `Wi-Fi da ket noi, IP: …` | Wi-Fi OK, sẵn sàng POST server | xem hàng dưới |
| `KHONG ket noi duoc Wi-Fi — … luu dem du lieu` | vào chế độ offline (LED tím nhấp nháy) | kiểm Wi-Fi 2.4 GHz, SSID/mật khẩu trong `wifi_config.py`, nạp lại |
| `Khong khoi tao duoc ST7789, ve sang che do REPL` | màn hình không có/cấu hình sai | giữ `DISPLAY_DRIVER = "none"` cho an toàn, hoặc sửa `ST7789_CFG` theo bo thật |
| `LED WS2812 khong kha dung` | bo không có LED hoặc sai chân | sửa `LED_NP_PIN` đầu `main.py`, hoặc đặt `None` |

> Chưa sửa `wifi_config.py` mà nạp nguyên bản mẫu? Bo vẫn chạy — tự vào offline và
> lưu đệm `buffer.txt`. Sửa 3 dòng SSID/PASSWORD/SERVER_URL rồi nạp lại file này.

## Kiểm tra liên thông với bo đo

1. Nối UART chéo + GND chung (bảng trong `flash/HUONG_DAN_NAP_FIRMWARE.md` Bước 4).
2. Nhấn nút **BOOT** trên **bo đo** → chờ ~11 giây.
3. Bo S3 phải in:
   ```
   == KET QUA DO MOI ==
   | Mau: AUTO-001
   | pH: 6.91 (gan trung tinh)
   | Nhiet do: 27.94 °C
   | Do am dat: 43.0 %
   ...
   Da POST ban ghi len may chu.
   ```
   + chuông "ok" và LED đổi màu theo nhóm pH
     (đỏ = axit, xanh lá = gần trung tính, xanh dương = kiềm).
4. Có lệnh từ dashboard? Nhấn nút `START_MEASURE` trên dashboard → S3 in
   `== LENH XUONG THIET BI ==` rồi chuyển lệnh xuống bo đo bằng UART.

## Kiểm tra độ bền mất mạng (đề xuất J)

- Rút Wi-Fi (tắt router/tắt hotspot): S3 in `MAT KET NOI!` và lưu đệm các bản ghi.
- Bật lại Wi-Fi: in `Da ket noi lai Wi-Fi!` và `Da flush N ban ghi dem.` —
  server nhận đủ bản ghi vừa mất mạng.
