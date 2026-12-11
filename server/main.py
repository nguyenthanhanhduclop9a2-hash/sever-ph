# ==========================================================
# SMART SOIL ADVISOR — MAY CHU FASTAPI (de xuat muc D2: FastAPI + SQLite)
# Chay:  uvicorn server.main:app --host 0.0.0.0 --port 8000
# Tai lieu API tu dong: http://localhost:8000/docs
# Thong so giao dien duoc chuan hoa trong PROTOCOL.md (nguon chuan duy nhat).
# ==========================================================
import csv
import io
import sys
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

# Dam bao import config/database/llm dung khi uvicorn chay tu bat ky thu muc nao
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
import database as db
import llm

# ------------------------------------------
# Khoi tao app
# ------------------------------------------
app = FastAPI(
    title="Smart Soil Advisor API",
    description="API thu thập dữ liệu đo pH đất, điều khiển thiết bị và AI giải thích (Nhóm 6 — 71ITNW30403)",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

Mui_gio_vn = timezone(timedelta(hours=7))


def gio_vn() -> str:
    return datetime.now(Mui_gio_vn).isoformat(timespec="seconds")


def ph_nhom_tu_ph(ph):
    if ph is None:
        return None
    if ph < config.PH_ACID_MAX:
        return "axit"
    if ph <= config.PH_ALKALINE_MIN:
        return "gần trung tính"
    return "kiềm"


def kiem_tra_token(x_device_token: Optional[str]):
    """Cam ket K trong de xuat: token nam trong .env, khong dua len Git.
    Neu DEVICE_TOKEN de trong (che do dev) thi khong xac thuc."""
    if config.DEVICE_TOKEN and x_device_token != config.DEVICE_TOKEN:
        raise HTTPException(status_code=401, detail="X-Device-Token không hợp lệ")


class SampleIn(BaseModel):
    sample_id: str
    reference_ph: float
    ph_source: str = "reference_meter"   # buffer | reference_meter | declared
    is_buffer: bool = False
    note: str = ""


class CommandIn(BaseModel):
    cmd: str
    args: dict = {}
    device_id: Optional[str] = None


class ExplainIn(BaseModel):
    record_id: int


# ------------------------------------------
# Health & thong ke
# ------------------------------------------
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "Smart Soil Advisor",
        "n_records": db.count_records(),
        "n_samples": len(db.list_samples()),
        "pending_commands": db.count_pending_commands(),
        "llm_configured": bool(config.LLM_API_KEY),
        "time": gio_vn(),
    }


# ------------------------------------------
# Bang ma mau (sample_id -> reference_ph) — de xuat muc F2
# ------------------------------------------
@app.post("/api/samples")
def tao_mau(sample: SampleIn, x_device_token: Optional[str] = Header(default=None)):
    kiem_tra_token(x_device_token)
    if not sample.sample_id.strip():
        raise HTTPException(422, "sample_id không được để trống")
    if not (0 <= sample.reference_ph <= 14):
        raise HTTPException(422, "reference_ph phải trong khoảng 0–14")
    db.insert_sample(
        sample.sample_id.strip(), sample.reference_ph, sample.ph_source,
        sample.is_buffer or sample.ph_source == "buffer", sample.note, gio_vn(),
    )
    return {"ok": True, "sample": db.get_sample(sample.sample_id.strip())}


@app.get("/api/samples")
def danh_sach_mau():
    return {"samples": db.list_samples()}


# ------------------------------------------
# Ban ghi do
# ------------------------------------------
@app.post("/api/records")
def nhan_ban_ghi(payload: dict, x_device_token: Optional[str] = Header(default=None)):
    """Bo S3 POST ban ghi theo schema ssa.record.v1 (PROTOCOL.md muc 1)."""
    kiem_tra_token(x_device_token)
    sample_id = payload.get("sample_id")
    if not sample_id or not str(sample_id).strip():
        raise HTTPException(422, "Thiếu sample_id")
    if payload.get("raw_adc_voltage") is None:
        raise HTTPException(422, "Thiếu raw_adc_voltage (đặc trưng bắt buộc)")
    baseline_ph = None
    try:
        if payload.get("baseline_ph") is not None:
            baseline_ph = float(payload["baseline_ph"])
    except (TypeError, ValueError):
        baseline_ph = None
    ph_group = payload.get("ph_group") or ph_nhom_tu_ph(baseline_ph)
    record_id = db.insert_record(payload, ph_group, gio_vn(),
                                 payload.get("measured_at") or gio_vn())
    return {"ok": True, "record_id": record_id, "ph_group": ph_group}


@app.get("/api/records")
def lich_su(sample_id: Optional[str] = None, limit: int = Query(200, ge=1, le=2000),
            offset: int = Query(0, ge=0)):
    return {"records": db.list_records(sample_id, limit, offset)}


@app.get("/api/records/latest")
def ban_ghi_moi_nhat():
    danh_sach = db.list_records(None, 1, 0)
    if not danh_sach:
        raise HTTPException(404, "Chưa có bản ghi nào")
    return {"record": danh_sach[0]}


