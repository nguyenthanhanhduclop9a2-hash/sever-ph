# ==========================================================
# SMART SOIL ADVISOR — BANG CAY TRONG THAM KHAO
# Khoang pH pho bien duoc tai lieu nong nghiep trich dan cho tung loai.
# LUU Y (khop de xuat muc C4): AI chi dien giai du lieu da do de tham khao,
# khong thay the phep do tham chieu hoac ket lieu dinh duong NPK.
# Nhom co the bo sung / chinh sua khoang pH khi co tai lieu chinh xac hon.
# ==========================================================

CAY_TRONG = [
    {"name": "Cà phê", "ph_min": 4.5, "ph_max": 6.0, "note": "ưa đất chua, giàu mùn, thoát nước tốt"},
    {"name": "Chè", "ph_min": 4.5, "ph_max": 5.5, "note": "ưa đất chua, không chịu được đất kiềm"},
    {"name": "Dứa (thơm)", "ph_min": 4.5, "ph_max": 5.5, "note": "khá chịu đựng đất chua"},
    {"name": "Khoai tây", "ph_min": 5.0, "ph_max": 6.0, "note": "giao thoa pH 5–6"},
    {"name": "Sầu riêng", "ph_min": 5.0, "ph_max": 6.5, "note": "đất chua nhẹ, thoát nước tốt"},
    {"name": "Dâu tây", "ph_min": 5.5, "ph_max": 6.5, "note": "chua nhẹ là lý tưởng"},
    {"name": "Khoai lang", "ph_min": 5.5, "ph_max": 6.5, "note": "chưa nhiều pH, đất cát pha"},
    {"name": "Cây lúa", "ph_min": 5.5, "ph_max": 6.5, "note": "đất ruộng chua nhẹ"},
    {"name": "Bưởi", "ph_min": 5.5, "ph_max": 6.5, "note": "chua nhẹ tới trung tính"},
    {"name": "Cây lan (đất/giá thể)", "ph_min": 5.5, "ph_max": 6.5, "note": "chua nhẹ"},
    {"name": "Chuối", "ph_min": 5.5, "ph_max": 7.0, "note": "thích nghi rộng, tốt nhất 6.0–6.5"},
    {"name": "Ngô (bắp)", "ph_min": 5.8, "ph_max": 7.0, "note": "chua nhẹ tới gần trung tính"},
    {"name": "Cà chua", "ph_min": 6.0, "ph_max": 6.8, "note": "gần trung tính"},
    {"name": "Ớt", "ph_min": 5.5, "ph_max": 6.8, "note": "rộng, tốt nhất 6.0–6.5"},
    {"name": "Cà rốt", "ph_min": 5.5, "ph_max": 7.0, "note": "rộng"},
    {"name": "Xoài", "ph_min": 5.5, "ph_max": 7.5, "note": "rộng, chịu được kiềm nhẹ"},
    {"name": "Mít", "ph_min": 5.5, "ph_max": 7.0, "note": "chua nhẹ tới trung tính"},
    {"name": "Đu đủ", "ph_min": 6.0, "ph_max": 7.0, "note": "gần trung tính, thoát nước tốt"},
    {"name": "Cam / quýt / chanh", "ph_min": 6.0, "ph_max": 7.0, "note": "gần trung tính"},
    {"name": "Hành", "ph_min": 6.0, "ph_max": 7.0, "note": "gần trung tính"},
    {"name": "Tỏi", "ph_min": 6.0, "ph_max": 7.5, "note": "trung tính tới kiềm nhẹ"},
    {"name": "Rau muống", "ph_min": 6.0, "ph_max": 7.5, "note": "rộng, dễ trồng"},
    {"name": "Cải xanh / cải ngọt", "ph_min": 6.0, "ph_max": 7.5, "note": "gần trung tính"},
    {"name": "Hoa hồng", "ph_min": 6.0, "ph_max": 7.0, "note": "gần trung tính, giàu mùn"},
    {"name": "Trầu bà", "ph_min": 6.0, "ph_max": 7.0, "note": "cây cảnh chịu rộng"},
    {"name": "Lô hội (nha đam)", "ph_min": 6.5, "ph_max": 7.5, "note": "trung tính tới kiềm nhẹ"},
]


def cay_phu_hop(ph):
    """Tra ve danh sach cay co khoang pH chua gia tri ph."""
    ket_qua = []
    for c in CAY_TRONG:
        if c["ph_min"] <= ph <= c["ph_max"]:
            ket_qua.append(c)
    # sap xep: cac cay co khoang phu hop "chat" (trung tam khoang gan pH) len truoc
    ket_qua.sort(key=lambda c: abs((c["ph_min"] + c["ph_max"]) / 2 - ph))
    return ket_qua
