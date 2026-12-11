# ==========================================================
# SMART SOIL ADVISOR — CAU HINH MAY CHU
# Doc file .env cung thu muc (KEY=VALUE). .env da duoc .gitignore
# (cam ket K trong de xuat: token/key khong dua len Git).
# ==========================================================
import os
from pathlib import Path

THU_MUC_SERVER = Path(__file__).resolve().parent


def _nap_env():
    """Nap .env (khong ghi de bien moi truong da co). Khong can thu vien ngoai."""
    env_file = THU_MUC_SERVER / ".env"
    if not env_file.exists():
        return
    for dong in env_file.read_text(encoding="utf-8").splitlines():
        dong = dong.strip()
        if not dong or dong.startswith("#") or "=" not in dong:
            continue
        khoa, gia_tri = dong.split("=", 1)
        khoa = khoa.strip()
        gia_tri = gia_tri.strip().strip('"').strip("'")
        os.environ.setdefault(khoa, gia_tri)


_nap_env()


def _env(khoa, mac_dinh):
    gia_tri = os.environ.get(khoa)
    if gia_tri is None or gia_tri == "":
        return mac_dinh
    return gia_tri


# --- CSDL & API ---
DB_PATH = _env("SSA_DB_PATH", str(THU_MUC_SERVER / "soil.db"))
DEVICE_TOKEN = _env("DEVICE_TOKEN", "")          # de trong = che do dev, khong xac thuc

# --- DICH VU AI GIAI THICH (LLM API — de xuat muc D2/F) ---
# Dich vu mac dinh: Z.ai (GLM) — API tuong thich OpenAI. Co the doi thanh:
#   OpenAI:  LLM_BASE_URL=https://api.openai.com/v1          LLM_MODEL=gpt-4o-mini
#   Ollama:  LLM_BASE_URL=http://localhost:11434/v1          LLM_MODEL=llama3.1
LLM_API_KEY = _env("LLM_API_KEY", "")
LLM_BASE_URL = _env("LLM_BASE_URL", "https://api.z.ai/api/paas/v4")
LLM_MODEL = _env("LLM_MODEL", "glm-4.5-flash")
LLM_TIMEOUT_S = float(_env("LLM_TIMEOUT_S", "45"))
# Neu goi LLM that bai va bien nay = true -> tra ve loi giai thich luat du phong
# (phuong an offline theo de xuat muc J). false -> bao loi 503.
LLM_FALLBACK_RULES = _env("LLM_FALLBACK_RULES", "true").lower() in ("1", "true", "yes")

# --- LENH DUOC PHEP (de xuat muc G: "thiet bi chi nhan lenh hop le") ---
ALLOWED_COMMANDS = (
    "START_MEASURE", "REPEAT_MEASURE", "AUTO_MEASURE", "SET_LED_MODE", "SET_SAMPLE_ID",
    "CAL_POINT", "CAL_SAVE", "CAL_CLEAR", "PING",
)

# --- Nguong nhom pH (de xuat muc F1) ---
PH_ACID_MAX = 6.5
PH_ALKALINE_MIN = 7.5
