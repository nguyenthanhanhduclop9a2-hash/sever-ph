"""Train sample-level pH models using independent reference-meter labels."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import (accuracy_score, f1_score, mean_absolute_error,
                             mean_squared_error)
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeRegressor


FEATURE_COLUMNS = [
    "baseline_ph",
    "temperature_c",
    "moisture_pct",
    "stabilization_time_s",
]


def _ph_group(ph):
    if ph < 6.5:
        return "axit"
    if ph <= 7.5:
        return "gần trung tính"
    return "kiềm"


def _metrics(actual, predicted):
    actual_groups = [_ph_group(value) for value in actual]
    predicted_groups = [_ph_group(value) for value in predicted]
    return {
        "mae": round(float(mean_absolute_error(actual, predicted)), 4),
        "rmse": round(float(np.sqrt(mean_squared_error(actual, predicted))), 4),
        "group_accuracy": round(float(accuracy_score(actual_groups, predicted_groups)), 4),
        "macro_f1": round(float(f1_score(
            actual_groups, predicted_groups, labels=["axit", "gần trung tính", "kiềm"],
            average="macro", zero_division=0,
        )), 4),
        "stability_std_mean": None,
    }


def _real_reference_soil(data):
    if "ph_source" not in data.columns:
        raise SystemExit(
            "Dữ liệu thiếu cột ph_source; cần nhãn pH từ máy đo tham chiếu "
            "(ph_source=reference_meter)."
        )
    soil = data.loc[~data["is_buffer"]].copy()
    soil["ph_source"] = soil["ph_source"].fillna("").astype(str).str.strip().str.lower()
    measured = soil.loc[soil["ph_source"] == "reference_meter"].copy()
    if measured.empty:
        raise SystemExit(
            "Không có nhãn pH đo độc lập (ph_source=reference_meter). "
            "Không thể dùng nhãn two_point_calibration hoặc declared để huấn luyện."
        )
    conflicting_labels = measured.groupby("sample_id")["reference_ph"].nunique()
    if conflicting_labels.gt(1).any():
        sample_ids = sorted(conflicting_labels[conflicting_labels.gt(1)].index.tolist())
        raise SystemExit(
            "Mỗi mẫu phải có cùng một pH tham chiếu ở mọi lượt đo; "
            f"nhãn không nhất quán tại: {', '.join(sample_ids)}."
        )
    return measured


def _split_samples(samples, test_frac, seed):
    test_size = max(test_frac, 1 / len(samples))
    labels = samples["reference_ph"].map(_ph_group)
    class_counts = labels.value_counts()
    n_test = int(np.ceil(test_size * len(samples)))
    n_train = len(samples) - n_test
    stratify = (
        labels
        if class_counts.min() >= 2
        and n_test >= len(class_counts)
        and n_train >= len(class_counts)
        else None
    )
    train_samples, test_samples = train_test_split(
        samples,
        test_size=test_size,
        random_state=seed,
        stratify=stratify,
    )
    return train_samples, test_samples, stratify is not None


def main():
    parser = argparse.ArgumentParser(
        description="Train sample-level pH models from calibrated measurements."
    )
    parser.add_argument("--data", default="ml/data/measured/labeled.csv")
    parser.add_argument("--out", default="ml/data/measured")
    parser.add_argument("--models-out", default="ml/models")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--test-frac", type=float, default=0.25)
    args = parser.parse_args()
    if not 0 < args.test_frac < 1:
        raise SystemExit("--test-frac phải nằm trong khoảng (0, 1).")
    if "simulated" in {part.lower() for part in Path(args.data).parts}:
        raise SystemExit("Từ chối huấn luyện: dữ liệu trong thư mục simulated không được dùng.")

    data = pd.read_csv(args.data)
    if "is_simulated" in data.columns:
        simulated = data["is_simulated"].astype(str).str.strip().str.lower().isin(
            {"1", "1.0", "true", "yes"}
        )
        if simulated.any():
            raise SystemExit("Từ chối huấn luyện: dữ liệu có bản ghi is_simulated=true.")
    required = [
        "sample_id", "reference_ph", "is_buffer", "ph_source", *FEATURE_COLUMNS,
    ]
    missing = [column for column in required if column not in data.columns]
    if missing:
        raise SystemExit(f"Dữ liệu thiếu cột: {', '.join(missing)}")
    buffer_values = pd.to_numeric(data["is_buffer"], errors="raise")
    if not buffer_values.isin([0, 1]).all():
        raise SystemExit("Cột is_buffer chỉ được chứa 0 hoặc 1.")
    data["is_buffer"] = buffer_values.astype(bool)
    soil = _real_reference_soil(data)
    for column in ["reference_ph", *FEATURE_COLUMNS]:
        soil[column] = pd.to_numeric(soil[column], errors="coerce")
    if not np.isfinite(soil[["reference_ph", *FEATURE_COLUMNS]].to_numpy(dtype=float)).all():
        raise SystemExit(
            "Dữ liệu reference_meter có giá trị thiếu hoặc không hữu hạn "
            "trong nhãn/đặc trưng."
        )

    samples = soil.groupby("sample_id", as_index=False).agg(
        reference_ph=("reference_ph", "mean"),
        **{column: (column, "mean") for column in FEATURE_COLUMNS},
    )
    if len(samples) < 4:
        raise SystemExit("Cần ít nhất 4 mẫu đất độc lập để tách train/test.")

    train_samples, test_samples, stratified_split = _split_samples(
        samples, args.test_frac, args.seed
    )
    if len(train_samples) < 2:
        raise SystemExit("Tập train cần ít nhất 2 mẫu đất độc lập.")

    train_x = train_samples[FEATURE_COLUMNS]
    test_x = test_samples[FEATURE_COLUMNS]
    train_y = train_samples["reference_ph"]
    test_y = test_samples["reference_ph"].to_numpy()

    models = {
        "decision_tree": DecisionTreeRegressor(max_depth=3, random_state=args.seed),
        "random_forest": RandomForestRegressor(
            n_estimators=200, max_depth=3, min_samples_leaf=2,
            random_state=args.seed, n_jobs=-1,
        ),
    }
    calibration_slope, calibration_intercept = _calibration_coefficients(data)
    results = {
        "two_point_calibration": _metrics(
            test_y,
            test_samples["baseline_ph"].to_numpy() * calibration_slope
            + calibration_intercept,
        )
    }
    for name, model in models.items():
        model.fit(train_x, train_y)
        results[name] = _metrics(test_y, model.predict(test_x))
    best_model = min(
        ("decision_tree", "random_forest"),
        key=lambda name: results[name]["mae"],
    )
    ml_beats_baseline = results[best_model]["mae"] < results["two_point_calibration"]["mae"]

    output = Path(args.out)
    models_output = Path(args.models_out)
    output.mkdir(parents=True, exist_ok=True)
    models_output.mkdir(parents=True, exist_ok=True)
    for name, model in models.items():
        joblib.dump(
            {"model": model, "feature_columns": FEATURE_COLUMNS},
            models_output / f"measured_{name}.joblib",
        )

    metrics = {
        "data_file": str(args.data),
        "warning": (
            "Chỉ dùng mẫu đất có nhãn pH đo độc lập (ph_source=reference_meter); "
            "mẫu declared và two_point_calibration không tham gia huấn luyện. "
            "Độ tin cậy còn phụ thuộc số lượng và cách lấy mẫu."
        ),
        "training_label_source": "reference_meter",
        "n_measurements": int(len(data)),
        "n_soil_measurements": int(len(soil)),
        "n_independent_soil_samples": int(len(samples)),
        "n_excluded_soil_samples": int(
            data.loc[~data["is_buffer"], "sample_id"].nunique() - len(samples)
        ),
        "n_train_samples": int(len(train_samples)),
        "n_test_samples": int(len(test_samples)),
        "n_test_records": int(len(test_samples)),
        "test_split_stratified_by_ph_group": stratified_split,
        "test_split_warning": (
            None if stratified_split else
            "Không đủ mẫu ở mỗi nhóm pH để chia tập test phân tầng; "
            "hãy bổ sung mẫu độc lập để đánh giá đại diện hơn."
        ),
        "train_sample_ids": sorted(train_samples["sample_id"].tolist()),
        "test_sample_ids": sorted(test_samples["sample_id"].tolist()),
        "class_distribution_test": {
            group: sum(_ph_group(value) == group for value in test_y)
            for group in ("axit", "gần trung tính", "kiềm")
        },
        "feature_columns": FEATURE_COLUMNS,
        "results": results,
        "best_model": best_model,
        "ml_beats_baseline": ml_beats_baseline,
        "note_if_not_beats": (
            "Kết quả được đánh giá trên pH tham chiếu độc lập; nếu ML chưa tốt hơn "
            "baseline hiệu chuẩn, cần thêm dữ liệu đo chuẩn và kiểm tra cảm biến."
        ),
    }
    (output / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Đã train trên {len(train_samples)} mẫu đất độc lập; "
        f"test {len(test_samples)} mẫu; bỏ {metrics['n_excluded_soil_samples']} "
        f"mẫu không có nhãn reference_meter. Kết quả: {output / 'metrics.json'}"
    )
    print("Nhãn train/test: pH tham chiếu độc lập (ph_source=reference_meter).")


def _calibration_coefficients(data):
    buffers = data.loc[data["is_buffer"].astype(bool)].groupby("sample_id").agg(
        baseline_ph=("baseline_ph", "mean"),
        reference_ph=("reference_ph", "mean"),
    )
    if len(buffers) < 2:
        raise SystemExit("Cần dữ liệu cả hai mẫu đệm F004 và F007.")
    slope, intercept = np.polyfit(buffers["baseline_ph"], buffers["reference_ph"], 1)
    return float(slope), float(intercept)


if __name__ == "__main__":
    main()
