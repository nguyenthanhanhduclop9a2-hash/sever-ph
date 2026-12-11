# ==========================================================
# SMART SOIL ADVISOR — FIRMWARE BO DO (ESP32 DevKit 38 chan)
# Bo: ESP32 DevKit 38 chân (vai trò: thu nhận & xử lý tín hiệu)
# Nguồn: nâng cấp từ esp32dahieuchuan.py (Nhóm 6 — 71ITNW30403)
# ==========================================================
# Chức năng:
#   1. Đo pH qua ADS1115 (I2C, AIN0), nhiệt độ DS18B20 (1-Wire),
#      độ ẩm đất qua ADC GPIO34 — kế thừa hoàn toàn file gốc.
#   2. Cửa sổ đo chuẩn 10 s @ 10 Hz, bỏ 3 s đầu (dò vừa tiếp xúc),
#      trích 8 đặc trưng cho mô hình ML (đề xuất mục F3):
#      điện áp TB, độ lệch chuẩn, min, max, biên độ,
#      nhiệt độ TB, độ dốc tín hiệu, thời gian ổn định.
#   3. Hiệu chuẩn tuyến tính 2 điểm (đề xuất mục F5), lưu flash cal.json.
#      Mặc định kế thừa hiệu chuẩn của nhóm: pH 7.0 -> 3.8354 V, pH 4.0 -> 3.8443 V.
#   4. Gửi bản ghi JSON qua UART2 sang ESP32-S3 Combo (protocol: PROTOCOL.md).
#   5. Nhận lệnh từ bo S3: START_MEASURE, REPEAT_MEASURE, SET_SAMPLE_ID,
#      CAL_POINT, CAL_SAVE, CAL_CLEAR, PING.
#   6. Nút BOOT (GPIO0) trên DevKit = bắt đầu đo thủ công khi không có lệnh.
# Lưu ý: chữ Serial có dấu UTF-8 (chọn UTF-8 trong Thonny/Serial Monitor).
# ==========================================================

from machine import Pin, ADC, I2C, UART
import onewire
import ds18x20
import json
import math
import os
import time

# ==========================================
# 0. CAU HINH CHUNG
# ==========================================
FIRMWARE_VERSION = "measure v1.0"
DEVICE_ID = "ESP32_MEASURE_01"

# UART2 noi sang ESP32-S3 Combo (chan native UART2 cua ESP32: RX2=16, TX2=17)
uart2 = UART(2, baudrate=115200, tx=17, rx=16, rxbuf=512)

# Nut BOOT tren DevKit (chan 0, nhan = muc thap)
btn_boot = Pin(0, Pin.IN, Pin.PULL_UP)

# Tham so cua so do (de xuat muc F2: 10 Hz x 10 giay)
WINDOW_S = 10.0        # do dai cua so do (giay)
RATE_HZ = 10.0         # tan so lay mau (Hz)
SKIP_S = 3.0           # bo N giay dau sau khi do vua tiep xuc mau (de xuat F3)
STABLE_STD_V = 0.003   # nguong do lech chuan (V) de coi la tin hieu on dinh
STABLE_WIN_N = 10      # so mau trong cua so truot kiem tra on dinh (1 giay)
CAL_WINDOW_S = 5.0     # cua so do ngan dung cho hieu chuan
MONITOR_PERIOD_S = 3.0 # chu ky in theo doi khi roi (khong gui RESULT)

# ==========================================
# 1. CAM BIEN DO AM DAT (GPIO 34)  — ke thua file goc
# ==========================================
soil_adc = ADC(Pin(34))
soil_adc.atten(ADC.ATTN_11DB)
soil_adc.width(ADC.WIDTH_12BIT)

# ==========================================
# 2. CAM BIEN NHIET DO DS18B20 (GPIO 4)  — ke thua file goc
# ==========================================
ds_pin = Pin(4)
ds_sensor = ds18x20.DS18X20(onewire.OneWire(ds_pin))
roms = ds_sensor.scan()

# ==========================================
# 3. I2C & ADS1115 CHO CAM BIEN PH (A0)  — ke thua file goc
# ==========================================
i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=100000)

ADS_ADDR = 0x48
REG_CONVERSION = 0x00
REG_CONFIG = 0x01
CONFIG_AIN0 = 0xC383

