# HƯỚNG DẪN NẠP FIRMWARE CHO 2 BO — SMART SOIL ADVISOR

Nhóm 6 — 71ITNW30403 · Trường Đại học Văn Lang
Gói nạp này gộp sẵn **mọi thứ cần nạp cho 2 bo**: file chương trình MicroPython của từng bo,
2 file hệ điều hành MicroPython (`.bin`) đã tải về sẵn, file cấu hình Wi-Fi mẫu và checklist kiểm tra.

## TÓM TẮT NHANH (cho người bận — chi tiết ở các bước dưới)

1. Cài **Thonny** (thonny.org) và Python ≥ 3.10.
2. Nạp `.bin` vào từng bo: bo đo dùng `ESP32_GENERIC-…bin`, bo S3 dùng `ESP32_GENERIC_S3-…bin`
   (Thonny → Tools → Options → Interpreter → **Install or update firmware**).
3. Sửa `02_esp32s3_combo/wifi_config.py`: SSID/mật khẩu Wi-Fi (2.4 GHz) + IP laptop chạy server.
4. Nạp file chương trình vào từng bo (`main.py` cho bo đo; 3 file cho bo S3).
5. Nối dây UART chéo giữa 2 bo + **GND chung** (bảng ở Bước 4).
6. Nhấn nút **BOOT** trên bo đo → ~11 giây → kết quả hiện trên bo S3, LED đổi màu, bản ghi POST lên server.

> ⚠️ **Quy tắc vàng:** mỗi bo chỉ nạp đúng file trong thư mục của nó — 2 bo dùng chip khác nhau
> (ESP32 và ESP32-S3), nạp nhầm sẽ không chạy.

---

## A. Trong gói nạp có gì

```
flash/
├── HUONG_DAN_NAP_FIRMWARE.md        ← file hướng dẫn này
├── 01_esp32_bo_do/
│   ├── main.py                      ← nạp vào BO ĐO (ESP32 DevKit 38 chân)
│   └── KIEM_TRA_SAU_NAP.md          ← checklist 1 phút sau khi nạp bo đo
├── 02_esp32s3_combo/
│   ├── main.py                      ← nạp vào BO GIAO DIỆN (ESP32-S3 Combo)
│   ├── display_st7789.py            ← driver màn hình ST7789 (nạp cùng)
│   ├── wifi_config.py               ← ⚠️ PHẢI SỬA Wi-Fi/Server TRƯỚC KHI NẠP
│   └── KIEM_TRA_SAU_NAP.md          ← checklist 1 phút sau khi nạp bo S3
└── firmware_micropython/
    ├── ESP32_GENERIC-20260824-v1.29.0.bin      ← "hệ điều hành" MicroPython cho BO ĐO
    └── ESP32_GENERIC_S3-20260824-v1.29.0.bin   ← "hệ điều hành" MicroPython cho BO S3
```

- Phiên bản MicroPython: **v1.29.0 (2026-08-24)** — bản ổn định mới nhất, tải từ
  `micropython.org/download/ESP32_GENERIC/` và `micropython.org/download/ESP32_GENERIC_S3/`.
  Bản S3 này tự dò PSRAM lúc khởi động, dùng được cho hầu hết bo S3 (nếu bo của nhóm có
  Octal PSRAM và boot lỗi, xem mục J).
- Tổng thời gian làm cả 2 bo: khoảng **20–30 phút** (nạp .bin lần đầu lâu nhất).
- File tạo tự động trên flash của bo (không cần nạp): `cal.json` (bo đo — hiệu chuẩn) và
  `buffer.txt` (bo S3 — đệm offline).

## B. Vai trò 2 bo (theo Phiếu đề xuất mục D)

| Bo | File cần nạp | Nhiệm vụ |
| --- | --- | --- |
| **Bo đo** — ESP32 DevKit 38 chân | `01_esp32_bo_do/main.py` (1 file) | Đo pH qua ADS1115, nhiệt độ DS18B20, độ ẩm GPIO34; cửa sổ đo 10 s @ 10 Hz, trích 8 đặc trưng ML; hiệu chuẩn 2 điểm; nút BOOT đo thủ công; gửi JSON qua UART2 |
| **Bo giao diện** — ESP32-S3 Combo | `02_esp32s3_combo/` (3 file) | Nhận bản ghi UART, hiển thị LCD/LED/chuông, kết nối Wi-Fi, POST bản ghi lên server, GET lệnh từ dashboard, lưu đệm khi mất mạng |

