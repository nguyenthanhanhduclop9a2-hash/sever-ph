# ==========================================================
# SMART SOIL ADVISOR — FIRMWARE BO GIAO DIEN (ESP32-S3 Combo)
# Vai tro (theo de xuat muc D2): giao dien, LED, loa, Wi-Fi
# ==========================================================
# Chuc nang:
#   1. Nhan ban ghi JSON tu bo do qua UART (protocol PROTOCOL.md).
#   2. Hien thi ket qua tren man hinh ST7789 (neu co) — chu khong dau
#      vi font LCD 8x8 chi ho tro ASCII (gioi han phan cung, xem PROTOCOL.md muc 5).
#   3. LED WS2812 bao nhom pH: axit = do, gan trung tinh = xanh la, kiem = xanh duong;
#      cac che do hieu ung: off / solid / blink / rainbow (lenh SET_LED_MODE).
#   4. Buzzer phat chuong bao (boot / co ban ghi moi / loi / mat ket noi).
#      Thong bao tieng Viet day du: dashboard web TTS vi-VN (phuong an du phong
#      theo de xuat muc J neu loa tich hop khong ho tro TTS).
#   5. Wi-Fi: POST ban ghi len FastAPI; GET lenh tu dashboard dinh ky;
#      MAT KET NOI -> luu dem vao buffer.txt, thu lai khi co mang
#      (phuong an "luu dem du lieu" theo de xuat muc J).
# Chen chan duoi day la CAU HINH — sua theo bo thuc te cua nhom.
# ==========================================================

import json
import time
from machine import Pin, UART, PWM

try:
    import network
except ImportError:
    network = None

try:
    import requests as http_lib          # MicroPython >= 1.20
except ImportError:
    try:
        import urequests as http_lib     # ban cu
    except ImportError:
        http_lib = None

try:
    import ntptime
except ImportError:
    ntptime = None

# ==========================================
# 1. CAU HINH — SUA THEO BO THUC TE
# ==========================================
try:
    from wifi_config import WIFI_SSID, WIFI_PASSWORD, SERVER_URL, DEVICE_ID, TZ_OFFSET_H
except ImportError:
    print("CANH BAO: chua co wifi_config.py — sao chep wifi_config.example.py roi dien thong tin!")
    WIFI_SSID, WIFI_PASSWORD = "SSID", "PASS"
    SERVER_URL, DEVICE_ID, TZ_OFFSET_H = "http://192.168.1.100:8000", "ESP32_S3_COMBO_01", 7

FIRMWARE_VERSION = "s3combo v1.0"

# UART nhan du lieu tu bo do ESP32 (bo do: TX2=GPIO17 -> RX nay)
UART_ID = 1
UART_TX = 18      # GPIO18 -> RX2 cua bo do (neu can gui lenh nguoc)
UART_RX = 17      # GPIO17 <- TX2 cua bo do
UART_BAUD = 115200

# LED WS2812 (neopixel). Dat None neu bo khong co.
LED_NP_PIN = 48
LED_NP_COUNT = 1

# Buzzer/loa chan PWM. Dat None neu khong co (dashboard se doc bang web TTS).
BUZZER_PIN = None

# Man hinh: "none" (an toan, in ra REPL) hoac "st7789" (diend chan duoi)
DISPLAY_DRIVER = "none"
ST7789_CFG = dict(spi_id=1, sck=36, mosi=35, dc=37, rst=38, cs=39, bl=None,
                  w=240, h=240, baud=40_000_000)

# Mang
WIFI_TIMEOUT_S = 25
POLL_COMMAND_S = 5      # chu ky poll lenh + flush dem
MAX_BUFFER_RECORDS = 200

# ==========================================
# 2. KHOI TAO PHAN CUNG
# ==========================================
uart = UART(UART_ID, baudrate=UART_BAUD, tx=UART_TX, rx=UART_RX, rxbuf=1024)

led_np = None
led_mode = "solid"
try:
    if LED_NP_PIN is not None:
        import neopixel
        led_np = neopixel.NeoPixel(Pin(LED_NP_PIN), LED_NP_COUNT)