# ==========================================
# 4. HE SO HIEU CHUAN 2 DIEM (de xuat muc F5)
# ------------------------------------------
# Diem A va diem B: pH tham chieu <-> dien ap do duoc (V).
# Mac dinh ke thua ket qua hieu chuan cua nhom trong file goc:
#   pH 7.0 -> 3.8354 V  |  pH 4.0 -> 3.8443 V
# KHUYEN NGHI (theo de xuat): hieu chuan lai bang dem pH 4.01 va 6.86
# bang lenh CAL_POINT (xem README muc "Quy trinh hieu chuan").
# ==========================================
CAL_DEFAULT = {
    "confirmed": True,
    "A": {"ph": 7.0, "v": 3.8354},
    "B": {"ph": 4.0, "v": 3.8443},
}
CAL_FILE = "cal.json"

# He so do am dat — ke thua file goc (xem so ADC khi KHO / khi trong NUOC)
ADC_KHO = 2566
ADC_UOT = 1926

# ==========================================
# CAU TRUC DU LIEU LAM VIEC
# ==========================================
current_sample_id = None      # do SET_SAMPLE_ID / START_MEASURE dat
current_operator_id = "OP1"
auto_sample_counter = 0       # neu khong co sample_id -> AUTO-001, AUTO-002...
last_measure_args = None      # de REPEAT_MEASURE
cal = dict(CAL_DEFAULT)
rx_buf = bytearray()          # bo dem UART thu (non-blocking)
last_monitor_ms = 0


# ==========================================
# CAC HAM XU LY DU LIEU  — ke thua file goc
# ==========================================
def doc_trung_binh_soil(so_lan=5, tre_ms=50):
    tong = 0
    for _ in range(so_lan):
        tong += soil_adc.read()
        time.sleep_ms(tre_ms)
    return tong // so_lan


def tinh_do_am(adc_val):
    if ADC_KHO == ADC_UOT:
        return 0.0
    percent = (ADC_KHO - adc_val) * 100.0 / (ADC_KHO - ADC_UOT)
    if percent < 0.0:
        return 0.0
    if percent > 100.0:
        return 100.0
    return percent


def doc_ads1115_a0():
    i2c.writeto_mem(
        ADS_ADDR,
        REG_CONFIG,
        bytes([(CONFIG_AIN0 >> 8) & 0xFF, CONFIG_AIN0 & 0xFF])
    )
    time.sleep_ms(15)
    data = i2c.readfrom_mem(ADS_ADDR, REG_CONVERSION, 2)
    raw = (data[0] << 8) | data[1]
    if raw >= 32768:
        raw -= 65536
    voltage = raw * 4.096 / 32768.0
    return raw, voltage


def doc_dien_ap_ph_tb(so_lan=5, tre_ms=50):
    tong_v = 0.0
    for _ in range(so_lan):
        _, v = doc_ads1115_a0()
        tong_v += v
        time.sleep_ms(tre_ms)
    return tong_v / so_lan


def doc_nhiet_do():
    """Doc DS18B20, tra ve do C hoac None neu loi (ke thua xu ly OSError cua file goc)."""
    if len(roms) == 0:
        return None
    try:
        ds_sensor.convert_temp()
        time.sleep_ms(750)
        return ds_sensor.read_temp(roms[0])
    except OSError:
        return None


# ==========================================
# CAC HAM THONG KE & DAC TRUNG (8 dac trung — de xuat F3)
# ==========================================
def tinh_std(gia_tri):
    n = len(gia_tri)
    if n < 2:
        return 0.0
    tb = sum(gia_tri) / n
    ss = sum((x - tb) * (x - tb) for x in gia_tri)
    return math.sqrt(ss / (n - 1))


def tinh_do_doc(cac_mau):
    """Hoi quy tuyen tinh y = a*t + b; tra ve do doc a (V/s).
    cac_mau: danh sach (t_giay, dien_ap)."""
    n = len(cac_mau)
    if n < 2:
        return 0.0
    sx = sy = sxy = sxx = 0.0
    for t, v in cac_mau:
        sx += t
        sy += v
        sxy += t * v
        sxx += t * t
    mau = n * sxx - sx * sx
    if abs(mau) < 1e-12:
        return 0.0
    return (n * sxy - sx * sy) / mau


def ph_tu_dien_ap(voltage):
    """Baseline tuyen tinh 2 diem (de xuat F5): pH = phA + (v - vA)*(phB-phA)/(vB-vA).
    Tra ve None neu chua co hieu chuan hop le."""
    if not cal.get("confirmed"):
        return None
    pa, pb = cal.get("A"), cal.get("B")
    if not pa or not pb:
        return None
    if abs(pb["v"] - pa["v"]) < 1e-4:
        return None
    return pa["ph"] + (voltage - pa["v"]) * (pb["ph"] - pa["ph"]) / (pb["v"] - pa["v"])