```
[Cảm biến pH + độ ẩm + nhiệt độ] → BO ĐO (flash/01) ──UART 115200──> BO S3 (flash/02) ──Wi-Fi/HTTP──> Server FastAPI → Dashboard
```

---

## C. Bước 0 — Chuẩn bị (một lần, ~10 phút)

### C.1 Dụng cụ

| Cần | Số lượng | Ghi chú |
| --- | --- | --- |
| ESP32 DevKit 38 chân | 1 | bo đo |
| ESP32-S3 Combo | 1 | bo giao diện |
| Dây USB đúng đầu | 2 | DevKit thường là micro-USB/USB-C; một số dây chỉ sạc không truyền dữ liệu — dùng dây dữ liệu |
| Laptop chạy server | 1 | Python ≥ 3.10 |
| ADS1115, DS18B20 + điện trở 4.7 kΩ, cảm biến độ ẩm đất, PH-4502C | mỗi loại 1 | phần đo của bo đo |
| Dây nối đực–đực/nữ–nữ | ~15 | nối cảm biến + UART |

### C.2 Cài phần mềm

1. **Python ≥ 3.10**: tải tại `python.org/downloads`. Trên Windows nhớ tick
   **Add python.exe to PATH** khi cài. Kiểm tra: mở Terminal/CMD gõ `python --version`.
2. **Thonny** (IDE MicroPython, khuyên dùng): tải tại `thonny.org` và cài.
3. (Tuỳ chọn, dùng dòng lệnh) **esptool + mpremote**:
   ```
   python -m pip install esptool mpremote
   ```

### C.3 Xác định cổng USB của từng bo

Cắm 1 bo vào laptop (chỉ cắm MỘT bo lúc đầu để khỏi nhầm), tìm cổng:

| Hệ điều hành | Cách xem | Tên cổng thường gặp |
| --- | --- | --- |
| Windows | Device Manager → **Ports (COM & LPT)** | `COM3`, `COM5`, … (CP210x/CH340) |
| Linux | `ls /dev/ttyUSB* /dev/ttyACM*` | `/dev/ttyUSB0` (bo đo), `/dev/ttyACM0` (bo S3 USB native) |
| macOS | `ls /dev/cu.usb*` | `/dev/cu.usbserial-…`, `/dev/cu.usbmodem…` |

Mẹo: rút bo ra/cắm lại — cổng mới xuất hiện chính là bo đó. Dán nhãn 2 bo để tránh nhầm.

### C.4 Driver USB-UART (chỉ khi không thấy cổng)

| Chip trên bo | Driver | Tải từ |
| --- | --- | --- |
| CP2102 / CP210x | Silicon Labs CP210x VCP | silabs.com |
| CH340 / CH343 | WCH USB driver | wch-ic.com (hoặc gói zhudao/drivers trên Windows Update) |
| Bo S3 dùng USB native (USB-JTAG/CDC) | thường Windows 10/11 tự nhận | — |

---

## D. Bước 1 — Nạp MicroPython (.bin) cho từng bo

> Làm **MỘT LẦN** cho mỗi bo. File `.bin` là "hệ điều hành"; file `main.py` là "chương trình"
> chạy trên nó. Sau này sửa chương trình chỉ cần nạp lại `main.py`, không đụng đến `.bin`.

### Cách 1 — Bằng Thonny (khuyên dùng, không cần gõ lệnh)

**Với BO ĐO (thư mục `01_esp32_bo_do/`):**

1. Cắm bo đo, xác định cổng (C.3).
2. Mở Thonny → **Tools → Options… → Interpreter**:
   - Interpreter: chọn **MicroPython (ESP32)**.
   - Port: chọn đúng cổng của bo đo.
   - Bấm đường dẫn **"Install or update firmware"** phía dưới.
3. Trong hộp thoại:
   - Port: cổng của bo đo.
   - Firmware source: **Local binary file** → chọn
     `flash/firmware_micropython/ESP32_GENERIC-20260824-v1.29.0.bin`.
   - Tick **"Erase flash before installing"** → chọn *Yes, erase all data*
     (xóa sạch flash lần đầu để loại bỏ firmware cũ của bo).
