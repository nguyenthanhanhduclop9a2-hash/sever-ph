# ==========================================================
# SMART SOIL ADVISOR — BUOC 2: HUAN LUYEN & DANH GIA (de xuat F4–F7)
# - Baseline KHONG hoc may: hieu chuan tuyen tinh 2 diem tu cac mau dem
#   (pH 4.01 & 6.86) — fit tren ban ghi cua mau is_buffer (F5).
# - Mo hinh ML: DecisionTreeRegressor & RandomForestRegressor tren 8 dac trung.
# - Tach tap kiem thu THEO sample_id (F6): 20–25% so mau doc lap,
#   khoa danh sach truoc khi huan luyen, mau dem khong nam trong tap kiem thu.
# - Chi so (F7): MAE, RMSE, Accuracy & Macro-F1 nhom pH, do on dinh
#   (std du bao giua cac lan do cung mau, muc tieu <= 0.2).
# Chay:  python ml/train.py --data ml/data/labeled.csv --out ml/results
# ==========================================================
import argparse
import json
import sys
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly  # noqa: F401  (dashboard dung plotly; import o day de bao thieu dep som)
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score, mean_absolute_error,
                             mean_squared_error)
from sklearn.model_selection import GroupKFold
from sklearn.tree import DecisionTreeRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import FEATURE_COLS, NHOM_LABELS, nap_labeled, ph_nhom, xoa_thieu_dac_trung

# Ten hien thi tieng Viet cua 8 dac trung (dung cho bieu do)
TEN_DAC_TRUNG = {
    "raw_adc_voltage": "Điện áp TB (V)",
    "adc_std": "Độ lệch chuẩn (V)",
    "adc_min": "Min (V)",
    "adc_max": "Max (V)",
    "adc_amplitude": "Biên độ (V)",
    "temperature_c": "Nhiệt độ TB (°C)",
    "slope_v_per_s": "Độ dốc (V/s)",
    "stabilization_time_s": "Thời gian ổn định (s)",
}

plt.rcParams["font.family"] = "DejaVu Sans"   # DejaVu Sans ho tro tieng Viet co dau
plt.rcParams["axes.unicode_minus"] = False


def fit_baseline_tu_dem(df):
    """Baseline tuyen tinh 2 diem (F5): fit pH = a*V + b tren ban ghi mau dem.
    Yeu cau it nhat 2 gia tri reference_ph khac nhau trong cac mau is_buffer."""
    dem = df[df["is_buffer"].astype(bool)]
    if dem.empty:
        raise SystemExit(
            "Không có mẫu hiệu chuẩn (is_buffer=true) trong dữ liệu.\n"
            "Theo đề xuất F5, baseline phải fit từ dung dịch đệm (pH 4.01 & 6.86).\n"
            "Hãy đăng ký 2 mẫu đệm (ph_source=buffer) và đo trước, hoặc dùng "
            "API /api/export/records.csv sau khi bo đo đã CAL_POINT 2 điểm."
        )
    cac_ph = dem["reference_ph"].round(2).unique()
    if len(cac_ph) < 2:
        raise SystemExit(
            f"Mẫu đệm chỉ có {len(cac_ph)} giá trị pH ({list(cac_ph)}). "
            "Cần tối thiểu 2 mốc (ví dụ 4.01 và 6.86) để fit baseline 2 điểm."
        )
    a, b = np.polyfit(dem["raw_adc_voltage"].values, dem["reference_ph"].values, 1)
    diem_fit = (dem.groupby("reference_ph")["raw_adc_voltage"].mean()
                .reset_index().to_dict("records"))
    return float(a), float(b), diem_fit