def ph_nhom(ph):
    """Nhom pH theo nguong de xuat muc F1: axit / gan trung tinh / kiem."""
    if ph is None:
        return None
    if ph < 6.5:
        return "axit"
    if ph <= 7.5:
        return "gần trung tính"
    return "kiềm"


# ==========================================
# HIEU CHUAN 2 DIEM — luu flash cal.json
# ==========================================
def nap_hieu_chuan():
    global cal
    try:
        with open(CAL_FILE, "r") as f:
            du_lieu = json.load(f)
        if "A" in du_lieu and "B" in du_lieu:
            cal = du_lieu
            print("Da nap hieu chuan tu cal.json:", cal)
            return
    except (OSError, ValueError):
        pass
    cal = dict(CAL_DEFAULT)


def luu_hieu_chuan():
    with open(CAL_FILE, "w") as f:
        json.dump(cal, f)


def dat_diem_hieu_chuan(point, ph):
    """Do 1 cua so ngan trong dung dich dem, luu diem A/B (cho nguoi dung CAL_SAVE)."""
    if point not in ("A", "B"):
        return False, "point phai la A hoac B"
    print("Hieu chuan diem %s (pH %.2f): dang do %.1f giay..." % (point, ph, CAL_WINDOW_S))
    v_tb = cua_so_do_dien_ap(CAL_WINDOW_S)
    if v_tb is None:
        return False, "khong doc duoc ADS1115"
    cal[point] = {"ph": round(float(ph), 3), "v": round(v_tb, 5)}
    cal["confirmed"] = False  # ban nhap: phai CAL_SAVE moi hieu luc
    luu_hieu_chuan()
    send_uart({"type": "CAL", "payload": {"point": point, "ph": cal[point]["ph"], "voltage": cal[point]["v"]}})
    return True, "diem %s = pH %.3f @ %.4f V (goi CAL_SAVE de hieu luc)" % (point, cal[point]["ph"], cal[point]["v"])


# ==========================================
# CUA SO DO & TRICH DAC TRUNG
# ==========================================
def cua_so_do_dien_ap(duration_s=WINDOW_S):
    """Do dien ap trong duration_s giay, tra ve dien ap trung binh (bo qua skip).
    Dung cho hieu chuan. Tra ve None neu ADS khong co."""
    if not co_ads:
        return None
    n_total = int(duration_s * RATE_HZ)
    n_skip = int(SKIP_S * RATE_HZ) if SKIP_S < duration_s else 0
    gia_tri = []
    for i in range(n_total):
        _, v = doc_ads1115_a0()
        if i >= n_skip:
            gia_tri.append(v)
        xu_ly_uart()
        time.sleep_ms(int(1000 / RATE_HZ))
    if len(gia_tri) == 0:
        return None
    return sum(gia_tri) / len(gia_tri)