4. **Install** → chờ 1–2 phút tới khi báo hoàn tất.
5. Bấm nút **Stop/Restart** (hoặc Ctrl+F2): khung Shell phải in dòng kiểu
   `MicroPython v1.29.0 on 2026-08-24; ESP32 module with ESP32` và dấu nhắc `>>>`.

**Với BO S3 (thư mục `02_esp32s3_combo/`):** làm y hệt, khác 3 điểm:
- Firmware: `ESP32_GENERIC_S3-20260824-v1.29.0.bin`.
- Interpreter: **MicroPython (ESP32)** vẫn dùng được; nếu Thonny của bạn có mục
  **MicroPython (generic)** thì chọn mục đó cũng tương đương.
- Bo S3 nhiều khi hiện ra **cổng mới** sau khi nạp (USB native: `ttyACM0`/USB-JTAG thay vì
  USB-UART) — chọn lại Port trong Thonny rồi mới bấm Stop/Restart.

Shell bo S3 cũng phải in `MicroPython v1.29.0 …; ESP32S3 module with ESP32S3` và `>>>`.

### Cách 2 — Bằng esptool (dòng lệnh, khi Thonny không nhận bo)

```
# BO ĐO (ESP32) — ví dụ cổng COM3 (Linux/macOS thay /dev/ttyUSB0):
python -m esptool --port COM3 erase_flash
python -m esptool --port COM3 --baud 460800 write_flash 0x1000 ESP32_GENERIC-20260824-v1.29.0.bin

# BO S3 — ví dụ cổng COM5:
python -m esptool --port COM5 erase_flash
python -m esptool --port COM5 --baud 460800 write_flash 0x0 ESP32_GENERIC_S3-20260824-v1.29.0.bin
```

Lưu ý quan trọng:
- **Địa chỉ flash khác nhau**: bo đo (ESP32) nạp tại `0x1000`, bo S3 nạp tại `0x0` —
  đúng như hướng dẫn chính thức trên từng trang tải của micropython.org.
- Lỗi `Connecting…_____` (không kết nối được): **giữ nút BOOT trên bo**, bấm nhả nút
  RST/EN, thả BOOT, chạy lại lệnh. (Bo DevKit thường tự vào chế độ nạp, không cần giữ.)
- Nạp lỗi giữa chừng: bỏ `--baud 460800` (flash tốc độ chậm hơn nhưng chắc hơn).

---

## E. Bước 2 — Sửa `wifi_config.py` của bo S3 (TRƯỚC khi nạp file chương trình)

Mở `flash/02_esp32s3_combo/wifi_config.py` bằng trình soạn thảo (Thonny cũng được) và điền 3 dòng:

| Tham số | Điền gì | Ví dụ |
| --- | --- | --- |
| `WIFI_SSID` | Tên Wi-Fi nhà/nhóm — **băng tần 2.4 GHz** (ESP32-S3 không bắt được 5 GHz!) | `"VanLang-Lab"` |
| `WIFI_PASSWORD` | Mật khẩu Wi-Fi | `"pass1234"` |
| `SERVER_URL` | Địa chỉ laptop chạy server FastAPI: `http://<IP-laptop>:8000` | `"http://192.168.1.50:8000"` |

- Tìm IP laptop: Windows mở CMD gõ `ipconfig` (mục *IPv4 Address*); macOS/Linux gõ
  `ifconfig` hoặc `ip -4 addr`. Thấy `192.168.1.50` → `SERVER_URL = "http://192.168.1.50:8000"`.
- IP laptop có thể đổi sau khi chuyển mạng — sửa và nạp lại file này là xong.
- Tường lửa laptop phải **cho phép cổng 8000** (hộp thoại Windows hiện lần đầu chạy
  `uvicorn` thì bấm Allow; chi tiết README.md mục 4.1).
- `DEVICE_ID` giữ nguyên `ESP32_S3_COMBO_01` (chỉ đổi khi nhóm dùng nhiều bộ);
  `TZ_OFFSET_H = 7` là múi giờ Việt Nam — giữ nguyên.
- Chưa biết IP laptop chạy server? Điền Wi-Fi trước, còn `SERVER_URL` sửa lại sau
  (nạp lại đúng file này). Nếu nạp nguyên file mẫu chưa sửa: bo vẫn chạy, tự vào
  chế độ offline và lưu đệm `buffer.txt` — không nguy hiểm.