except (ImportError, Exception) as e:
    print("LED WS2812 khong kha dung:", e)

buzzer = None
if BUZZER_PIN is not None:
    buzzer = PWM(Pin(BUZZER_PIN), freq=1000, duty_u16=0)

man_hinh = None
if DISPLAY_DRIVER == "st7789":
    try:
        from display_st7789 import ST7789, color565
        man_hinh = ST7789(**ST7789_CFG)
    except Exception as e:
        print("Khong khoi tao duoc ST7789, ve sang che do REPL:", e)
        man_hinh = None

# ==========================================
# 3. TIEN ICH TIENG VIET & THOI GIAN
# ==========================================
_BANG_BO_DAU = {
    "à": "a", "á": "a", "ạ": "a", "ả": "a", "ã": "a", "ă": "a", "ằ": "a", "ắ": "a",
    "ặ": "a", "ẳ": "a", "ẵ": "a", "â": "a", "ầ": "a", "ấ": "a", "ậ": "a", "ẩ": "a", "ẫ": "a",
    "đ": "d",
    "è": "e", "é": "e", "ẹ": "e", "ẻ": "e", "ẽ": "e", "ê": "e", "ề": "e", "ế": "e",
    "ệ": "e", "ể": "e", "ễ": "e",
    "ì": "i", "í": "i", "ị": "i", "ỉ": "i", "ĩ": "i",
    "ò": "o", "ó": "o", "ọ": "o", "ỏ": "o", "õ": "o", "ô": "o", "ồ": "o", "ố": "o",
    "ộ": "o", "ổ": "o", "ỗ": "o", "ơ": "o", "ờ": "o", "ớ": "o", "ợ": "o", "ở": "o", "ỡ": "o",
    "ù": "u", "ú": "u", "ụ": "u", "ủ": "u", "ũ": "u", "ư": "u", "ừ": "u", "ứ": "u",
    "ự": "u", "ử": "u", "ữ": "u",
    "ỳ": "y", "ý": "y", "ỵ": "y", "ỷ": "y", "ỹ": "y",
    "À": "A", "Á": "A", "Ạ": "A", "Ả": "A", "Ã": "A", "Ă": "A", "Ằ": "A", "Ắ": "A",
    "Ặ": "A", "Ẳ": "A", "Ẵ": "A", "Â": "A", "Ầ": "A", "Ấ": "A", "Ậ": "A", "Ẩ": "A", "Ẫ": "A",
    "Đ": "D",
    "È": "E", "É": "E", "Ẹ": "E", "Ẻ": "E", "Ẽ": "E", "Ê": "E", "Ề": "E", "Ế": "E",
    "Ệ": "E", "Ể": "E", "Ễ": "E",
    "Ì": "I", "Í": "I", "Ị": "I", "Ỉ": "I", "Ĩ": "I",
    "Ò": "O", "Ó": "O", "Ọ": "O", "Ỏ": "O", "Õ": "O", "Ô": "O", "Ồ": "O", "Ố": "O",
    "Ộ": "O", "Ổ": "O", "Ỗ": "O", "Ơ": "O", "Ờ": "O", "Ớ": "O", "Ợ": "O", "Ở": "O", "Ỡ": "O",
    "Ù": "U", "Ú": "U", "Ụ": "U", "Ủ": "U", "Ũ": "U", "Ư": "U", "Ừ": "U", "Ứ": "U",
    "Ự": "U", "Ử": "U", "Ữ": "U",
    "Ỳ": "Y", "Ý": "Y", "Ỵ": "Y", "Ỷ": "Y", "Ỹ": "Y",
}


def bo_dau(chuoi):
    """Bo dau tieng Viet de ve len LCD font 8x8 ASCII (gioi han phan cung)."""
    return "".join(_BANG_BO_DAU.get(ch, ch) for ch in str(chuoi))