def do_phan_du_lieu():
    """Thuc hien 1 cua so do day du, tra ve ban ghi (dict) theo PROTOCOL.md muc 1."""
    t0 = time.ticks_ms()

    # Nhiet do: doc 2 lan (dau & cuoi cua so) -> trung binh (dac trung 6)
    t_dau = doc_nhiet_do()

    n_total = int(WINDOW_S * RATE_HZ)
    n_skip = int(SKIP_S * RATE_HZ)
    mau = []                 # (t_s, dien_ap) sau khi bo skip
    moi_sum = 0
    moi_n = 0
    chu_ky_ms = int(1000 / RATE_HZ)

    for i in range(n_total):
        bat_dau_vong = time.ticks_ms()
        _, v = doc_ads1115_a0()
        t_s = i / RATE_HZ
        if i >= n_skip:
            mau.append((t_s, v))
        # do am dat: lay mau moi vong lap, trung binh ca cua so
        moi_sum += soil_adc.read()
        moi_n += 1
        xu_ly_uart()  # giu duong UART song trong khi do
        tre = chu_ky_ms - time.ticks_diff(time.ticks_ms(), bat_dau_vong)
        if tre > 0:
            time.sleep_ms(tre)

    t_cuoi = doc_nhiet_do()
    thoi_gian_do_s = time.ticks_diff(time.ticks_ms(), t0) / 1000.0

    # --- 8 dac trung (de xuat F3) ---
    if len(mau) == 0:
        mau = [(0.0, 0.0)]
    dien_ap = [v for _, v in mau]
    v_tb = sum(dien_ap) / len(dien_ap)            # 1. raw_adc_voltage
    v_std = tinh_std(dien_ap)                      # 2. adc_std
    v_min = min(dien_ap)                           # 3. adc_min
    v_max = max(dien_ap)                           # 4. adc_max
    v_amp = v_max - v_min                          # 5. adc_amplitude
    do_doc = tinh_do_doc(mau)                      # 7. slope_v_per_s

    # Thoi gian on dinh (dac trung 8): cua so truot STABLE_WIN_N mau
    thoi_gian_on_dinh = None
    for ket_thuc in range(STABLE_WIN_N, len(mau) + 1):
        cua_so = [v for _, v in mau[ket_thuc - STABLE_WIN_N:ket_thuc]]
        if tinh_std(cua_so) <= STABLE_STD_V:
            thoi_gian_on_dinh = mau[ket_thuc - 1][0] - SKIP_S
            break
    if thoi_gian_on_dinh is None:
        thoi_gian_on_dinh = (len(mau) / RATE_HZ)  # khong on dinh: dung ca cua so

    nhiet_tb = None
    if t_dau is not None and t_cuoi is not None:
        nhiet_tb = round((t_dau + t_cuoi) / 2.0, 2)
    elif t_dau is not None:
        nhiet_tb = round(t_dau, 2)
    elif t_cuoi is not None:
        nhiet_tb = round(t_cuoi, 2)

    moi_adc = moi_sum // max(moi_n, 1)
    baseline_ph = ph_tu_dien_ap(v_tb)
    if baseline_ph is not None:
        baseline_ph = round(baseline_ph, 2)

    global auto_sample_counter
    sample_id = current_sample_id
    if sample_id is None:
        auto_sample_counter += 1
        sample_id = "AUTO-%03d" % auto_sample_counter

    ban_ghi = {
        "schema": "ssa.record.v1",
        "device_id": DEVICE_ID,
        "sample_id": sample_id,
        "operator_id": current_operator_id,
        "uptime_s": round(time.time(), 1),
        "window_s": WINDOW_S,
        "sample_rate_hz": RATE_HZ,
        "n_samples": len(mau),
        "skip_s": SKIP_S,
        "raw_adc_voltage": round(v_tb, 5),
        "adc_std": round(v_std, 5),
        "adc_min": round(v_min, 5),
        "adc_max": round(v_max, 5),
        "adc_amplitude": round(v_amp, 5),
        "slope_v_per_s": round(do_doc, 6),
        "stabilization_time_s": round(thoi_gian_on_dinh, 2),
        "temperature_c": nhiet_tb,
        "moisture_pct": round(tinh_do_am(moi_adc), 1),
        "moisture_adc": moi_adc,
        "baseline_ph": baseline_ph,
        "ph_group": ph_nhom(baseline_ph),
        "is_simulated": False,
        "firmware": FIRMWARE_VERSION,
        "_elapsed_s": round(thoi_gian_do_s, 2),
    }
    return ban_ghi


# ==========================================
# UART — GUI & NHAN (JSON moi dong, xem PROTOCOL.md)
# ==========================================
def send_uart(msg):
    try:
        uart2.write((json.dumps(msg) + "\n").encode("utf-8"))
    except Exception as e:
        print("Loi gui UART:", e)


def xu_ly_uart():
    """Doc UART khong chan, gom buffer, xu ly tung dong JSON."""
    global rx_buf
    if uart2.any():
        du_lieu = uart2.read()
        if du_lieu:
            rx_buf += du_lieu
    while True:
        vi_tri = rx_buf.find(b"\n")
        if vi_tri < 0:
            # phong tran buffer
            if len(rx_buf) > 1024:
                rx_buf = bytearray()
            return
        dong = bytes(rx_buf[:vi_tri]).strip()
        rx_buf = rx_buf[vi_tri + 1:]
        if not dong:
            continue
        try:
            msg = json.loads(dong.decode("utf-8"))
            if msg.get("type") == "CMD":
                xu_ly_lenh(msg)
        except (ValueError, UnicodeError) as e:
            print("UART: bo qua dong loi:", e)