---

## F. Bước 3 — Nạp file chương trình vào từng bo

### Cách 1 — Bằng Thonny

**BO ĐO (1 file):**
1. Kết nối Thonny tới bo đo (Interpreter + Port như Bước 1).
2. **File → Open…** → chọn `flash/01_esp32_bo_do/main.py` (mở trên *This computer*).
3. **File → Save as…** → đổi nơi lưu thành **MicroPython device** → tên file giữ `main.py` → OK.
4. Ctrl+D (soft reboot) — banner chương trình in ra Shell là thành công.

**BO S3 (3 file — nạp ĐỦ cả 3):**
Làm như trên với từng file trong `flash/02_esp32s3_combo/`:
1. `main.py` → lưu thành `main.py`
2. `display_st7789.py` → lưu thành `display_st7789.py`
3. `wifi_config.py` (**bản đã sửa ở Bước 2**) → lưu thành `wifi_config.py`

> Nếu quên `wifi_config.py`: bo in cảnh báo `CANH BAO: chua co wifi_config.py` và không
> có Wi-Fi. Nạp thêm là xong.

### Cách 2 — Bằng mpremote (dòng lệnh, tương đương)

```
# BO ĐO (cổng COM3):
python -m mpremote --port COM3 cp flash/01_esp32_bo_do/main.py :main.py

# BO S3 (cổng COM5):
python -m mpremote --port COM5 cp flash/02_esp32s3_combo/main.py :main.py
python -m mpremote --port COM5 cp flash/02_esp32s3_combo/display_st7789.py :display_st7789.py
python -m mpremote --port COM5 cp flash/02_esp32s3_combo/wifi_config.py :wifi_config.py
```

Kiểm tra file đã nằm trên bo: Thonny → **View → Files** → khung *MicroPython device*
(thấy `main.py`, `display_st7789.py`, `wifi_config.py`), hoặc
`python -m mpremote --port COM5 fs ls`.

---

## G. Bước 4 — Nối dây phần cứng

> ⚠️ **An toàn (cam kết đề xuất):** toàn hệ thống chạy 3.3 V lấy từ cổng USB —
> **tuyệt đối không cắm 220 V trực tiếp vào bo/module**. GND của nguồn, PH-4502C,
> ADS1115 và cả 2 bo phải **nối chung**.

### G.1 Bo đo — ESP32 DevKit 38 chân (giống README.md mục 3.1)

| Chân bo đo | Nối tới | Ghi chú |
| --- | --- | --- |
| GPIO34 | AOUT cảm biến độ ẩm đất | ADC 12 bit (chân chỉ đọc) |
| GPIO4 | DQ của DS18B20 | điện trở **4.7 kΩ** kéo lên 3.3 V |
| GPIO21 (SDA) / GPIO22 (SCL) | SDA/SCL của ADS1115 | module ADS thường có sẵn trở kéo I2C |
| GPIO17 (TX2) | **GPIO17 của bo S3** (UART_RX) | UART2 115200 |
| GPIO16 (RX2) | **GPIO18 của bo S3** (UART_TX) | UART2 115200 |
| 3V3 / GND | VDD/GND các module | chỉ 3.3 V |

Điện cực pH (PH-4502C) → **AIN0 của ADS1115**; dải đo ±4.096 V, địa chỉ `0x48`.

### G.2 UART chéo giữa 2 bo (theo cấu hình mặc định trong code)

| Từ bo đo | Đến bo S3 | Đường dữ liệu |
| --- | --- | --- |
| GPIO17 (TX2) | GPIO17 (UART_RX của S3) | bản ghi JSON `RESULT/STATUS/CAL` từ bo đo |
| GPIO16 (RX2) | GPIO18 (UART_TX của S3) | lệnh `CMD` từ dashboard xuống bo đo |
| GND | GND | **bắt buộc** — thiếu GND chung là JSON lỗi rác |

Nếu nhóm đổi chân UART trên bo S3 (khối `CAU HINH` đầu `main.py` của S3) thì nối
dây theo cấu hình mới — TX của bo nào luôn nối vào RX của bo kia.

### G.3 Ngoại vi trên bo S3 — sửa khối `CAU HINH` đầu `main.py` theo bo thực tế