def gio_hien_tai():
    """Tra (gio, phut, giay) mui gio VN neu da dong bo NTP, nguoc lai (—, —, —)."""
    try:
        t = time.localtime(time.time() + TZ_OFFSET_H * 3600)
        if t[0] < 2024:
            return None
        return (t[3], t[4], t[5])
    except Exception:
        return None


# ==========================================
# 4. LED, BUZZER, MAN HINH
# ==========================================
MAU_NHOM = {"axit": (255, 40, 40), "gần trung tính": (40, 220, 70), "kiềm": (40, 90, 255)}
MAU_LOI = (255, 140, 0)
MAU_OFFLINE = (180, 60, 200)
MAU_OFF = (0, 0, 0)
MAU_CAU_VONG = [(255, 0, 0), (255, 140, 0), (255, 220, 0), (0, 220, 60),
                (0, 120, 255), (120, 0, 255), (255, 0, 150)]


def led_dat(mau):
    if led_np is not None:
        led_np[0] = mau
        led_np.write()


def led_tick(nhom=None, online=True, dem_vong=0):
    """Cap nhat LED theo che do hien tai (goi moi vong lap chinh)."""
    if led_np is None:
        return
    giay = time.ticks_ms() // 1000
    if not online:
        # mat ket noi: nhap nhay cham
        led_dat(MAU_OFFLINE if giay % 2 == 0 else MAU_OFF)
        return
    if led_mode == "off":
        led_dat(MAU_OFF)
    elif led_mode == "solid":
        led_dat(MAU_NHOM.get(nhom, MAU_LOI) if nhom else MAU_CAU_VONG[0])
    elif led_mode == "blink":
        led_dat((MAU_NHOM.get(nhom, MAU_LOI) if nhom else (255, 255, 255)) if giay % 2 == 0 else MAU_OFF)
    elif led_mode == "rainbow":
        led_dat(MAU_CAU_VONG[(dem_vong // 8) % len(MAU_CAU_VONG)])


def bip(tan_so, ms):
    if buzzer is None:
        return
    buzzer.freq(max(tan_so, 1))
    buzzer.duty_u16(30000)
    time.sleep_ms(ms)
    buzzer.duty_u16(0)


def chuong(ten):
    if buzzer is None:
        return
    if ten == "boot":
        bip(880, 120); bip(1320, 150)
    elif ten == "ok":
        bip(1047, 90); bip(1319, 90); bip(1568, 140)
    elif ten == "loi":
        bip(220, 250); bip(180, 250)
    elif ten == "gui":
        bip(1568, 80)


def hien_thi(dong, tieu_de=None):
    """Ve danh sach dong len LCD (bo dau) va in ra REPL."""
    if man_hinh is not None:
        man_hinh.show_lines([bo_dau(d) for d in dong], title=bo_dau(tieu_de) if tieu_de else None)
    if tieu_de:
        print("== %s ==" % tieu_de)
    for d in dong:
        print("| " + str(d))


# ==========================================
# 5. WI-FI & HTTP
# ==========================================
wlan = None
online = False


def ket_noi_wifi():
    global wlan, online
    if network is None or http_lib is None:
        print("Khong co module network/requests — chay che do offline hoan toan.")
        return False
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print("Dang ket noi Wi-Fi:", WIFI_SSID)
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        bat_dau = time.ticks_ms()
        while not wlan.isconnected() and time.ticks_diff(time.ticks_ms(), bat_dau) < WIFI_TIMEOUT_S * 1000:
            time.sleep_ms(300)
    online = wlan.isconnected()
    if online:
        print("Wi-Fi da ket noi, IP:", wlan.ifconfig()[0])
        try:
            if ntptime is not None:
                ntptime.settime()   # gio UTC; hien thi da +7 o gio_hien_tai()
        except Exception as e:
            print("Khong dong bo NTP duoc (khong anh huong chuc nang):", e)
    else:
        print("KHONG ket noi duoc Wi-Fi — chay che do offline, luu dem du lieu.")
    return online


def http_post_json(path, obj, timeout_s=8):
    return http_lib.post(SERVER_URL + path, json=obj, timeout=timeout_s)


def http_get_json(path, timeout_s=8):
    return http_lib.get(SERVER_URL + path, timeout=timeout_s)


# ==========================================
# 6. DEM OFFLINE (buffer.txt) — phuong an J trong de xuat
# ==========================================
BUFFER_FILE = "buffer.txt"


def dem_luu(ban_ghi):
    try:
        with open(BUFFER_FILE, "a") as f:
            f.write(json.dumps(ban_ghi) + "\n")
    except OSError as e:
        print("Loi ghi dem:", e)


def dem_so_dong():
    try:
        with open(BUFFER_FILE, "r") as f:
            return sum(1 for _ in f)
    except OSError:
        return 0


def dem_flush():
    """Gui toan bo ban ghi dang dem; thanh cong thi xoa file."""
    so = dem_so_dong()
    if so == 0:
        return True
    con_lai = []
    try:
        with open(BUFFER_FILE, "r") as f:
            for dong in f:
                dong = dong.strip()
                if not dong:
                    continue
                try:
                    ban_ghi = json.loads(dong)
                    http_post_json("/api/records", ban_ghi)
                except Exception:
                    con_lai.append(dong)
    except OSError as e:
        print("Loi doc dem:", e)
        return False
    if con_lai:
        with open(BUFFER_FILE, "w") as f:
            f.write("\n".join(con_lai) + "\n")
        return False
    try:
        import os
        os.remove(BUFFER_FILE)
    except OSError:
        pass
    print("Da flush %d ban ghi dem." % so)
    return True


# ==========================================
# 7. UART NHAN BAN GHI / GUI LENH
# ==========================================
rx_buf = bytearray()


def uart_gui(msg):
    uart.write((json.dumps(msg) + "\n").encode("utf-8"))


def gui_lenh_thiet_bi(cmd, args=None):
    uart_gui({"type": "CMD", "cmd": cmd, "args": args or {}})
    hien_thi(["Da gui lenh:", bo_dau(cmd)], tieu_de="LENH XUONG THIET BI")


def uart_doc():
    """Doc UART non-blocking, tra ve danh sach message JSON."""
    global rx_buf
    ket_qua = []
    if uart.any():
        rx_buf += uart.read()
    while True:
        vi_tri = rx_buf.find(b"\n")
        if vi_tri < 0:
            if len(rx_buf) > 4096:
                rx_buf = bytearray()
            return ket_qua
        dong = bytes(rx_buf[:vi_tri]).strip()
        rx_buf = rx_buf[vi_tri + 1:]
        if not dong:
            continue
        try:
            ket_qua.append(json.loads(dong.decode("utf-8")))
        except (ValueError, UnicodeError):
            pass


def xu_ly_ban_ghi(ban_ghi):
    """RESULT tu bo do: hien thi + LED + chuong + gui (hoac luu dem)."""
    ph = ban_ghi.get("baseline_ph")
    nhom = ban_ghi.get("ph_group")
    gio = gio_hien_tai()
    dong = [
        "Mau: %s" % ban_ghi.get("sample_id", "?"),
        "pH: %s (%s)" % (ph if ph is not None else "—",
                         bo_dau(nhom) if nhom else "chua HN"),
        "Nhiet do: %s °C" % (ban_ghi.get("temperature_c") if ban_ghi.get("temperature_c") is not None else "—"),
        "Do am dat: %s %%" % ban_ghi.get("moisture_pct"),
        "Ondinh: %s s | std: %s V" % (ban_ghi.get("stabilization_time_s"), ban_ghi.get("adc_std")),
        "Gio: %02d:%02d:%02d" % gio if gio else "Gio: chua NTP",
    ]
    hien_thi(dong, tieu_de="KET QUA DO MOI")
    chuong("ok")
    if online:
        try:
            http_post_json("/api/records", ban_ghi)
            chuong("gui")
            print("Da POST ban ghi len may chu.")
        except Exception as e:
            print("POST loi -> luu dem:", e)
            dem_luu(ban_ghi)
    else:
        dem_luu(ban_ghi)
        print("Offline -> luu dem (tong: %d)" % dem_so_dong())


def xu_ly_uart_msg(msg):
    loai = msg.get("type")
    if loai == "RESULT":
        xu_ly_ban_ghi(msg.get("record", {}))
    elif loai == "STATUS":
        hien_thi(["code: %s" % msg.get("code"), str(msg.get("detail", ""))[:29]],
                 tieu_de="TRANG THAI BO DO")
        if msg.get("code") in ("SENSOR_ERROR", "I2C_ERROR", "DS_ERROR"):
            chuong("loi")
    elif loai == "ACK":
        hien_thi(["%s: %s" % (msg.get("cmd"), "OK" if msg.get("ok") else "LOI"),
                  str(msg.get("detail", ""))[:29]], tieu_de="PHAN HOI BO DO")


# ==========================================
# 8. POLL LENH TU MAY CHU (HTTP GET dinh ky — de xuat D2)
# ==========================================
LENH_BO_DO = ("START_MEASURE", "REPEAT_MEASURE", "AUTO_MEASURE", "SET_SAMPLE_ID",
              "CAL_POINT", "CAL_SAVE", "CAL_CLEAR", "PING")


def poll_lenh():
    try:
        phan_hoi = http_get_json("/api/commands/next?device_id=%s" % DEVICE_ID)
        if phan_hoi.status_code == 200:
            du_lieu = phan_hoi.json()
            phan_hoi.close()
            lenh = du_lieu.get("command")
            if lenh:
                cmd = lenh.get("cmd")
                args = lenh.get("args") or {}
                if cmd == "SET_LED_MODE":
                    global led_mode
                    if args.get("mode") in ("off", "solid", "blink", "rainbow"):
                        led_mode = args["mode"]
                        hien_thi(["Che do LED: " + led_mode], tieu_de="SET_LED_MODE")
                        chuong("ok")
                elif cmd in LENH_BO_DO:
                    gui_lenh_thiet_bi(cmd, args)
        else:
            phan_hoi.close()
    except Exception as e:
        print("Poll lenh loi:", e)


# ==========================================
# 9. VONG LAP CHINH
# ==========================================
print("=== SMART SOIL ADVISOR — ESP32-S3 COMBO ===")
print("Firmware:", FIRMWARE_VERSION, "| Server:", SERVER_URL)
hien_thi(["Dang khoi dong...", SERVER_URL[:29]], tieu_de="SMART SOIL ADVISOR")
chuong("boot")
ket_noi_wifi()
dem_flush()

lan_poll_cuoi = 0
dem_vong = 0
led_dat(MAU_OFF)

while True:
    try:
        dem_vong += 1

        # 1) Nhan du lieu tu bo do
        for msg in uart_doc():
            xu_ly_uart_msg(msg)

        # 2) Dinh ky: poll lenh + flush dem
        if time.ticks_diff(time.ticks_ms(), lan_poll_cuoi) >= POLL_COMMAND_S * 1000:
            lan_poll_cuoi = time.ticks_ms()
            if online:
                try:
                    poll_lenh()
                    dem_flush()
                except Exception as e:
                    print("Mang loi:", e)
                # kiem tra Wi-Fi roi mang
                if wlan is not None and not wlan.isconnected():
                    online = False
                    hien_thi(["MAT KET NOI!", "Do tiep tuc,", "du lieu duoc luu dem."],
                             tieu_de="TRANG THAI")
                    chuong("loi")
            else:
                # thu ket noi lai
                ket_noi_wifi()
                if online:
                    dem_flush()
                    hien_thi(["Da ket noi lai Wi-Fi!", "IP: %s" % wlan.ifconfig()[0][:26]],
                             tieu_de="TRANG THAI")
                    chuong("ok")

        # 3) LED theo trang thai
        led_tick(nhom=None, online=online, dem_vong=dem_vong)

        time.sleep_ms(50)

    except Exception as e:
        print("Loi vong lap chinh:", e)
        chuong("loi")
        time.sleep(2)