def xu_ly_lenh(msg):
    """Nhan CMD tu bo S3 (whitelist theo PROTOCOL.md muc 2.3)."""
    global current_sample_id, current_operator_id, last_measure_args, cal
    cmd = msg.get("cmd", "")
    args = msg.get("args", {}) or {}

    if cmd == "PING":
        send_uart({"type": "ACK", "cmd": "PING", "ok": True, "detail": "pong"})
        return

    if cmd == "SET_SAMPLE_ID":
        current_sample_id = args.get("sample_id")
        send_uart({"type": "ACK", "cmd": cmd, "ok": True, "detail": "sample_id=%s" % current_sample_id})
        return

    if cmd == "START_MEASURE":
        current_sample_id = args.get("sample_id", current_sample_id)
        current_operator_id = args.get("operator_id", current_operator_id)
        last_measure_args = {"sample_id": current_sample_id, "operator_id": current_operator_id}
        ban_ghi = do_phan_du_lieu()
        send_uart({"type": "RESULT", "record": ban_ghi})
        in_ban_ghi(ban_ghi)
        return

    if cmd == "AUTO_MEASURE":
        current_sample_id = args.get("sample_id", current_sample_id)
        current_operator_id = args.get("operator_id", current_operator_id)
        last_measure_args = {"sample_id": current_sample_id, "operator_id": current_operator_id}
        try:
            count = max(1, min(int(args.get("count", 20)), 100))
            interval_s = max(0, min(float(args.get("interval_s", 1)), 3600))
        except (TypeError, ValueError):
            count, interval_s = 20, 1
        send_uart({"type": "ACK", "cmd": cmd, "ok": True,
                   "detail": "tu dong %d lan" % count})
        for lan in range(count):
            ban_ghi = do_phan_du_lieu()
            send_uart({"type": "RESULT", "record": ban_ghi})
            in_ban_ghi(ban_ghi)
            if lan + 1 < count:
                time.sleep(interval_s)
        return

    if cmd == "REPEAT_MEASURE":
        if last_measure_args:
            current_sample_id = last_measure_args["sample_id"]
            current_operator_id = last_measure_args["operator_id"]
        ban_ghi = do_phan_du_lieu()
        send_uart({"type": "RESULT", "record": ban_ghi})
        in_ban_ghi(ban_ghi)
        return

    if cmd == "CAL_POINT":
        ok, chi_tiet = dat_diem_hieu_chuan(args.get("point", "A"), args.get("ph", 7.0))
        send_uart({"type": "ACK", "cmd": cmd, "ok": ok, "detail": chi_tiet})
        return

    if cmd == "CAL_SAVE":
        pa, pb = cal.get("A"), cal.get("B")
        ok = bool(pa and pb and abs(pb["v"] - pa["v"]) >= 1e-4)
        if ok:
            cal["confirmed"] = True
            luu_hieu_chuan()
            do_doc_ph = abs((pb["ph"] - pa["ph"]) / (pb["v"] - pa["v"]))
            chi_tiet = "da luu: %.3f pH/V" % do_doc_ph
        else:
            chi_tiet = "chua du 2 diem hop le (A va B, dien ap phai khac nhau)"
        send_uart({"type": "ACK", "cmd": cmd, "ok": ok, "detail": chi_tiet})
        return

    if cmd == "CAL_CLEAR":
        cal = dict(CAL_DEFAULT)
        try:
            os.remove(CAL_FILE)
        except OSError:
            pass
        send_uart({"type": "ACK", "cmd": cmd, "ok": True, "detail": "tra ve hieu chuan mac dinh trong ma"})
        return

    send_uart({"type": "ACK", "cmd": cmd, "ok": False, "detail": "lenh khong ho tro"})


def in_ban_ghi(bg):
    """In ban ghi ra Serial (giu phong cach file goc, co dau UTF-8)."""
    print("---------------------------------------------------------")
    print("Mau: %s | NSD: %s" % (bg["sample_id"], bg["operator_id"]))
    print("Do am dat: %.1f %% (ADC: %d)" % (bg["moisture_pct"], bg["moisture_adc"]))
    if bg["temperature_c"] is not None:
        print("Nhiet do : %.2f °C" % bg["temperature_c"])
    else:
        print("Nhiet do : Khong doc duoc")
    print("pH (baseline): %s (%s)" % (bg["baseline_ph"], bg["ph_group"]))
    print("Dac trung ML: V=%.4f std=%.4f min=%.4f max=%.4f amp=%.4f slope=%.6f stab=%.2fs" % (
        bg["raw_adc_voltage"], bg["adc_std"], bg["adc_min"], bg["adc_max"],
        bg["adc_amplitude"], bg["slope_v_per_s"], bg["stabilization_time_s"]))
    print("=> Da gui RESULT qua UART sang ESP32-S3")