| Tham số | Mặc định | Khi nào sửa |
| --- | --- | --- |
| `UART_ID / UART_TX / UART_RX` | 1 / 18 / 17 | bo S3 của nhóm có chân UART khác → sửa + nối lại dây |
| `LED_NP_PIN` | 48 | bo không có WS2812 hoặc ở chân khác → sửa/đặt `None` |
| `BUZZER_PIN` | `None` | có buzzer → điền chân PWM; không có thì để `None` (dashboard có web TTS đọc lời giải thích) |
| `DISPLAY_DRIVER` | `"none"` | `"none"` = in ra REPL, chạy được mọi bo; khi biết chính xác chân màn hình ST7789 → đổi `"st7789"` và sửa `ST7789_CFG` (sck/mosi/dc/rst/cs/w/h) |

---

## H. Bước 5 — Cấp nguồn và kiểm tra nhanh

1. **Cắm bo đo trước** (nó đo độc lập được). Thonny nối bo đo → Shell phải in banner:
   `=== HE THONG DO AM DAT - NHIET DO - PH (SMART SOIL ADVISOR) ===`, có dòng
   `I2C devices: ['0x48']` và `So cam bien DS18B20 tim thay: 1`.
   Chi tiết từng dòng: `01_esp32_bo_do/KIEM_TRA_SAU_NAP.md`.
2. **Cắm bo S3**: Shell in `=== SMART SOIL ADVISOR — ESP32-S3 COMBO ===` rồi
   `Wi-Fi da ket noi, IP: …`. Chi tiết: `02_esp32s3_combo/KIEM_TRA_SAU_NAP.md`.
3. **Đo thử liên thông 2 bo**: nhấn nút **BOOT** trên bo đo → chờ ~11 giây
   (10 s cửa sổ đo + phụ):
   - Bo đo in khối kết quả (`Mau: AUTO-001 | Do am … pH (baseline) …`).
   - Bo S3 in `== KET QUA DO MOI ==`, phát chuông "ok", LED đổi màu
     (đỏ = axit < 6.5, xanh lá = gần trung tính 6.5–7.5, xanh dương = kiềm > 7.5),
     rồi `Da POST ban ghi len may chu.` nếu có server.
4. **Kiểm tra trên máy chủ**: mở dashboard (tab Tổng quan) hoặc
   `http://<IP-server>:8000/api/records?limit=1` — thấy bản ghi mới nhất khớp mã mẫu.
5. Chưa chạy server ở nhà? Bo vẫn đo bình thường — S3 lưu đệm `buffer.txt`
   (tối đa 200 bản ghi) và tự flush lên server khi có mạng lại.

## I. Bước 6 — Hiệu chuẩn 2 điểm trên máy thật (đề xuất F5)

Lệnh hiệu chuẩn gửi từ **Thonny shell của BO ĐO** (dashboard không có nút CAL —
theo đúng bảng lệnh README mục 8):

1. Thonny nối vào bo đo → bấm **Stop** (Ctrl+C) để dừng chương trình → dấu nhắc `>>>`.
2. Nhúng điện cực vào **dung dịch đệm pH 4.01**, chờ ~1 phút cho ổn định, gõ:
   ```python
   xu_ly_lenh({"type":"CMD","cmd":"CAL_POINT","args":{"point":"A","ph":4.01}})
   ```
   → bo đo cửa sổ đo ngắn 5 s (giữ nguyên điện cực trong đệm) và in
   `(True, "diem A = pH 4.010 @ 3.xxxxx V …")`.
3. Rửa điện cực bằng nước cất, thấm khô → nhúng vào **đệm pH 6.86**:
   ```python
   xu_ly_lenh({"type":"CMD","cmd":"CAL_POINT","args":{"point":"B","ph":6.86}})
   ```
4. Lưu hệ số vào flash (tạo `cal.json`, giữ sau reset):
   ```python
   xu_ly_lenh({"type":"CMD","cmd":"CAL_SAVE","args":{}})
   ```
5. Ctrl+D chạy lại chương trình — banner cho thấy hệ số mới. Kiểm tra UART:
   `xu_ly_lenh({"type":"CMD","cmd":"PING","args":{}})` → bo S3 in `PING: OK`.
