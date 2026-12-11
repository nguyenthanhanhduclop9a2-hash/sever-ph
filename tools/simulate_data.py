# ==========================================================
# SMART SOIL ADVISOR — SINH BO DU LIEU GIAP LAP (FIXTURE KIEM THU)
# ----------------------------------------------------------
# !!! BO DU LIEU NAY CHI DE KIEM THU CODE PIPELINE ML. !!!
# !!! KHONG DUNG DE BAO CAO KET QUA — do an bat buoc dung du lieu
# !!! tu thu (>= 500 ban ghi tu mach do that, cam ket K trong de xuat).
# ----------------------------------------------------------
# Mo hinh cam bien gia lap: dien tro PH-4502C dai dien
#   V(pH) = 2.50 V - 0.18 V/pH * (pH - 7)  +  sai lech tung lan do
#   + nhieu trong cua so (std ~0.004 V) + hieu nhiet do nho.
# Mo hinh khac he so hieu chuan trong firmware (do nhom hieu chuan tren
# mach that) — chi de du du lieu phong phu de test ML.
# Chay:  python tools/simulate_data.py --samples 30 --per-sample 21 --out ml/data/simulated
# ==========================================================
import argparse
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# He so do am dat dung trong firmware (ke thua esp32dahieuchuan.py)
ADC_KHO, ADC_UOT = 2566, 1926

COT_RECORDS = ["sample_id", "operator_id", "measured_at", "window_s", "sample_rate_hz",
               "n_samples", "raw_adc_voltage", "adc_std", "adc_min", "adc_max",
               "adc_amplitude", "slope_v_per_s", "stabilization_time_s", "temperature_c",
               "moisture_pct", "moisture_adc", "baseline_ph", "is_simulated"]


def dien_ap_tu_ph(ph, rng):
    """Dien ap trung binh 1 lan do: dac trung cam bien + sai lech tung lan."""
    return 2.50 - 0.18 * (ph - 7.0) + rng.normal(0.0, 0.012)


def sinh_ban_ghi_mau(sample_id, reference_ph, rng, gio_bat_dau, operator, n_lan, baseline_sinh):
    ban_ghi = []
    gio = gio_bat_dau
    for _ in range(n_lan):
        v_tb = dien_ap_tu_ph(reference_ph, rng)
        std = max(rng.normal(0.004, 0.001), 0.001)
        amp = max(4.5 * std + rng.normal(0, 0.002), 0.004)
        v_min, v_max = v_tb - amp / 2, v_tb + amp / 2
        slope = rng.normal(-0.0002, 0.0002)
        stab = float(np.clip(rng.normal(3.5, 1.5), 0.5, 7.0))
        nhiet = float(np.clip(rng.normal(27.5, 1.5), 20, 40))
        v_tb += -0.0003 * (nhiet - 25.0)   # hieu nhiet do nho
        do_am = rng.uniform(20, 85)
        moi_adc = int(ADC_KHO - do_am / 100 * (ADC_KHO - ADC_UOT) + rng.normal(0, 25))
        ban_ghi.append({
            "sample_id": sample_id,
            "operator_id": operator,
            "measured_at": gio.strftime("%Y-%m-%dT%H:%M:%S+07:00"),
            "window_s": 10.0,
            "sample_rate_hz": 10.0,
            "n_samples": 70,           # 100 mau - 30 mau dau bi bo (skip 3 s)
            "raw_adc_voltage": round(v_tb, 5),
            "adc_std": round(std, 5),
            "adc_min": round(v_min, 5),
            "adc_max": round(v_max, 5),
            "adc_amplitude": round(amp, 5),
            "slope_v_per_s": round(slope, 6),
            "stabilization_time_s": round(stab, 2),
            "temperature_c": round(nhiet, 2),
            "moisture_pct": round(do_am, 1),
            "moisture_adc": int(np.clip(moi_adc, 0, 4095)),
            "baseline_ph": round(baseline_sinh(v_tb), 2),
            "is_simulated": 1,
        })
        gio += timedelta(minutes=float(rng.uniform(2, 6)))
    return ban_ghi, gio