def in_theo_doi():
    """Che do theo doi lieu file goc: in nhanh 3 cam bien, khong gui RESULT."""
    soil_val = doc_trung_binh_soil(3, 30)
    soil_pct = tinh_do_am(soil_val)
    nhiet = doc_nhiet_do()
    v_tb = doc_dien_ap_ph_tb(3, 40) if co_ads else None
    ph = ph_tu_dien_ap(v_tb) if v_tb is not None else None
    print("[Theo doi] Do am: %.1f %% (ADC %d) | Nhiet do: %s | pH: %s (%.4f V)" % (
        soil_pct, soil_val,
        ("%.2f °C" % nhiet) if nhiet is not None else "—",
        ("%.2f (%s)" % (ph, ph_nhom(ph))) if ph is not None else "chua hieu chuan",
        v_tb if v_tb is not None else 0.0))


# ==========================================
# KHOI DONG & KIEM TRA CAM BIEN (TU DONG)  — ke thua file goc
# ==========================================
print("=== HE THONG DO AM DAT - NHIET DO - PH (SMART SOIL ADVISOR) ===")
print("Firmware:", FIRMWARE_VERSION, "| Device:", DEVICE_ID)
devices = i2c.scan()
print("I2C devices:", [hex(x) for x in devices])
print("So cam bien DS18B20 tim thay:", len(roms))
nap_hieu_chuan()
print("ADC_KHO =", ADC_KHO, "| ADC_UOT =", ADC_UOT)
print("Hieu chuan: A = pH %.3f @ %.5f V | B = pH %.3f @ %.5f V | confirmed = %s" % (
    cal["A"]["ph"], cal["A"]["v"], cal["B"]["ph"], cal["B"]["v"], cal["confirmed"]))
print("Cua so do: %.1f s @ %.1f Hz | bo dau: %.1f s | nguong on dinh: %.4f V" % (
    WINDOW_S, RATE_HZ, SKIP_S, STABLE_STD_V))
print("---------------------------------------------------------")

co_ads = ADS_ADDR in devices
if not co_ads:
    print("Canh bao: Khong tim thay ADS1115 (0x48)")
    send_uart({"type": "STATUS", "code": "I2C_ERROR", "detail": "khong tim thay ADS1115 0x48"})
if len(roms) == 0:
    print("Canh bao: Khong tim thay DS18B20 (GPIO4)")
    send_uart({"type": "STATUS", "code": "DS_ERROR", "detail": "khong tim thay DS18B20 tren GPIO4"})

send_uart({"type": "STATUS", "code": "BOOT",
           "detail": "%s san sang | ADS=%s | DS18B20=%d" % (DEVICE_ID, co_ads, len(roms))})

# Cho cam bien on dinh sau khi khoi dong
time.sleep(2)


# ==========================================
# VONG LAP CHINH: THEO DOI + NUT BOOT + UART
# ==========================================
print("Huong dan: nhan nut BOOT (GPIO0) de bat dau 1 lan do, hoac gui lenh tu dashboard.")

while True:
    try:
        # 1) Xu ly lenh tu bo S3 (non-blocking)
        xu_ly_uart()

        # 2) Nut BOOT = do thu cong voi sample_id hien tai
        if btn_boot.value() == 0:
            time.sleep_ms(30)  # chong rung
            if btn_boot.value() == 0:
                print("[Nut BOOT] Bat dau 1 cua so do...")
                last_measure_args = {"sample_id": current_sample_id, "operator_id": current_operator_id}
                ban_ghi = do_phan_du_lieu()
                send_uart({"type": "RESULT", "record": ban_ghi})
                in_ban_ghi(ban_ghi)
                while btn_boot.value() == 0:   # cho nha nut
                    time.sleep_ms(20)

        # 3) Che do theo doi dinh ky (giu tinh nang file goc, khong gui RESULT)
        if time.ticks_diff(time.ticks_ms(), last_monitor_ms) >= int(MONITOR_PERIOD_S * 1000):
            last_monitor_ms = time.ticks_ms()
            in_theo_doi()

        time.sleep_ms(50)

    except Exception as e:
        print("Loi vong lap chinh:", e)
        send_uart({"type": "STATUS", "code": "SENSOR_ERROR", "detail": str(e)})
        time.sleep(2)