6. **Hợp lý hay không?** Điện cực/module loại này thường đổi ~0.15–0.2 V mỗi đơn vị pH,
   nên slope (`|ΔpH/ΔV|`) thường cỡ **5–8 pH/V**. Hai điểm của nhóm gốc chỉ cách nhau
   ~0.009 V (slope ~337) — nhiều khả năng 2 lần đo dính trùng; nếu hiệu chuẩn lại ra
   slope cỡ hàng trăm, rửa điện cực, chờ ổn định rồi làm lại 2 điểm.

## J. Sự cố thường gặp khi nạp

| Hiện tượng | Nguyên nhân / cách xử lý |
| --- | --- |
| Không thấy cổng COM nào | Thiếu driver USB-UART (C.4); thử dây USB khác (dây chỉ sạc không có đường dữ liệu) |
| `Connecting…_____` không nối được | Giữ nút BOOT, bấm-nhả RST/EN, chạy lệnh lại; hạ `--baud` xuống 115200 |
| Nạp xong nhưng boot `A fatal error occurred` / reset liên tục | Sai biến thể .bin (bo S3 có Octal PSRAM cần bản `spiram-oct` — tải từ micropython.org/download/ESP32_GENERIC_S3/) |
| `write_flash` fail giữa chừng | Bỏ `--baud 460800`; erase_flash rồi nạp lại |
| Thonny không có mục "MicroPython device" khi Save as | Chưa chọn đúng Interpreter + Port (Tools → Options → Interpreter) |
| Bo S3 in `CANH BAO: chua co wifi_config.py` | Chưa nạp đủ 3 file — nạp lại `wifi_config.py` (Bước 3) |
| `Wi-Fi da ket noi` không xuất hiện | Wi-Fi phải 2.4 GHz; kiểm SSID/mật khẩu; bo xa router; vẫn offline thì hệ thống vẫn đo + lưu đệm |
| Bo đo in `Canh bao: Khong tim thay ADS1115` | Banner `I2C devices: []` → kiểm dây SDA/SCL, GND chung, địa chỉ 0x48 |
| Nhầm 2 bo khi cắm cùng lúc | Rút 1 bo, hoặc xem banner: bo đo in `Device: ESP32_MEASURE_01`, bo S3 in `ESP32-S3 COMBO` |
| Shell không hiện dấu tiếng Việt | Bật encoding UTF-8 trong Thonny |

## K. Bảng lệnh nhanh (cheatsheet)

| Việc | Lệnh |
| --- | --- |
| Nạp hệ điều hành bo đo | `python -m esptool --port COMx erase_flash` rồi `python -m esptool --port COMx --baud 460800 write_flash 0x1000 ESP32_GENERIC-20260824-v1.29.0.bin` |
| Nạp hệ điều hành bo S3 | như trên với `0x0` và `ESP32_GENERIC_S3-20260824-v1.29.0.bin` |
| Copy file vào bo | `python -m mpremote --port COMx cp <file-may> :<ten-tren-bo>` |
| Xem file trên bo | `python -m mpremote --port COMx fs ls` |
| Khởi động lại bo | `python -m mpremote --port COMx reset` (hoặc Ctrl+D trong Thonny) |
| Hiệu chuẩn điểm A/B | `xu_ly_lenh({"type":"CMD","cmd":"CAL_POINT","args":{"point":"A","ph":4.01}})` |
| Lưu hiệu chuẩn | `xu_ly_lenh({"type":"CMD","cmd":"CAL_SAVE","args":{}})` |
| Xóa hiệu chuẩn (về mặc định mã) | `xu_ly_lenh({"type":"CMD","cmd":"CAL_CLEAR","args":{}})` |
| Đặt mã mẫu (đo tự động bằng BOOT) | từ dashboard: nút `SET_SAMPLE_ID` |

## L. Nạp xong rồi — việc tiếp theo

1. Chạy server + dashboard trên laptop: README.md **mục 4.1** (`uvicorn server.main:app`
   + `streamlit run dashboard/app.py`); điền `LLM_API_KEY` trong `server/.env` để bật
   AI giải thích tiếng Việt (README.md mục 6).
2. Hiệu chuẩn lại trên máy thật (Bước 6 ở trên) trước khi thu dữ liệu.
3. Thu dữ liệu thật ≥ 25 mẫu × 20 lần rồi huấn luyện lại: README.md **mục 7**
   — số liệu trong `ml/results/` hiện tại chỉ tính trên bộ fixture giả lập,
   **không dùng cho báo cáo**.
