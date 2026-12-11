# ==========================================================
# SMART SOIL ADVISOR — HANG SO CHUNG CUA PIPELINE ML
# Dung chung boi label_data.py va train.py de dam bao dong nhat.
# ==========================================================
import numpy as np
import pandas as pd

# 8 dac trung dau vao mo hinh (de xuat muc F3) — KHONG chua pH da hieu chuan
FEATURE_COLS = [
    "raw_adc_voltage",       # 1. dien ap trung binh (V, tho)
    "adc_std",               # 2. do lech chuan
    "adc_min",               # 3. gia tri nho nhat
    "adc_max",               # 4. gia tri lon nhat
    "adc_amplitude",         # 5. bien do (max - min)
    "temperature_c",         # 6. nhiet do trung binh (DS18B20)
    "slope_v_per_s",         # 7. do doc tin hieu theo thoi gian
    "stabilization_time_s",  # 8. thoi gian dat on dinh
]

NHOM_LABELS = ["axit", "gần trung tính", "kiềm"]
PH_ACID_MAX = 6.5
PH_ALKALINE_MIN = 7.5


def ph_nhom(ph):
    """Nhom pH theo nguong de xuat muc F1."""
    if pd.isna(ph):
        return None
    if ph < PH_ACID_MAX:
        return "axit"
    if ph <= PH_ALKALINE_MIN:
        return "gần trung tính"
    return "kiềm"


def nap_labeled(duong_dan):
    """Doc labeled.csv va kiem tra cot bat buoc."""
    df = pd.read_csv(duong_dan)
    df.columns = [c.strip() for c in df.columns]
    thieu = [c for c in ["sample_id", "reference_ph"] + FEATURE_COLS if c not in df.columns]
    if thieu:
        raise SystemExit(f"Lỗi: {duong_dan} thiếu cột: {', '.join(thieu)}\n"
                         "Hãy chạy ml/label_data.py hoặc tải CSV từ server (/api/export/records.csv).")
    df["ph_group"] = df["reference_ph"].apply(ph_nhom)
    return df


def xoa_thieu_dac_trung(df):
    """Bo ban ghi thieu dac trung hoac thieu nhan (reference_ph)."""
    truoc = len(df)
    df = df.dropna(subset=["reference_ph"] + FEATURE_COLS).reset_index(drop=True)
    sau = len(df)
    if truoc - sau > 0:
        print(f"Cảnh báo: bỏ {truoc - sau} bản ghi thiếu đặc trưng/nhãn.")
    return df