# ------------------------------------------
# Xuat CSV cho pipeline ML (PROTOCOL.md muc 4)
# ------------------------------------------
@app.get("/api/export/records.csv", response_class=Response)
def xuat_records_csv():
    hang = db.export_records_rows()
    buf = io.StringIO()
    cot = ["sample_id", "reference_ph", "ph_group", "is_buffer"] + \
        ["operator_id", "measured_at", "window_s", "sample_rate_hz", "n_samples",
         "raw_adc_voltage", "adc_std", "adc_min", "adc_max", "adc_amplitude",
         "slope_v_per_s", "stabilization_time_s", "temperature_c",
         "moisture_pct", "moisture_adc", "baseline_ph", "is_simulated"]
    writer = csv.DictWriter(buf, fieldnames=cot, extrasaction="ignore")
    writer.writeheader()
    for h in hang:
        h["is_buffer"] = 1 if h.get("is_buffer") else 0
        h["is_simulated"] = 1 if h.get("is_simulated") else 0
        writer.writerow(h)
    return Response(content=buf.getvalue(), media_type="text/csv; charset=utf-8")


@app.get("/api/export/samples.csv", response_class=Response)
def xuat_samples_csv():
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["sample_id", "reference_ph", "ph_source",
                                             "is_buffer", "note"], extrasaction="ignore")
    writer.writeheader()
    for s in db.list_samples():
        s["is_buffer"] = 1 if s["is_buffer"] else 0
        writer.writerow(s)
    return Response(content=buf.getvalue(), media_type="text/csv; charset=utf-8")


# ------------------------------------------
# Hang doi lenh (whitelist theo PROTOCOL.md muc 2.3)
# ------------------------------------------
@app.post("/api/commands")
def gui_lenh(lenh: CommandIn, x_device_token: Optional[str] = Header(default=None)):
    kiem_tra_token(x_device_token)
    if lenh.cmd not in config.ALLOWED_COMMANDS:
        raise HTTPException(422, f"Lệnh '{lenh.cmd}' không hợp lệ. "
                                 f"Cho phép: {', '.join(config.ALLOWED_COMMANDS)}")
    # kiem tra args toi thieu
    if lenh.cmd in ("START_MEASURE", "AUTO_MEASURE", "SET_SAMPLE_ID") and not str(lenh.args.get("sample_id", "")).strip():
        raise HTTPException(422, f"Lệnh {lenh.cmd} cần args.sample_id")
    if lenh.cmd == "AUTO_MEASURE":
        count = lenh.args.get("count")
        interval_s = lenh.args.get("interval_s")
        if not isinstance(count, int) or count < 1 or count > 100:
            raise HTTPException(422, "AUTO_MEASURE cần args.count trong khoảng 1-100")
        if not isinstance(interval_s, (int, float)) or interval_s < 0 or interval_s > 3600:
            raise HTTPException(422, "AUTO_MEASURE cần args.interval_s trong khoảng 0-3600")
    if lenh.cmd == "SET_LED_MODE" and lenh.args.get("mode") not in ("off", "solid", "blink", "rainbow"):
        raise HTTPException(422, "SET_LED_MODE cần args.mode ∈ off|solid|blink|rainbow")
    if lenh.cmd == "CAL_POINT" and (lenh.args.get("point") not in ("A", "B")
                                    or lenh.args.get("ph") is None):
        raise HTTPException(422, "CAL_POINT cần args.point ∈ A|B và args.ph")
    command_id = db.insert_command(lenh.cmd, lenh.args, lenh.device_id, gio_vn())
    return {"ok": True, "command_id": command_id, "pending": db.count_pending_commands()}


@app.get("/api/commands/next")
def lenh_tiep_theo(device_id: Optional[str] = None):
    """Thiet bi poll lay lenh (FIFO) — lay xong danh dau da gui."""
    lenh = db.pop_next_command(device_id)
    return {"command": lenh}


@app.get("/api/commands")
def trang_thai_lenh(pending: bool = False):
    return {"commands": db.list_commands(only_pending=pending)}


# ------------------------------------------
# AI giai thich (LLM API — de xuat muc D2)
# ------------------------------------------
@app.post("/api/explain")
def giai_thich_ban_ghi(body: ExplainIn):
    record = db.get_record(body.record_id)
    if record is None:
        raise HTTPException(404, f"Không có bản ghi id={body.record_id}")
    cache = db.get_explanation(body.record_id)
    # Luu ý quan trọng: lời giải thích LUẬT DỰ PHÒNG chỉ mang tính tạm thời.
    # Nếu LLM_API_KEY được điền sau (hoặc LLM hoạt động trở lại) thì bỏ qua
    # bản cache fallback để gọi lại LLM và ghi đè (INSERT OR REPLACE).
    if cache and (cache["provider"] == "llm" or not config.LLM_API_KEY):
        return {"record_id": body.record_id, "provider": cache["provider"],
                "text": cache["text"], "cached": True, "created_at": cache["created_at"]}
    try:
        noi_dung, nha_cc = llm.giai_thich(record)
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    db.save_explanation(body.record_id, noi_dung, nha_cc, gio_vn())
    return {"record_id": body.record_id, "provider": nha_cc, "text": noi_dung,
            "cached": False, "created_at": gio_vn()}


@app.get("/api/explain/{record_id}")
def doc_giai_thich(record_id: int):
    cache = db.get_explanation(record_id)
    if not cache:
        raise HTTPException(404, "Chưa có lời giải thích cho bản ghi này — gọi POST /api/explain")
    return {"record_id": record_id, "provider": cache["provider"], "text": cache["text"],
            "cached": True, "created_at": cache["created_at"]}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)