def main():
    bo = argparse.ArgumentParser(description="Sinh bộ dữ liệu GIẢ LẬP để kiểm thử pipeline")
    bo.add_argument("--samples", type=int, default=30, help="số mẫu đất (mặc định 30)")
    bo.add_argument("--per-sample", type=int, default=21, help="số lần đo mỗi mẫu (mặc định 21)")
    bo.add_argument("--seed", type=int, default=42)
    bo.add_argument("--out", default="ml/data/simulated")
    tuy = bo.parse_args()

    rng = np.random.RandomState(tuy.seed)
    thu_muc = Path(tuy.out)
    thu_muc.mkdir(parents=True, exist_ok=True)

    # ---- Phan bo mau phu 3 nhom (muc tieu de xuat F2: moi nhom >= 5 mau doc lap) ----
    n = tuy.samples
    so_axit, so_kiem = n // 3, n // 3
    so_giua = n - so_axit - so_kiem
    ph_mau = (
        list(rng.uniform(3.8, 6.3, so_axit))
        + list(rng.uniform(6.55, 7.45, so_giua))
        + list(rng.uniform(7.7, 9.3, so_kiem))
    )
    ph_mau = [round(float(np.clip(p, 3.5, 9.5)), 2) for p in ph_mau]
    rng.shuffle(ph_mau)

    ghi_chu = [
        "đất sét pha, vườn sau nhà", "đất cát, luống rau", "đất phù sa, bờ kênh",
        "đất ruộng lúa, khô 3 ngày", "đất trồng hoa, có phân trộn", "đất vườn cây ăn trái",
        "đất ủ hữu cơ 2 tuần", "đất vườn trường học", "đất chậu cảnh trong nhà",
        "đất lô chuối", "đất đồi chè", "đất ao khô",
    ]

    samples = []
    records = []
    gio_bat_dau = datetime(2026, 11, 16, 8, 0, 0)
    operators = ["OP1", "OP2", "OP3", "OP4", "OP5"]

    # ---- 2 mau dem hieu chuan (dung fit baseline — de xuat F5) ----
    mau_dem = [("BUF401", 4.01), ("BUF686", 6.86)]
    baseline_trung_gian = {}   # luu dien ap trung binh cua tung mau dem

    for (ma_id, ph_ref), op in zip(mau_dem, ["OP1", "OP2"]):
        bg, gio_bat_dau = sinh_ban_ghi_mau(ma_id, ph_ref, rng, gio_bat_dau, op,
                                           tuy.per_sample, lambda v: v)
        records += bg
        samples.append({"sample_id": ma_id, "reference_ph": ph_ref,
                        "ph_source": "buffer", "is_buffer": 1,
                        "note": "dung dich dem hieu chuan"})
        baseline_trung_gian[ph_ref] = np.mean([b["raw_adc_voltage"] for b in bg])

    # Baseline "firmware gia lap": tuyen tinh 2 diem tu 2 mau dem
    v_401, v_686 = baseline_trung_gian[4.01], baseline_trung_gian[6.86]
    do_doc = (6.86 - 4.01) / (v_686 - v_401)
    chieu = 4.01 - do_doc * v_401
    baseline_sinh = lambda v: do_doc * v + chieu

    # ---- Cac mau dat ----
    for i, ph_ref in enumerate(ph_mau, start=1):
        ma_id = "M%03d" % i
        op = operators[(i - 1) % len(operators)]
        bg, gio_bat_dau = sinh_ban_ghi_mau(ma_id, ph_ref, rng, gio_bat_dau, op,
                                           tuy.per_sample, baseline_sinh)
        records += bg
        samples.append({"sample_id": ma_id, "reference_ph": ph_ref,
                        "ph_source": "reference_meter", "is_buffer": 0,
                        "note": ghi_chu[(i - 1) % len(ghi_chu)]})

    # ---- Ghi file ----
    df_records = pd.DataFrame(records, columns=COT_RECORDS)
    df_records.to_csv(thu_muc / "records.csv", index=False)
    df_samples = pd.DataFrame(samples,
                              columns=["sample_id", "reference_ph", "ph_source", "is_buffer", "note"])
    df_samples.to_csv(thu_muc / "samples.csv", index=False)

    print("=" * 62)
    print("!!! DU LIEU GIAP LAP — CHI DUNG DE KIEM THU CODE, KHONG DUNG BAO CAO !!!")
    print(f"Đã sinh {len(df_records)} bản ghi / {len(df_samples)} mẫu "
          f"(gồm 2 mẫu đệm) -> {thu_muc}/")
    print("Phân bố nhóm pH:")
    for nhom, gioi in (("axit", (0, 6.5)), ("gần trung tính", (6.5, 7.5)), ("kiềm", (7.5, 14))):
        so = sum(1 for s in samples if s["is_buffer"] == 0 and gioi[0] <= s["reference_ph"] <= gioi[1])
        print(f"  {nhom:16s}: {so} mẫu đất độc lập")
    print(f"Tổng bản ghi (mỗi mẫu {tuy.per_sample} lần đo): {len(df_records)}")
    print("Kiểm tra định dạng & chạy pipeline:")
    print(f"  python ml/label_data.py --records {thu_muc}/records.csv "
          f"--samples {thu_muc}/samples.csv --out {thu_muc}/labeled.csv")
    print("=" * 62)


if __name__ == "__main__":
    main()
