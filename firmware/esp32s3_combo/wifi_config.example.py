# ==========================================================
# CAU HINH WI-FI & MAY CHU — ESP32-S3 Combo
# ----------------------------------------------------------
# SAO CHEP file nay thanh wifi_config.py roi dien thong tin that.
# wifi_config.py da duoc .gitignore (cam ket K trong de xuat):
# ten/mat khau Wi-Fi va token khong bao gio dua len Git.
# ==========================================================

WIFI_SSID = "TEN_WIFI_NHA_BAN"
WIFI_PASSWORD = "MAT_KHAU_WIFI"

# Dia chi may chuan FastAPI cua nhom (laptop chay dashboard la cung mang Wi-Fi)
SERVER_URL = "http://192.168.1.100:8000"

# Ma bo (dung de server phan biet thiet bi khi poll lenh)
DEVICE_ID = "ESP32_S3_COMBO_01"

# Mui gio Viet Nam (dung de hien gio tren man hinh; server tu dong dong dau thoi gian)
TZ_OFFSET_H = 7
