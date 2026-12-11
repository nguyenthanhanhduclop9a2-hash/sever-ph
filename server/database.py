# ==========================================================
# SMART SOIL ADVISOR — LOP CO SO DU LIEU SQLite
# 4 bang: samples (bang ma mau), records (ban ghi do),
#         commands (hang doi lenh), explanations (cache loi giai thich AI)
# ==========================================================
import json
import sqlite3
import threading
from pathlib import Path

import config

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS samples (
    sample_id    TEXT PRIMARY KEY,
    reference_ph REAL NOT NULL,
    ph_source    TEXT NOT NULL DEFAULT 'reference_meter',
    is_buffer    INTEGER NOT NULL DEFAULT 0,
    note         TEXT,
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS records (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    received_at          TEXT NOT NULL,
    measured_at          TEXT,
    sample_id            TEXT NOT NULL,
    operator_id          TEXT,
    device_id            TEXT,
    schema_ver           TEXT,
    uptime_s             REAL,
    window_s             REAL,
    sample_rate_hz       REAL,
    n_samples            INTEGER,
    skip_s               REAL,
    raw_adc_voltage      REAL,
    adc_std              REAL,
    adc_min              REAL,
    adc_max              REAL,
    adc_amplitude        REAL,
    slope_v_per_s        REAL,
    stabilization_time_s REAL,
    temperature_c        REAL,
    moisture_pct         REAL,
    moisture_adc         INTEGER,
    baseline_ph          REAL,
    ph_group             TEXT,
    is_simulated         INTEGER NOT NULL DEFAULT 0,
    firmware             TEXT,
    raw_json             TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_records_sample ON records(sample_id);
CREATE TABLE IF NOT EXISTS commands (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at    TEXT NOT NULL,
    device_id     TEXT,
    cmd           TEXT NOT NULL,
    args_json     TEXT NOT NULL DEFAULT '{}',
    dispatched    INTEGER NOT NULL DEFAULT 0,
    dispatched_at TEXT
);
CREATE TABLE IF NOT EXISTS explanations (
    record_id  INTEGER PRIMARY KEY,
    text       TEXT NOT NULL,
    provider   TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

# Cot ban ghi dung cho xuat CSV / list (thu tu dung nhu PROTOCOL.md muc 4.1)
RECORD_COLS = [
    "sample_id", "operator_id", "measured_at", "window_s", "sample_rate_hz",
    "n_samples", "raw_adc_voltage", "adc_std", "adc_min", "adc_max",
    "adc_amplitude", "slope_v_per_s", "stabilization_time_s", "temperature_c",
    "moisture_pct", "moisture_adc", "baseline_ph", "is_simulated",
]
RECORD_COLS_FULL = ["id", "received_at"] + RECORD_COLS + ["schema_ver", "device_id",
                                                          "uptime_s", "skip_s", "ph_group", "firmware"]


def get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        Path(config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.executescript(SCHEMA)
        _conn.commit()
    return _conn


def _num(gia_tri):
    try:
        return float(gia_tri) if gia_tri is not None else None
    except (TypeError, ValueError):
        return None


# ---------------- samples ----------------
def insert_sample(sample_id: str, reference_ph: float, ph_source: str,
                  is_buffer: bool, note: str, created_at: str):
    with _lock:
        get_conn().execute(
            "INSERT OR REPLACE INTO samples VALUES (?,?,?,?,?,?)",
            (sample_id, float(reference_ph), ph_source, 1 if is_buffer else 0, note, created_at),
        )
        get_conn().commit()


def list_samples():
    with _lock:
        hang = get_conn().execute(
            "SELECT * FROM samples ORDER BY sample_id").fetchall()
    return [dict(h) for h in hang]


def get_sample(sample_id: str):
    with _lock:
        hang = get_conn().execute(
            "SELECT * FROM samples WHERE sample_id = ?", (sample_id,)).fetchone()
    return dict(hang) if hang else None


# ---------------- records ----------------
def insert_record(payload: dict, ph_group_suy_doan, received_at: str, measured_at: str) -> int:
    """Luu ban ghi. ph_group_suy_doan: nhom pH do server suy ra tu baseline_ph."""
    gia_tri = {
        "received_at": received_at,
        "measured_at": measured_at,
        "sample_id": str(payload.get("sample_id")),
        "operator_id": payload.get("operator_id"),
        "device_id": payload.get("device_id"),
        "schema_ver": payload.get("schema"),
        "uptime_s": _num(payload.get("uptime_s")),
        "window_s": _num(payload.get("window_s")),
        "sample_rate_hz": _num(payload.get("sample_rate_hz")),
        "n_samples": payload.get("n_samples"),
        "skip_s": _num(payload.get("skip_s")),
        "raw_adc_voltage": _num(payload.get("raw_adc_voltage")),
        "adc_std": _num(payload.get("adc_std")),
        "adc_min": _num(payload.get("adc_min")),
        "adc_max": _num(payload.get("adc_max")),
        "adc_amplitude": _num(payload.get("adc_amplitude")),
        "slope_v_per_s": _num(payload.get("slope_v_per_s")),
        "stabilization_time_s": _num(payload.get("stabilization_time_s")),
        "temperature_c": _num(payload.get("temperature_c")),
        "moisture_pct": _num(payload.get("moisture_pct")),
        "moisture_adc": payload.get("moisture_adc"),
        "baseline_ph": _num(payload.get("baseline_ph")),
        "ph_group": payload.get("ph_group") or ph_group_suy_doan,
        "is_simulated": 1 if payload.get("is_simulated") in (True, 1, "1", "true") else 0,
        "firmware": payload.get("firmware"),
        "raw_json": json.dumps(payload, ensure_ascii=False),
    }
    cot = ", ".join(gia_tri.keys())
    dau = ", ".join("?" for _ in gia_tri)
    with _lock:
        con = get_conn()
        con.execute(f"INSERT INTO records ({cot}) VALUES ({dau})", list(gia_tri.values()))
        con.commit()
        return con.execute("SELECT last_insert_rowid()").fetchone()[0]


def list_records(sample_id=None, limit=200, offset=0):
    sql = ("SELECT r.*, s.reference_ph, s.note AS sample_note, s.is_buffer "
           "FROM records r LEFT JOIN samples s ON s.sample_id = r.sample_id ")
    tham_so = []
    if sample_id:
        sql += "WHERE r.sample_id = ? "
        tham_so.append(sample_id)
    sql += "ORDER BY r.id DESC LIMIT ? OFFSET ?"
    tham_so += [int(limit), int(offset)]
    with _lock:
        hang = get_conn().execute(sql, tham_so).fetchall()
    ket_qua = []
    for h in hang:
        d = dict(h)
        d["is_simulated"] = bool(d["is_simulated"])
        d["is_buffer"] = bool(d["is_buffer"]) if d["is_buffer"] is not None else None
        ket_qua.append(d)
    return ket_qua


def get_record(record_id: int):
    with _lock:
        hang = get_conn().execute(
            "SELECT r.*, s.reference_ph, s.note AS sample_note, s.is_buffer, s.ph_source "
            "FROM records r LEFT JOIN samples s ON s.sample_id = r.sample_id "
            "WHERE r.id = ?", (record_id,)).fetchone()
    if hang is None:
        return None
    d = dict(hang)
    d["is_simulated"] = bool(d["is_simulated"])
    d["is_buffer"] = bool(d["is_buffer"]) if d["is_buffer"] is not None else None
    d["payload"] = json.loads(d["raw_json"])
    return d


def count_records():
    with _lock:
        return get_conn().execute("SELECT COUNT(*) FROM records").fetchone()[0]


def export_records_rows():
    """Tat ca ban ghi + reference_ph/ph_group cua sample (de xuat CSV co nhan)."""
    sql = ("SELECT r.id, r.received_at, r.measured_at, r.sample_id, s.reference_ph, "
           "r.ph_group, s.is_buffer, " + ", ".join("r." + c for c in RECORD_COLS[2:]) +
           " FROM records r LEFT JOIN samples s ON s.sample_id = r.sample_id "
           "ORDER BY r.id ASC")
    with _lock:
        hang = get_conn().execute(sql).fetchall()
    return [dict(h) for h in hang]


# ---------------- commands ----------------
def insert_command(cmd: str, args: dict, device_id: str | None, created_at: str) -> int:
    with _lock:
        con = get_conn()
        con.execute(
            "INSERT INTO commands (created_at, device_id, cmd, args_json) VALUES (?,?,?,?)",
            (created_at, device_id, cmd, json.dumps(args, ensure_ascii=False)),
        )
        con.commit()
        return con.execute("SELECT last_insert_rowid()").fetchone()[0]


def pop_next_command(device_id: str | None):
    """Lay lenh cu nhat chua gui (FIFO) va danh dau da gui."""
    with _lock:
        con = get_conn()
        hang = con.execute(
            "SELECT * FROM commands WHERE dispatched = 0 ORDER BY id ASC LIMIT 1").fetchone()
        if hang is None:
            return None
        con.execute("UPDATE commands SET dispatched = 1, dispatched_at = datetime('now') WHERE id = ?",
                    (hang["id"],))
        con.commit()
    lenh = dict(hang)
    lenh["args"] = json.loads(lenh["args_json"])
    lenh["dispatched"] = True
    return lenh


def list_commands(only_pending=False, limit=50):
    sql = "SELECT * FROM commands "
    if only_pending:
        sql += "WHERE dispatched = 0 "
    sql += "ORDER BY id DESC LIMIT ?"
    with _lock:
        hang = get_conn().execute(sql, (int(limit),)).fetchall()
    ket_qua = []
    for h in hang:
        d = dict(h)
        d["args"] = json.loads(d["args_json"])
        d["dispatched"] = bool(d["dispatched"])
        ket_qua.append(d)
    return ket_qua


def count_pending_commands():
    with _lock:
        return get_conn().execute(
            "SELECT COUNT(*) FROM commands WHERE dispatched = 0").fetchone()[0]


# ---------------- explanations ----------------
def save_explanation(record_id: int, text: str, provider: str, created_at: str):
    with _lock:
        con = get_conn()
        con.execute("INSERT OR REPLACE INTO explanations VALUES (?,?,?,?)",
                    (record_id, text, provider, created_at))
        con.commit()


def get_explanation(record_id: int):
    with _lock:
        hang = get_conn().execute(
            "SELECT * FROM explanations WHERE record_id = ?", (record_id,)).fetchone()
    return dict(hang) if hang else None