def danh_gia(y_thuc, y_du_bao, sample_ids):
    """Tinh MAE, RMSE, Accuracy & Macro-F1 nhom pH, do on dinh (F7)."""
    mae = float(mean_absolute_error(y_thuc, y_du_bao))
    rmse = float(np.sqrt(mean_squared_error(y_thuc, y_du_bao)))
    nhom_thuc = [ph_nhom(p) for p in y_thuc]
    nhom_du = [ph_nhom(p) for p in y_du_bao]
    acc = float(accuracy_score(nhom_thuc, nhom_du))
    f1 = float(f1_score(nhom_thuc, nhom_du, labels=NHOM_LABELS, average="macro",
                        zero_division=0))
    cm = confusion_matrix(nhom_thuc, nhom_du, labels=NHOM_LABELS)
    # Do on dinh: std du bao giua cac lan do cung mau (muc tieu <= 0.2)
    df_tmp = pd.DataFrame({"sample_id": sample_ids, "y": y_du_bao})
    std_theo_mau = df_tmp.groupby("sample_id")["y"].std().dropna()
    std_mau = std_theo_mau[std_theo_mau.index[df_tmp.groupby("sample_id")["y"].size() >= 2]]
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "group_accuracy": round(acc, 4),
        "macro_f1": round(f1, 4),
        "stability_std_mean": round(float(std_mau.mean()), 4) if len(std_mau) else None,
        "stability_std_max": round(float(std_mau.max()), 4) if len(std_mau) else None,
        "stability_target_le_0.2": bool(len(std_mau) and std_mau.max() <= 0.2),
    }, cm


def ve_so_sanh_mae(ket_qua, duong_dan):
    ten = list(ket_qua.keys())
    mae = [ket_qua[t]["mae"] for t in ten]
    rmse = [ket_qua[t]["rmse"] for t in ten]
    x = np.arange(len(ten))
    rong = 0.35
    fig, ax = plt.subplots(figsize=(7.2, 4.6), constrained_layout=True)
    b1 = ax.bar(x - rong / 2, mae, rong, label="MAE (pH)", color="#d95f02")
    b2 = ax.bar(x + rong / 2, rmse, rong, label="RMSE (pH)", color="#1b9e77")
    for thanh in list(b1) + list(b2):
        ax.annotate(f"{thanh.get_height():.3f}", (thanh.get_x() + thanh.get_width() / 2,
                    thanh.get_height()), ha="center", va="bottom", fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(ten)
    ax.set_ylabel("Sai số (pH)")
    ax.set_title("So sánh baseline hiệu chuẩn 2 điểm và mô hình ML trên tập kiểm thử")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.savefig(duong_dan, dpi=150)
    plt.close(fig)


def ve_nhan_phan_loai(cm_baseline, cm_ml, ten_ml, duong_dan):
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.8), constrained_layout=True)
    for ax, cm, ten in zip(axes, [cm_baseline, cm_ml], ["Baseline 2 điểm", ten_ml]):
        im = ax.imshow(cm, cmap="Blues", vmin=0)
        ax.set_xticks(range(len(NHOM_LABELS)))
        ax.set_yticks(range(len(NHOM_LABELS)))
        ax.set_xticklabels(NHOM_LABELS, rotation=20)
        ax.set_yticklabels(NHOM_LABELS)
        for i in range(cm.shape[0]):
            for j in range(cm.shape[1]):
                ax.text(j, i, str(cm[i, j]), ha="center", va="center",
                        color="white" if cm[i, j] > cm.max() / 2 else "black")
        ax.set_xlabel("Nhóm dự đoán")
        ax.set_ylabel("Nhóm tham chiếu")
        ax.set_title(f"Confusion matrix — {ten}")
        fig.colorbar(im, ax=ax, shrink=0.85)
    fig.suptitle("Phân nhóm pH trên tập kiểm thử (ngưỡng 6.5 / 7.5)", y=1.02)
    fig.savefig(duong_dan, dpi=150, bbox_inches="tight")
    plt.close(fig)


def ve_du_bao_vs_tham_chieu(y_thuc, y_baseline, y_ml, duong_dan):
    fig, ax = plt.subplots(figsize=(6.4, 6.0), constrained_layout=True)
    gioi_han = [min(y_thuc.min(), min(y_baseline.min(), y_ml.min())) - 0.2,
                max(y_thuc.max(), max(y_baseline.max(), y_ml.max())) + 0.2]
    ax.plot(gioi_han, gioi_han, "k--", linewidth=1, label="y = x (dự đoán chuẩn)")
    ax.scatter(y_thuc, y_baseline, s=18, alpha=0.55, color="#d95f02", label="Baseline 2 điểm")
    ax.scatter(y_thuc, y_ml, s=18, alpha=0.55, color="#7570b3", label="Mô hình ML tốt nhất")
    ax.set_xlabel("pH tham chiếu (đệm / máy đo chuẩn)")
    ax.set_ylabel("pH dự đoán")
    ax.set_title("pH dự đoán so với pH tham chiếu — tập kiểm thử")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.savefig(duong_dan, dpi=150)
    plt.close(fig)


