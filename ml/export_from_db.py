# ==========================================================
# SMART SOIL ADVISOR — XUAT CSV TU CSDL CHO PIPELINE ML
# Doc truc tiep server/soil.db (khong can server dang chay) va xuat:
#   records.csv  — ban ghi do (dinh dang PROTOCOL.md muc 4.1)
#   samples.csv  — bang ma mau -> reference_ph (muc 4.2)
# Di thay the: curl http://localhost:8000/api/export/records.csv -o records.csv
# Chay:  python ml/export_from_db.py --db server/soil.db --out ml/data
# ==========================================================
import argparse
import csv
import sqlite3
from pathlib import Path

COT_RECORDS = ["sample_id", "operator_id", "measured_at", "window_s", "sample_rate_hz",
               "n_samples", "raw_adc_voltage", "adc_std", "adc_min", "adc_max",
               "adc_amplitude", "slope_v_per_s", "stabilization_time_s", "temperature_c",
               "moisture_pct", "moisture_adc", "baseline_ph", "is_simulated"]


def main():
    bo = argparse.ArgumentParser()
    bo.add_argument("--db", default="server/soil.db")
    bo.add_argument("--out", default="ml/data")
    tuy = bo.parse_args()

    duong_dan_db = Path(tuy.db)
    if not duong_dan_db.exists():
        raise SystemExit(f"Không tìm thấy CSDL: {duong_dan_db} — máy chủ chưa có dữ liệu đo.")
    thu_muc_out = Path(tuy.out)
    thu_muc_out.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(duong_dan_db)
    con.row_factory = sqlite3.Row

    # ---- records.csv (kem reference_ph neu sample da dang ky) ----
    hang = con.execute(
        "SELECT r.*, s.reference_ph FROM records r "
        "LEFT JOIN samples s ON s.sample_id = r.sample_id ORDER BY r.id").fetchall()
    file_records = thu_muc_out / "records.csv"
    with open(file_records, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["sample_id", "reference_ph"] + COT_RECORDS[2:])
        for h in hang:
            writer.writerow([h["sample_id"], h["reference_ph"]]
                            + [h[c] for c in COT_RECORDS[2:]])

    # ---- samples.csv ----
    mau = con.execute("SELECT * FROM samples ORDER BY sample_id").fetchall()
    file_samples = thu_muc_out / "samples.csv"
    with open(file_samples, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["sample_id", "reference_ph", "ph_source", "is_buffer", "note"])
        for m in mau:
            writer.writerow([m["sample_id"], m["reference_ph"], m["ph_source"],
                             1 if m["is_buffer"] else 0, m["note"]])

    print(f"Đã xuất {len(hang)} bản ghi -> {file_records}")
    print(f"Đã xuất {len(mau)} mẫu    -> {file_samples}")
    print("Bước tiếp theo: python ml/label_data.py --records ... --samples ... --out ml/data/labeled.csv")
    con.close()


if __name__ == "__main__":
    main()
