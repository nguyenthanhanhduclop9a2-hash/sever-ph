# ==========================================================
# CAU HINH WI-FI & MAY CHU — ESP32-S3 Combo
# ----------------------------------------------------------
# >>> FILE NAY PHAI SUA TRUOC KHI NAP VAO BO! <<<
#     1. WIFI_SSID      — ten Wi-Fi nha ban (BAND 2.4 GHz)
#     2. WIFI_PASSWORD  — mat khau Wi-Fi
#     3. SERVER_URL     — IP laptop chay server, vi du http://192.168.1.50:8000
# Sau khi sua thi nap file nay vao bo S3 cung voi main.py + display_st7789.py.
#
# Luu y bao mat (cam ket K trong de xuat): file nay da duoc .gitignore trong
# repo — ten/mat khau Wi-Fi khong bao gio dua len Git.
# Neu nap nguyen file nay ma khong sua: bo van chay, tu vao che do offline
# va luu dem du lieu vao buffer.txt (khong co the ket noi server).
# ==========================================================

WIFI_SSID = "TEN_WIFI_NHA_BAN"
WIFI_PASSWORD = "MAT_KHAU_WIFI"

# Dia chi may chuan FastAPI cua nhom (laptop chay dashboard la cung mang Wi-Fi)
SERVER_URL = "http://192.168.1.100:8000"

# Ma bo (dung de server phan biet thiet bi khi poll lenh)
DEVICE_ID = "ESP32_S3_COMBO_01"

# Mui gio Viet Nam (dung de hien gio tren man hinh; server tu dong dong dau thoi gian)
TZ_OFFSET_H = 7