def ve_do_quan_trong(mo_hinh_rf, duong_dan):
    do_quan_trong = pd.Series(mo_hinh_rf.feature_importances_, index=FEATURE_COLS).sort_values()
    fig, ax = plt.subplots(figsize=(7.2, 4.8), constrained_layout=True)
    ax.barh([TEN_DAC_TRUNG[c] for c in do_quan_trong.index], do_quan_trong.values,
            color="#66a61e")
    ax.set_xlabel("Mức độ quan trọng (Random Forest)")
    ax.set_title("Đóng góp của 8 đặc trưng vào dự đoán pH")
    ax.grid(axis="x", alpha=0.3)
    fig.savefig(duong_dan, dpi=150)
    plt.close(fig)


def main():
    bo = argparse.ArgumentParser(description="Huấn luyện & đánh giá mô hình dự đoán pH")
    bo.add_argument("--data", required=True, help="labeled.csv từ ml/label_data.py")
    bo.add_argument("--out", default="ml/results", help="thư mục xuất kết quả")
    bo.add_argument("--models-out", default="ml/models", help="thư mục lưu mô hình")
    bo.add_argument("--seed", type=int, default=42)
    bo.add_argument("--test-frac", type=float, default=0.25,
                    help="tỉ lệ số MẪU độc lập cho tập kiểm thử (20–25%% theo F6)")
    bo.add_argument("--no-cv", action="store_true", help="bỏ cross-validation GroupKFold")
    tuy = bo.parse_args()

    if "simulated" in {part.lower() for part in Path(tuy.data).parts}:
        raise SystemExit("Từ chối huấn luyện: dữ liệu trong thư mục simulated không được dùng.")

    rng = np.random.RandomState(tuy.seed)
    thu_muc_out = Path(tuy.out)
    thu_muc_out.mkdir(parents=True, exist_ok=True)
    thu_muc_model = Path(tuy.models_out)
    thu_muc_model.mkdir(parents=True, exist_ok=True)

    # ---------- 1. Doc & lam sach ----------
    df = nap_labeled(tuy.data)
    if "is_simulated" in df.columns:
        gia_lap = df["is_simulated"].astype(str).str.strip().str.lower().isin(
            {"1", "1.0", "true", "yes"}
        )
        if gia_lap.any():
            raise SystemExit("Từ chối huấn luyện: dữ liệu có bản ghi is_simulated=true.")
    df = xoa_thieu_dac_trung(df)
    df["is_buffer"] = df["is_buffer"].astype(bool)
    print(f"Dữ liệu: {len(df)} bản ghi / {df['sample_id'].nunique()} mẫu độc lập")

    # ---------- 2. Tach tap THEO sample_id (F6) ----------
    cac_mau_khong_dem = sorted(df.loc[~df["is_buffer"], "sample_id"].unique())
    mau_dem = sorted(df.loc[df["is_buffer"], "sample_id"].unique())
    n_test = max(1, round(tuy.test_frac * len(cac_mau_khong_dem)))
    mau_test = sorted(rng.choice(cac_mau_khong_dem, size=n_test, replace=False).tolist())
    # khoa danh sach MAU kiem thu (F6) — luu truoc khi huan luyen
    (thu_muc_out / "test_sample_ids.json").write_text(
        json.dumps({"seed": tuy.seed, "test_frac": tuy.test_frac,
                    "buffer_samples_only_in_train": mau_dem,
                    "test_sample_ids": mau_test}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    df["split"] = np.where(df["sample_id"].isin(mau_test), "test", "train")
    train, test = df[df["split"] == "train"], df[df["split"] == "test"]
    print(f"Tách theo sample_id: {len(cac_mau_khong_dem)} mẫu đất -> "
          f"{len(cac_mau_khong_dem) - n_test} train / {n_test} test (khóa trong test_sample_ids.json)")
    print(f"Mẫu đệm (chỉ dùng train + fit baseline): {mau_dem}")

    # ---------- 3. Baseline 2 diem tu mau dem (F5) ----------
    a, b, diem_fit = fit_baseline_tu_dem(train)
    print(f"Baseline: pH = {a:.4f} * V + {b:.4f} | fit từ {len(diem_fit)} mốc đệm")
    (thu_muc_model / "baseline_calibration.json").write_text(
        json.dumps({"type": "linear_2pt_from_buffers", "slope_ph_per_v": a, "intercept_ph": b,
                    "fit_points": diem_fit}, ensure_ascii=False, indent=2),
        encoding="utf-8")

    X_train, y_train = train[FEATURE_COLS].values, train["reference_ph"].values
    X_test, y_test = test[FEATURE_COLS].values, test["reference_ph"].values
    ids_test = test["sample_id"].values

    # ---------- 4. Huan luyen 2 mo hinh ML (F4) ----------
    dt = DecisionTreeRegressor(max_depth=4, random_state=tuy.seed)
    rf = RandomForestRegressor(n_estimators=200, min_samples_leaf=2,
                               random_state=tuy.seed, n_jobs=-1)
    dt.fit(X_train, y_train)
    rf.fit(X_train, y_train)

    # ---------- 5. Danh gia tren tap kiem thu (F7) ----------
    du_bao = {
        "baseline_2 điểm": a * test["raw_adc_voltage"].values + b,
        "decision_tree": dt.predict(X_test),
        "random_forest": rf.predict(X_test),
    }
    ket_qua, cac_cm = {}, {}
    for ten, y_du in du_bao.items():
        ket_qua[ten], cac_cm[ten] = danh_gia(y_test, y_du, ids_test)
    ket_qua["baseline_2 điểm"]["type"] = "linear_2pt_from_buffers"
    ket_qua["decision_tree"]["type"] = "DecisionTreeRegressor(max_depth=4)"
    ket_qua["random_forest"]["type"] = "RandomForestRegressor(n_estimators=200)"

    # ---------- 6. CV GroupKFold tren phan train (bo sung) ----------
    cv_ket_qua = None
    if not tuy.no_cv:
        so_mau_train = train["sample_id"].nunique()
        so_fold = min(5, so_mau_train)
        if so_fold >= 2:
            gkf = GroupKFold(n_splits=so_fold)
            cv_mae = {ten: [] for ten in ("baseline_2 điểm", "decision_tree", "random_forest")}
            for idx_train_fold, idx_val_fold in gkf.split(X_train, y_train,
                                                          groups=train["sample_id"]):
                for ten, mo_hinh in (("decision_tree",
                                      DecisionTreeRegressor(max_depth=4, random_state=tuy.seed)),
                                     ("random_forest",
                                      RandomForestRegressor(n_estimators=200, min_samples_leaf=2,
                                                            random_state=tuy.seed, n_jobs=-1))):
                    mo_hinh.fit(X_train[idx_train_fold], y_train[idx_train_fold])
                    du = mo_hinh.predict(X_train[idx_val_fold])
                    cv_mae[ten].append(mean_absolute_error(y_train[idx_val_fold], du))
                y_thuc_fold = y_train[idx_val_fold]
                v_fold = X_train[idx_val_fold][:, 0]  # raw_adc_voltage
                cv_mae["baseline_2 điểm"].append(mean_absolute_error(y_thuc_fold, a * v_fold + b))
            cv_ket_qua = {
                ten: {"mae_mean": round(float(np.mean(v)), 4),
                      "mae_std": round(float(np.std(v)), 4),
                      "folds": so_fold}
                for ten, v in cv_mae.items()
            }
            print(f"GroupKFold({so_fold}) theo sample_id (trên tập train): "
                  + ", ".join(f"{t}: MAE={d['mae_mean']:.3f}±{d['mae_std']:.3f}"
                              for t, d in cv_ket_qua.items()))

    # ---------- 7. Ket luan trung thuc (cam ket K) ----------
    mae_ml = min(ket_qua["decision_tree"]["mae"], ket_qua["random_forest"]["mae"])
    ml_thang = bool(mae_ml < ket_qua["baseline_2 điểm"]["mae"])
    mo_hinh_tot_nhat = ("random_forest"
                        if ket_qua["random_forest"]["mae"] <= ket_qua["decision_tree"]["mae"]
                        else "decision_tree")

    metrics = {
        "generated_at": pd.Timestamp.now().isoformat(timespec="seconds"),
        "warning": "Chỉ huấn luyện bằng dữ liệu đo thực tế; dữ liệu giả lập bị từ chối.",
        "data_file": str(tuy.data),
        "n_records": int(len(df)),
        "n_samples": int(df["sample_id"].nunique()),
        "n_train_records": int(len(train)),
        "n_test_records": int(len(test)),
        "n_test_samples": int(n_test),
        "class_distribution_test": test["ph_group"].value_counts().to_dict(),
        "test_sample_ids": mau_test,
        "results": ket_qua,
        "cv_group_kfold": cv_ket_qua,
        "best_model": mo_hinh_tot_nhat,
        "ml_beats_baseline": ml_thang,
        "note_if_not_beats": ("ML chưa thắng baseline — kiểm tra chất lượng nhãn, độ ổn định cảm "
                              "biến, mất cân bằng lớp, rò rỉ dữ liệu và đặc trưng nhiệt độ "
                              "(đề xuất F8). Báo cáo cả hai kết quả."),
    }
    (thu_muc_out / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- 8. Bieu do & bao cao ----------
    ve_so_sanh_mae(ket_qua, thu_muc_out / "mae_rmse_comparison.png")
    ve_nhan_phan_loai(cac_cm["baseline_2 điểm"], cac_cm[mo_hinh_tot_nhat],
                      mo_hinh_tot_nhat, thu_muc_out / "confusion_matrices.png")
    ve_du_bao_vs_tham_chieu(pd.Series(y_test), pd.Series(du_bao["baseline_2 điểm"]),
                            pd.Series(du_bao[mo_hinh_tot_nhat]),
                            thu_muc_out / "predicted_vs_reference.png")
    ve_do_quan_trong(rf, thu_muc_out / "feature_importance.png")

    with open(thu_muc_out / "classification_report.txt", "w", encoding="utf-8") as f:
        for ten, y_du in du_bao.items():
            f.write(f"===== {ten} =====\n")
            f.write(classification_report([ph_nhom(p) for p in y_test],
                                          [ph_nhom(p) for p in y_du],
                                          labels=NHOM_LABELS, zero_division=0))
            f.write("\n")

    joblib.dump(rf, thu_muc_model / "random_forest.joblib")
    joblib.dump(dt, thu_muc_model / "decision_tree.joblib")

    # ---------- 9. Tong ket ra man hinh ----------
    print("=" * 64)
    print("KẾT QUẢ TRÊN TẬP KIỂM THỨ (độc lập theo sample_id):")
    for ten, k in ket_qua.items():
        print(f"  {ten:18s} MAE={k['mae']:.4f}  RMSE={k['rmse']:.4f}  "
              f"Acc={k['group_accuracy']:.3f}  MacroF1={k['macro_f1']:.3f}  "
              f"std ổn định={k['stability_std_mean']}")
    print(f"Mô hình tốt nhất: {mo_hinh_tot_nhat} | ML thắng baseline: {ml_thang}")
    print(f"Mục tiêu đề xuất: MAE của ML < baseline | Acc ≥ 0.80 | Macro-F1 ≥ 0.75 | "
          f"std ≤ 0.2 — kết quả thật: xem metrics.json")
    print(f"Xuất: {thu_muc_out}/ (metrics.json, 4 biểu đồ PNG, classification_report.txt, "
          f"test_sample_ids.json) và mô hình tại {thu_muc_model}/")
    print("=" * 64)


if __name__ == "__main__":
    main()
