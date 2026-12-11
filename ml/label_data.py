# ==========================================================
# SMART SOIL ADVISOR — BUOC 1: GAN NHAN (de xuat muc F2)
# Tra sample_id trong bang mau (samples.csv) -> gan reference_ph cho
# moi ban ghi cua mau do; suy ra nhom pH theo nguong 6.5 / 7.5.
# KHONG gan tay tung dong (dung theo de xuat).
# ==========================================================
import argparse
from pathlib import Path

import pandas as pd

from common import ph_nhom, NHOM_LABELS


def main():
    bo_tuy_chon = argparse.ArgumentParser(description="Gán nhãn reference_ph cho bản ghi đo")
    bo_tuy_chon.add_argument("--records", required=True, help="records.csv (từ server hoặc đo tay)")
    bo_tuy_chon.add_argument("--samples", required=True, help="samples.csv (bảng mã mẫu)")
    bo_tuy_chon.add_argument("--out", required=True, help="Đường dẫn labeled.csv xuất ra")
    tuy = bo_tuy_chon.parse_args()

    records = pd.read_csv(tuy.records)
    records.columns = [c.strip() for c in records.columns]
    samples = pd.read_csv(tuy.samples)
    samples.columns = [c.strip() for c in samples.columns]

    if "sample_id" not in samples.columns or "reference_ph" not in samples.columns:
        raise SystemExit("Lỗi: samples.csv phải có cột sample_id, reference_ph "
                         "(+, ph_source, is_buffer, note).")
    if samples["sample_id"].duplicated().any():
        lap = samples[samples["sample_id"].duplicated()]["sample_id"].tolist()
        raise SystemExit(f"Lỗi: sample_id bị trùng trong samples.csv: {lap}")

    if "is_buffer" not in samples.columns:
        samples["is_buffer"] = 0

    truoc = len(records)
    labeled = records.merge(
        samples[["sample_id", "reference_ph", "ph_source", "is_buffer"]],
        on="sample_id", how="left",
    )
    labeled["ph_group"] = labeled["reference_ph"].apply(ph_nhom)

    khong_nhan = labeled["reference_ph"].isna().sum()
    if khong_nhan > 0:
        mau_thieu = sorted(labeled.loc[labeled["reference_ph"].isna(), "sample_id"].unique())
        print(f"Cảnh báo: {khong_nhan} bản ghi ({len(mau_thieu)} mẫu) chưa có reference_ph: {mau_thieu}")
        print("  -> Đăng ký mẫu (POST /api/samples hoặc samples.csv) trước khi huấn luyện; "
              "ml/train.py sẽ bỏ các bản ghi này.")

    out = Path(tuy.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    labeled.to_csv(out, index=False)

    # ---- Thong ke ----
    print("=" * 60)
    print(f"Đã gán nhãn {len(labeled)} bản ghi ({len(records)} bản ghi đầu vào, "
          f"{len(samples)} mẫu trong bảng) -> {out}")
    co_nhan = labeled.dropna(subset=["reference_ph"])
    print(f"Bản ghi có nhãn: {len(co_nhan)} | Mẫu độc lập có nhãn: "
          f"{co_nhan['sample_id'].nunique()}")
    if len(co_nhan):
        print("Phân bố nhóm pH (theo reference_ph):")
        dem = co_nhan["ph_group"].value_counts()
        for nhom in NHOM_LABELS:
            so_ban_ghi = int(dem.get(nhom, 0))
            so_mau = co_nhan.loc[co_nhan["ph_group"] == nhom, "sample_id"].nunique()
            print(f"  {nhom:16s}: {so_ban_ghi:5d} bản ghi / {so_mau} mẫu")
        dem_dam = co_nhan["is_buffer"].astype(bool).sum() if "is_buffer" in co_nhan.columns else 0
        if dem_dam:
            print(f"Mẫu hiệu chuẩn (đệm, is_buffer=true): "
                  f"{co_nhan.loc[co_nhan['is_buffer'].astype(bool), 'sample_id'].nunique()} mẫu "
                  f"— sẽ được tách riêng khỏi tập kiểm thử (de xuat F6)")
    print("=" * 60)


if __name__ == "__main__":
    main()
