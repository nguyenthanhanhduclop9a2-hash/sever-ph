# ==========================================================
# SMART SOIL ADVISOR — SMOKE TEST API (kiem thu dau-cuoi khong can phan cung)
# Kiem tra: health -> dang ky mau -> nhan ban ghi -> xuat CSV co nhan ->
#           hang doi lenh (whitelist) -> AI giai thich (LLM hoac luat du phong).
# Chay (khong can uvicorn):   python tests/smoke_test_api.py
# Chay (len server that):     python tests/smoke_test_api.py --base-url http://localhost:8000
# Ket qua chi tiet duoc ghi vao tests/smoke_report.txt
# ==========================================================
import argparse
import io
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

Mui_gio_vn = timezone(timedelta(hours=7))
BAO_CAO = []


def log(msg=""):
    print(msg)
    BAO_CAO.append(msg)


def tao_ban_ghi(sample_id, v, operator="OP1", **bo_sung):
    """Ban ghi theo schema ssa.record.v1 — gia lap theo mo hinh PH-4502C dai dien."""
    return {
        "schema": "ssa.record.v1",
        "device_id": "ESP32_MEASURE_01",
        "sample_id": sample_id,
        "operator_id": operator,
        "uptime_s": time.time() % 100000,
        "window_s": 10.0, "sample_rate_hz": 10.0, "n_samples": 70, "skip_s": 3.0,
        "raw_adc_voltage": round(v, 5), "adc_std": 0.0042, "adc_min": round(v - 0.01, 5),
        "adc_max": round(v + 0.01, 5), "adc_amplitude": 0.02,
        "slope_v_per_s": -0.0002, "stabilization_time_s": 3.5,
        "temperature_c": 27.8, "moisture_pct": 46.5, "moisture_adc": 2240,
        "baseline_ph": round(7.0 + (v - 2.5) / 0.18, 2),
        "is_simulated": True, "firmware": "smoke-test",
        **bo_sung,
    }


