# ==========================================================
# SMART SOIL ADVISOR — DICH VU AI GIAI THICH TIENG VIET (de xuat muc D2)
# Duong chinh: goi LLM API tuong thich OpenAI (Z.ai GLM / OpenAI / Ollama...).
# Du phong: sinh loi giai thich theo luat neu LLM khong cau hinh/that bai
#           (phuong an offline theo de xuat muc J — bat/tat qua LLM_FALLBACK_RULES).
# ==========================================================
import httpx

import config
from plants import CAY_TRONG, cay_phu_hop


def _dinh_dang_ban_ghi(record: dict) -> str:
    nhiet = record.get("temperature_c")
    return (
        "Dữ liệu đo được:\n"
        f"- Mã mẫu: {record.get('sample_id')}\n"
        f"- pH (baseline 2 điểm): {record.get('baseline_ph')}\n"
        f"- Nhóm pH: {record.get('ph_group')}\n"
        f"- Độ ẩm đất: {record.get('moisture_pct')} %\n"
        f"- Nhiệt độ: {nhiet} °C\n"
        f"- Thời gian ổn định tín hiệu: {record.get('stabilization_time_s')} s\n"
        f"- Độ lệch chuẩn tín hiệu trong cửa sổ đo: {record.get('adc_std')} V\n"
    )


def _dinh_dang_cay(danh_sach_cay, toi_da=6):
    if not danh_sach_cay:
        return "(không có cây nào trong bảng tham khảo có khoảng pH trùng)"
    dong = []
    for c in danh_sach_cay[:toi_da]:
        dong.append(f"- {c['name']} (pH {c['ph_min']}–{c['ph_max']}; {c['note']})")
    return "\n".join(dong)


def _prompt_he_thong():
    return (
        "Bạn là trợ lý nông nghiệp của đồ án Smart Soil Advisor (đo pH, độ ẩm, nhiệt độ đất). "
        "Hãy giải thích kết quả đo bằng TIẾNG VIỆT có dấu, ngắn gọn (tối đa ~150 từ), theo cấu trúc: "
        "(1) mẫu thuộc nhóm axit/gần trung tính/kiềm và ý nghĩa; "
        "(2) gợi ý 3–5 cây trồng phù hợp dựa trên bảng cây được cung cấp; "
        "(3) một lưu ý cải tạo đất ngắn. "
        "Chỉ diễn giải dữ liệu đã đo để THAM KHẢO; không kết luận dinh dưỡng NPK, "
        "không thay thế phép đo phòng thí nghiệm. Không dùng ký hiệu markdown."
    )


def _goi_llm(record: dict, cay_sap_xep) -> str:
    """Goi chat/completions tuong thich OpenAI. Nem exception neu loi."""
    body = {
        "model": config.LLM_MODEL,
        "temperature": 0.4,
        "max_tokens": 400,
        "messages": [
            {"role": "system", "content": _prompt_he_thong()},
            {
                "role": "user",
                "content": (
                    _dinh_dang_ban_ghi(record)
                    + "\nBảng cây trồng tham khảo phù hợp (đã sắp xếp theo độ gần pH):\n"
                    + _dinh_dang_cay(cay_sap_xep)
                ),
            },
        ],
    }
    headers = {"Authorization": f"Bearer {config.LLM_API_KEY}"}
    with httpx.Client(timeout=config.LLM_TIMEOUT_S) as client:
        phan_hoi = client.post(
            f"{config.LLM_BASE_URL.rstrip('/')}/chat/completions",
            json=body, headers=headers,
        )
        phan_hoi.raise_for_status()
        du_lieu = phan_hoi.json()
    return du_lieu["choices"][0]["message"]["content"].strip()


def _luat_du_phong(record: dict, cay_sap_xep) -> str:
    """Loi giai thich theo luat — chi dung khi LLM khong kha dung (LLM_FALLBACK_RULES=true)."""
    ph = record.get("baseline_ph")
    nhom = record.get("ph_group") or "không xác định"
    phan_nhom = {
        "axit": "mẫu đất thiên về axit (pH < 6.5): nhiều cây ưa đất chua vẫn phát triển tốt, "
                "cây ưa trung tính có thể thiếu hấp thu một số nguyên tố",
        "gần trung tính": "mẫu đất gần trung tính (pH 6.5–7.5): khoảng tối ưu cho đa số cây trồng",
        "kiềm": "mẫu đất thiên về kiềm (pH > 7.5): nên cân nhắc cây chịu kiềm hoặc cải tạo bằng "
                "phân hữu cơ, lưu huỳnh theo hướng dẫn chuyên môn",
    }.get(nhom, "nhóm pH chưa xác định được")
    do_am = record.get("moisture_pct")
    nhan_xet_do_am = ""
    if do_am is not None:
        if do_am < 30:
            nhan_xet_do_am = " Độ ẩm đất khá thấp — nên tưới ẩm trước khi đo lại để kết quả đại diện hơn."
        elif do_am > 80:
            nhan_xet_do_am = " Độ ẩm đất rất cao — nước chiết có thể làm pH đọc được lệch, nên đo khi đất ẩm vừa phải."
    goi_y = ", ".join(c["name"] for c in cay_sap_xep[:5]) if cay_sap_xep else \
        "hãy tham chiếu bảng cây trồng trong dashboard"
    return (
        f"Kết quả đo cho thấy {phan_nhom}.{nhan_xet_do_am} "
        f"Một số cây tham khảo phù hợp: {goi_y}. "
        "(Lưu ý: đây là lời giải thích dự phòng theo luật vì dịch vụ LLM chưa cấu hình hoặc không "
        "phản hồi — kiểm tra các biến LLM_* trong file server/.env. Kết quả chỉ mang tính tham khảo, "
        "không thay thế phân tích phòng thí nghiệm.)"
    )


def giai_thich(record: dict):
    """Tra ve (noi_dung, nha_cung_cap). record la dict gom payload + reference_ph (neu co)."""
    ph = record.get("baseline_ph")
    cay = cay_phu_hop(ph) if ph is not None else []
    if config.LLM_API_KEY:
        try:
            return _goi_llm(record, cay), "llm"
        except Exception as e:
            if not config.LLM_FALLBACK_RULES:
                raise RuntimeError(
                    f"LLM API lỗi: {e} (tắt LLM_FALLBACK_RULES để dùng luật dự phòng)") from e
            print("LLM API lỗi, chuyển luật dự phòng:", e)
            return _luat_du_phong(record, cay), "fallback_rules"
    if config.LLM_FALLBACK_RULES:
        return _luat_du_phong(record, cay), "fallback_rules"
    raise RuntimeError("Chưa cấu hình LLM_API_KEY trong server/.env và LLM_FALLBACK_RULES=false")