def chay(base_url):
    ket_qua_dat = []
    client = None

    if base_url:
        import requests
        ket_noi = requests.get(base_url + "/api/health", timeout=5)
        ket_noi.raise_for_status()
        client = ("HTTP", None)

        class HTTPWrap:
            def get(self, path, **kw):
                return requests.get(base_url + path, timeout=10, **kw)

            def post(self, path, json=None, **kw):
                return requests.post(base_url + path, json=json, timeout=30, **kw)

            def get_csv(self, path):
                return requests.get(base_url + path, timeout=10).text

        c = HTTPWrap()
    else:
        from fastapi.testclient import TestClient
        from server.main import app

        class TCWrap:
            def __init__(self, tc):
                self.tc = tc

            def get(self, path, **kw):
                return self.tc.get(path, **kw)

            def post(self, path, json=None, **kw):
                return self.tc.post(path, json=json, **kw)

            def get_csv(self, path):
                return self.tc.get(path).text

        c = TCWrap(TestClient(app))
        client = ("TestClient", app)

    def kiem_tra(ten, dieu_kien, chi_tiet=""):
        trang_thai = "PASS" if dieu_kien else "FAIL"
        ket_qua_dat.append(dieu_kien)
        log(f"[{trang_thai}] {ten}" + (f" — {chi_tiet}" if chi_tiet else ""))
        return dieu_kien

    log("=" * 66)
    log(f"SMOKE TEST SMART SOIL ADVISOR — {datetime.now(Mui_gio_vn).isoformat()}")
    log(f"Chế độ: {client[0]}")
    log("=" * 66)

    # 1) health
    r = c.get("/api/health")
    kiem_tra("GET /api/health trả 200", r.status_code == 200)
    d = r.json()
    kiem_tra("health có n_records/n_samples",
             "n_records" in d and "n_samples" in d, str(d))

    # 2) dang ky mau: 2 mau dem + 3 mau dat
    for sid, ph, nguon, dam, ghi in [
        ("BUF401", 4.01, "buffer", True, "dung dich dem pH 4.01"),
        ("BUF686", 6.86, "buffer", True, "dung dich dem pH 6.86"),
        ("M901", 5.2, "reference_meter", False, "mau kim tra 1"),
        ("M902", 7.1, "reference_meter", False, "mau kim tra 2"),
        ("M903", 8.3, "reference_meter", False, "mau kim tra 3"),
    ]:
        r = c.post("/api/samples", json={"sample_id": sid, "reference_ph": ph,
                                         "ph_source": nguon, "is_buffer": dam, "note": ghi})
        kiem_tra(f"POST /api/samples {sid}", r.status_code == 200)
    r = c.post("/api/samples", json={"sample_id": "M901", "reference_ph": 99.0})
    kiem_tra("Chặn reference_ph ngoài 0–14", r.status_code == 422)

    # 3) nhan ban ghi
    # mo hinh V(pH) = 2.5 - 0.18*(pH-7) giup kiem tra baseline va nhom pH
    r = c.post("/api/records", json=tao_ban_ghi("BUF401", 2.5 - 0.18 * (4.01 - 7)))
    kiem_tra("POST /api/records (đệm 4.01)", r.status_code == 200,
             f"record_id={r.json().get('record_id')}" if r.status_code == 200 else r.text)
    r = c.post("/api/records", json=tao_ban_ghi("BUF686", 2.5 - 0.18 * (6.86 - 7)))
    kiem_tra("POST /api/records (đệm 6.86)", r.status_code == 200)
    r = c.post("/api/records", json=tao_ban_ghi("M901", 2.5 - 0.18 * (5.2 - 7)))
    kiem_tra("POST /api/records M901 (pH≈5.2)", r.status_code == 200)
    id_m902 = c.post("/api/records", json=tao_ban_ghi("M902", 2.5 - 0.18 * (7.1 - 7),
                                                      operator="OP2")).json()["record_id"]
    c.post("/api/records", json=tao_ban_ghi("M902", 2.5 - 0.18 * (7.1 - 7), operator="OP2"))
    c.post("/api/records", json=tao_ban_ghi("M903", 2.5 - 0.18 * (8.3 - 7)))
    # truong hop loi dau vao
    r = c.post("/api/records", json={"sample_id": "  "})
    kiem_tra("Chặn bản ghi thiếu sample_id", r.status_code == 422)
    r = c.post("/api/records", json={"sample_id": "M901"})
    kiem_tra("Chặn bản ghi thiếu raw_adc_voltage", r.status_code == 422)

    # 4) doc lai & nhom pH
    r = c.get("/api/records/latest")
    d = r.json()["record"]
    kiem_tra("GET /api/records/latest", r.status_code == 200)
    kiem_tra("Nhiệt độ & độ ẩm lưu đúng",
             d["temperature_c"] == 27.8 and d["moisture_pct"] == 46.5)
    r = c.get("/api/records?sample_id=M902")
    kiem_tra("GET /api/records lọc theo sample_id",
             len(r.json()["records"]) == 2)
    kiem_tra("reference_ph được join từ bảng mẫu",
             c.get("/api/records?sample_id=M902").json()["records"][0]["reference_ph"] == 7.1)

    # 5) xuat CSV co nhan
    csv_records = c.get_csv("/api/export/records.csv")
    kiem_tra("CSV records có cột reference_ph", "reference_ph" in csv_records)
    kiem_tra("CSV records có cột 8 đặc trưng", all(
        x in csv_records for x in ("raw_adc_voltage", "adc_std", "adc_min", "adc_max",
                                   "adc_amplitude", "slope_v_per_s",
                                   "stabilization_time_s", "temperature_c")))
    csv_samples = c.get_csv("/api/export/samples.csv")
    kiem_tra("CSV samples có cột is_buffer", "is_buffer" in csv_samples)

    # 6) hang doi lenh: whitelist + FIFO + danh dau da gui
    r = c.post("/api/commands", json={"cmd": "DESTROY_SOIL"})
    kiem_tra("Chặn lệnh ngoài whitelist", r.status_code == 422)
    r = c.post("/api/commands", json={"cmd": "START_MEASURE", "args": {"sample_id": "M901"}})
    kiem_tra("POST lệnh START_MEASURE", r.status_code == 200, str(r.json()))
    c.post("/api/commands", json={"cmd": "SET_LED_MODE", "args": {"mode": "rainbow"}})
    r = c.post("/api/commands", json={"cmd": "SET_LED_MODE", "args": {"mode": "nuke"}})
    kiem_tra("Chặn SET_LED_MODE sai mode", r.status_code == 422)
    r1 = c.get("/api/commands/next?device_id=ESP32_S3_COMBO_01").json()["command"]
    r2 = c.get("/api/commands/next?device_id=ESP32_S3_COMBO_01").json()["command"]
    kiem_tra("FIFO: lệnh 1 là START_MEASURE", r1 and r1["cmd"] == "START_MEASURE")
    kiem_tra("FIFO: lệnh 2 là SET_LED_MODE rainbow",
             r2 and r2["cmd"] == "SET_LED_MODE" and r2["args"]["mode"] == "rainbow")
    r3 = c.get("/api/commands/next?device_id=ESP32_S3_COMBO_01").json()["command"]
    kiem_tra("Hết hàng đợi trả null", r3 is None)
    kiem_tra("Lệnh đã đánh dấu dispatched", r1["dispatched"] is True)
    r = c.get("/api/commands?pending=true")
    kiem_tra("GET /api/commands?pending=true", r.status_code == 200)

    # 7) AI giai thich
    r = c.post("/api/explain", json={"record_id": id_m902})
    if r.status_code == 200:
        kq = r.json()
        kiem_tra("POST /api/explain trả 200", True)
        kiem_tra("Lời giải thích không rỗng", len(kq["text"]) > 40,
                 f"provider={kq['provider']}, {len(kq['text'])} ký tự")
        kiem_tra("Lời giải thích tiếng Việt có dấu", any(
            ch in kq["text"] for ch in "áàảãạăâđéèêíòóôơùúưý"))
        r2 = c.post("/api/explain", json={"record_id": id_m902})
        kiem_tra("Cache lời giải thích (cached=true)", r2.json().get("cached") is True)
        log("--- Lời giải thích mẫu ---")
        log(kq["text"])
        log("---------------------------")
    else:
        kiem_tra("POST /api/explain trả 200", False, r.text)

    # 8) tong ket
    log("=" * 66)
    log(f"KẾT QUẢ: {sum(ket_qua_dat)}/{len(ket_qua_dat)} kiểm tra PASS")
    if all(ket_qua_dat):
        log("SMOKE TEST: TẤT CẢ ĐẠT ✅")
    else:
        log("SMOKE TEST: CÓ KIỂM TRA THẤT BẠT ❌ — xem log phía trên")
    log("=" * 66)
    return all(ket_qua_dat)


def main():
    bo = argparse.ArgumentParser()
    bo.add_argument("--base-url", default=None,
                    help="Gọi server đang chạy (mặc định: TestClient trong tiến trình này)")
    tuy = bo.parse_args()

    if tuy.base_url is None:
        # su dung CSDL tam de khong ban du lieu that
        import tempfile
        import os
        os.environ["SSA_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "smoke.db")

    ok = chay(tuy.base_url)

    file_bao_cao = Path(__file__).resolve().parent / "smoke_report.txt"
    file_bao_cao.write_text("\n".join(BAO_CAO), encoding="utf-8")
    print(f"Báo cáo chi tiết: {file_bao_cao}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
