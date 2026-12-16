# ==========================================================
# SMART SOIL ADVISOR — DASHBOARD (Streamlit + Plotly)
# 4 widget dung nhu bang G trong de xuat:
#   1. Giá trị pH hiện tại (thẻ chỉ số pH, nhiệt độ, độ ẩm, trạng thái ổn định)
#   2. Phân nhóm pH (biểu đồ cột)
#   3. Lịch sử đo (biểu đồ đường, lọc theo sample_id)
#   4. Đánh giá mô hình (MAE/RMSE của baseline và ML)
# Kèm: bảng lệnh xuống thiết bị (START_MEASURE, REPEAT_MEASURE, SET_LED_MODE,
# SET_SAMPLE_ID), đăng ký mẫu, AI giải thích tiếng Việt + đọc to bằng web TTS.
# Chay:  streamlit run dashboard/app.py
# ==========================================================
import json
import sys
import time
from pathlib import Path

import pandas as pd
import plotly.express as px
import requests
import streamlit as st
import streamlit.components.v1 as components

THU_MUC_DASHBOARD = Path(__file__).resolve().parent
MAC_DINH_METRICS = str(
    THU_MUC_DASHBOARD.parent / "ml" / "data" / "measured" / "metrics.json"
)

st.set_page_config(page_title="Smart Soil Advisor", page_icon="🌱", layout="wide")

NHOM_MAU = {"axit": "#d95f02", "gần trung tính": "#1b9e77", "kiềm": "#7570b3"}

st.markdown(
    """
    <style>
    :root {
        --primary-color: #287451;
        --st-primary-color: #287451;
        --soil-ink: #20352b;
        --soil-muted: #718078;
        --soil-green: #287451;
        --soil-leaf: #4b9b70;
        --soil-line: #e3ebe4;
        --soil-paper: #f3f7f3;
    }
    [data-testid="stAppViewContainer"] {
        background:
            radial-gradient(ellipse at 92% 0%, rgba(116, 172, 129, .10), transparent 30%),
            var(--soil-paper);
        color: var(--soil-ink);
    }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stMain"] .block-container {
        max-width: 1500px;
        padding: 2rem 2.4rem 3rem;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #173b2c 0%, #10281f 100%);
        border-right: 1px solid rgba(255,255,255,.08);
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
        color: #edf5ef;
    }
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
        color: #b6cbbd;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] > div,
    [data-testid="stSidebar"] [data-baseweb="input"] > div {
        background: rgba(255,255,255,.08);
        border-color: rgba(255,255,255,.18);
        border-radius: 12px;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] *,
    [data-testid="stSidebar"] input {
        color: #f5faf6;
    }
    [data-testid="stSidebar"] button[kind="primary"] {
        background: #79bd8b;
        border: 0;
        border-radius: 12px;
        color: #10281f;
        font-weight: 700;
    }
    [data-testid="stSidebar"] button[kind="secondary"] {
        border: 1px solid rgba(255,255,255,.25);
        border-radius: 12px;
        color: #edf5ef;
    }
    .dashboard-hero {
        position: relative;
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 24px;
        overflow: hidden;
        margin: 0 0 24px;
        padding: 30px 34px;
        border: 1px solid rgba(255,255,255,.15);
        border-radius: 24px;
        color: #f6fbf7;
        background:
            radial-gradient(circle at 86% 20%, rgba(167,213,159,.25), transparent 25%),
            linear-gradient(118deg, #173f2e 0%, #286846 58%, #43865b 100%);
        box-shadow: 0 18px 40px rgba(29,73,49,.16);
    }
    .dashboard-hero:after {
        position: absolute;
        right: 145px;
        bottom: -108px;
        width: 250px;
        height: 250px;
        border: 1px solid rgba(255,255,255,.12);
        border-radius: 50%;
        content: "";
        box-shadow: 0 0 0 28px rgba(255,255,255,.035), 0 0 0 58px rgba(255,255,255,.025);
        pointer-events: none;
    }
    .hero-kicker {
        margin-bottom: 10px;
        color: #c5e5ce;
        font-size: .73rem;
        font-weight: 700;
        letter-spacing: .16em;
        text-transform: uppercase;
    }
    .hero-title {
        margin: 0;
        color: #fff;
        font-size: clamp(1.8rem, 3vw, 2.5rem);
        font-weight: 750;
        letter-spacing: -.045em;
        line-height: 1.08;
        white-space: nowrap;
    }
    .hero-title span { color: #b9e4a8; }
    .hero-description {
        max-width: 620px;
        margin: 10px 0 0;
        color: #d7e9dc;
        font-size: 1rem;
    }
    .hero-status {
        z-index: 1;
        min-width: 220px;
        padding: 17px 20px;
        border: 1px solid rgba(255,255,255,.2);
        border-radius: 18px;
        background: rgba(9,35,23,.22);
        backdrop-filter: blur(8px);
    }
    .hero-status-label {
        color: #c5e5ce;
        font-size: .7rem;
        font-weight: 700;
        letter-spacing: .12em;
        text-transform: uppercase;
    }
    .hero-status-value {
        margin-top: 5px;
        color: #fff;
        font-size: 1.2rem;
        font-weight: 700;
    }
    .hero-status-detail {
        margin-top: 4px;
        color: #d7e9dc;
        font-size: .82rem;
    }
    .ph-scale-card {
        margin: 20px 0 8px;
        padding: 18px 22px 14px;
        border: 1px solid var(--soil-line);
        border-radius: 17px;
        background: #fff;
        box-shadow: 0 7px 22px rgba(33,67,46,.04);
    }
    .ph-scale-head {
        display: flex;
        justify-content: space-between;
        margin-bottom: 12px;
        color: var(--soil-muted);
        font-size: .84rem;
        font-weight: 600;
    }
    .ph-scale-head strong { color: var(--soil-ink); font-size: .95rem; }
    .ph-track {
        position: relative;
        height: 12px;
        border-radius: 99px;
        background: linear-gradient(90deg, #d98273 0%, #e6b365 43%, #8ab77e 50%,
                                   #75a982 54%, #8582b8 100%);
    }
    .ph-marker {
        position: absolute;
        top: 50%;
        width: 20px;
        height: 20px;
        border: 4px solid #fff;
        border-radius: 50%;
        background: #173f2e;
        box-shadow: 0 1px 7px rgba(25,57,38,.3);
        transform: translate(-50%, -50%);
    }
    .ph-scale-ticks {
        display: flex;
        justify-content: space-between;
        margin-top: 8px;
        color: #829087;
        font-size: .72rem;
    }
    [data-testid="stMetric"] {
        min-height: 118px;
        padding: 18px 20px;
        border: 1px solid var(--soil-line);
        border-radius: 18px;
        background: #fff;
        box-shadow: 0 7px 22px rgba(33,67,46,.045);
    }
    [data-testid="stMetricLabel"] p {
        color: var(--soil-muted);
        font-size: .83rem;
        font-weight: 600;
    }
    [data-testid="stMetricValue"] {
        color: var(--soil-ink);
        font-weight: 750;
        letter-spacing: -.035em;
    }
    [data-testid="stTabs"] [data-baseweb="tab-list"] {
        gap: 8px;
        padding: 7px;
        border: 1px solid var(--soil-line);
        border-radius: 15px;
        background: rgba(255,255,255,.82);
    }
    [data-testid="stTabs"] [data-baseweb="tab"] {
        height: 42px;
        padding: 0 17px;
        border-radius: 11px;
        color: #637168;
        font-weight: 600;
    }
    [data-testid="stTabs"] [role="tab"] {
        color: #53645a !important;
        opacity: 1 !important;
    }
    [data-testid="stTabs"] [role="tab"] * {
        color: inherit !important;
        opacity: 1 !important;
    }
    [data-testid="stTabs"] [aria-selected="true"] {
        background: #e7f2e8;
        color: #246340 !important;
        border-color: #287451 !important;
    }
    [data-testid="stTabs"] [data-baseweb="tab-highlight"] {
        background: var(--soil-green) !important;
        border-color: var(--soil-green) !important;
    }
    [data-testid="stTabs"] [data-testid="stTab"][aria-selected="true"]
    .react-aria-SelectionIndicator {
        background: var(--soil-green) !important;
    }
    [data-testid="stPlotlyChart"] {
        padding: 8px 10px 2px;
        border: 1px solid var(--soil-line);
        border-radius: 18px;
        background: #fff;
        box-shadow: 0 7px 22px rgba(33,67,46,.04);
    }
    [data-testid="stDataFrame"] {
        overflow: hidden;
        border: 1px solid var(--soil-line);
        border-radius: 15px;
        background: #fff;
    }
    [data-testid="stExpander"] {
        border: 1px solid var(--soil-line);
        border-radius: 14px;
        background: #fff;
    }
    [data-testid="stAlert"] { border-radius: 14px; }
    [data-testid="stButton"] button,
    [data-testid="stFormSubmitButton"] button {
        border-radius: 11px;
        font-weight: 650;
    }
    [data-testid="stButton"] button[kind="primary"],
    [data-testid="stFormSubmitButton"] button[kind="primary"] {
        border: 0;
        background: linear-gradient(135deg, #2e8057, #429365);
        box-shadow: 0 5px 13px rgba(40,116,81,.16);
    }
    h1, h2, h3 { color: var(--soil-ink); letter-spacing: -.025em; }
    [data-testid="stCaptionContainer"] { color: var(--soil-muted); }
    @media (max-width: 760px) {
        [data-testid="stMain"] .block-container { padding: 1rem 1rem 2rem; }
        .dashboard-hero { align-items: flex-start; flex-direction: column; padding: 24px; }
        .hero-title { white-space: normal; }
        .hero-status { width: 100%; }
        [data-testid="stTabs"] [data-baseweb="tab"] { padding: 0 10px; font-size: .82rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _lam_dep_bieu_do(fig, height=380):
    fig.update_layout(
        template="plotly_white",
        height=height,
        colorway=["#287451", "#77ad78", "#e7a84c", "#6486a5", "#9279a6"],
        font=dict(family="Arial, sans-serif", size=13, color="#263b30"),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        margin=dict(l=24, r=24, t=62, b=68),
        hovermode="closest",
        title=dict(x=0.035, xanchor="left", font=dict(size=16, color="#263b30")),
        legend=dict(orientation="h", yanchor="top", y=-0.12,
                    xanchor="left", x=0, title_text="", font=dict(size=11)),
        hoverlabel=dict(bgcolor="#173f2e", bordercolor="#173f2e",
                        font=dict(color="#ffffff", family="Arial, sans-serif")),
    )
    fig.update_xaxes(showgrid=True, gridcolor="#edf2ed", zeroline=False,
                     linecolor="#dce6dd", automargin=True)
    fig.update_yaxes(showgrid=True, gridcolor="#edf2ed", zeroline=False,
                     linecolor="#dce6dd", automargin=True)
    return fig


# ------------------------------------------
# Gọi API
# ------------------------------------------
def _url(duong_dan):
    return st.session_state.get("server_url", "https://feels-exist-merchants-excuse.trycloudflare.com").rstrip("/") + duong_dan


@st.cache_data(ttl=3, show_spinner=False)
def _get_json(url_full: str):
    phan_hoi = requests.get(url_full, timeout=5)
    phan_hoi.raise_for_status()
    return phan_hoi.json()


def api_get(duong_dan, ttl=3, tham_so=None):
    url = _url(duong_dan)
    if tham_so:
        url += "?" + "&".join(f"{k}={v}" for k, v in tham_so.items())
    return _get_json(url)


def api_post(duong_dan, du_lieu):
    phan_hoi = requests.post(_url(duong_dan), json=du_lieu, timeout=10)
    return phan_hoi


# ------------------------------------------
# Sidebar: máy chủ, tự làm mới, bảng lệnh, đăng ký mẫu
# ------------------------------------------
with st.sidebar:
    st.header("Smart Soil Advisor")
    server = st.text_input("Địa chỉ máy chủ", value="https://feels-exist-merchants-excuse.trycloudflare.com")
    st.session_state["server_url"] = server.strip() or "http://localhost:8000"

    try:
        suc_khoe = api_get("/api/health", ttl=5)
        st.success(f"Máy chủ OK — {suc_khoe['n_records']} bản ghi, "
                   f"{suc_khoe['n_samples']} mẫu, "
                   f"{suc_khoe['pending_commands']} lệnh chờ")
        llm_ok = suc_khoe.get("llm_configured")
        st.caption("AI giải thích: " + ("LLM API đã cấu hình ✅" if llm_ok
                   else "chưa có LLM_API_KEY (dùng luật dự phòng)"))
    except Exception:
        suc_khoe = None
        st.error("Không kết nối được máy chủ. Chạy:\n"
                 "`uvicorn server.main:app --port 8000`")

    tu_lam_moi = st.checkbox("Tự động làm mới 5 s", value=False,
                             help="Hữu ích khi đang trình diễn đo trực tiếp")

    st.divider()
    st.subheader("Lệnh xuống thiết bị")
    try:
        cac_mau = api_get("/api/samples", ttl=10)["samples"]
        ma_mau_ds = [s["sample_id"] for s in cac_mau]
    except Exception:
        ma_mau_ds = []
    ma_mau = st.selectbox("Mã mẫu (đã đăng ký)", ["(tự do nhập)"] + ma_mau_ds) \
        if ma_mau_ds else "(tự do nhập)"
    ma_mau_nhap = st.text_input("Nhập mã mẫu mới",
                                value="" if ma_mau != "(tự do nhập)" else "M001",
                                key="ma_mau_nhap")
    ma_mau_chon = ma_mau_nhap.strip() if ma_mau == "(tự do nhập)" else ma_mau
    danh_sach_nguoi_do = {
        "Nguyễn Thành Anh Đức": "OP1",
        "Trần Minh Quân": "OP2",
        "Nguyễn Lê Hoàng Hưng": "OP3",
        "Nguyễn Minh Nhật": "OP4",
        "Nguyễn Đình Vinh": "OP5",
    }
    ten_nguoi_do = st.selectbox("Người đo", list(danh_sach_nguoi_do.keys()))
    nguoi_do = danh_sach_nguoi_do[ten_nguoi_do]

    if suc_khoe is None:
        st.caption("Bật máy chủ để gửi lệnh.")
    else:
        if st.button("Bắt đầu đo (START_MEASURE)", use_container_width=True,
                     type="primary", disabled=not ma_mau_chon):
            try:
                api_post("/api/commands", {"cmd": "START_MEASURE",
                                           "args": {"sample_id": ma_mau_chon,
                                                    "operator_id": nguoi_do}}).raise_for_status()
                st.success(f"Đã xếp lệnh đo mẫu {ma_mau_chon} — bo S3 sẽ nhận trong ≤ 5 s")
            except Exception as e:
                st.error(f"Gửi lệnh lỗi: {e}")
        if st.button("↻ Đo lại (REPEAT_MEASURE)", use_container_width=True):
            try:
                api_post("/api/commands", {"cmd": "REPEAT_MEASURE"}).raise_for_status()
                st.success("Đã xếp lệnh đo lại")
            except Exception as e:
                st.error(f"Gửi lệnh lỗi: {e}")
        if st.button("SET_SAMPLE_ID", use_container_width=True,
                     disabled=not ma_mau_chon):
            try:
                api_post("/api/commands", {"cmd": "SET_SAMPLE_ID",
                                           "args": {"sample_id": ma_mau_chon}}).raise_for_status()
                st.success(f"Thiết bị sẽ dùng mẫu {ma_mau_chon} cho đo tự động")
            except Exception as e:
                st.error(f"Gửi lệnh lỗi: {e}")

# Tự động làm mới (đơn giản: chờ 5 s rồi chạy lại)
if tu_lam_moi and suc_khoe is not None:
    time.sleep(5)
    try:
        st.rerun()
    except AttributeError:
        st.experimental_rerun()

# ------------------------------------------
# Dữ liệu chung
# ------------------------------------------
try:
    ban_ghi_moi = api_get("/api/records/latest", ttl=2)["record"]
    lich_su = api_get("/api/records", ttl=3, tham_so={"limit": 1000})["records"]
    bang_mau = api_get("/api/samples", ttl=10)["samples"]
except Exception:
    ban_ghi_moi = None
    lich_su = []
    bang_mau = []

trang_thai_may_chu = "ĐANG KẾT NỐI" if suc_khoe is not None else "CHƯA KẾT NỐI"
st.markdown(
    f"""
    <section class="dashboard-hero">
      <div>
        <div class="hero-kicker">Smart agriculture · Soil insights</div>
        <h1 class="hero-title">Smart Soil <span>Advisor</span></h1>
        <p class="hero-description">
          Theo dõi pH, độ ẩm và nhiệt độ đất trong một giao diện trực quan.
        </p>
      </div>
      <div class="hero-status">
        <div class="hero-status-label">Trạng thái hệ thống</div>
        <div class="hero-status-value">🌱 {trang_thai_may_chu}</div>
        <div class="hero-status-detail">{len(lich_su):,} lượt đo · {len(bang_mau):,} mẫu</div>
      </div>
    </section>
    """,
    unsafe_allow_html=True,
)

tab_tong_quan, tab_lich_su, tab_ai, tab_mo_hinh, tab_mau = st.tabs(
    ["Tổng quan", "Lịch sử đo", "AI giải thích", "Đánh giá mô hình", "Đăng ký mẫu"])

# ------------------------------------------
# Widget 1: Giá trị pH hiện tại (thẻ chỉ số)
# ------------------------------------------
with tab_tong_quan:
    st.subheader("1. Giá trị pH hiện tại")
    st.caption('"Mẫu đất này có pH bao nhiêu và thiết bị đã đo ổn định chưa?" — bảng G đề xuất')
    if not ban_ghi_moi:
        st.info("Chưa có bản ghi nào. Hãy đo mẫu đầu tiên: **▶ Bắt đầu đo** ở sidebar "
                "(hoặc nút BOOT trên bo đo).")
    else:
        r = ban_ghi_moi
        nhom = r.get("ph_group") or "chưa rõ"
        cot1, cot2, cot3, cot4 = st.columns(4)
        cot1.metric("pH (baseline 2 điểm)", r.get("baseline_ph") or "—",
                    delta=nhom, delta_color="off")
        cot1.markdown(
            f"<span style='background:{NHOM_MAU.get(nhom, '#888')};color:#fff;"
            f"padding:2px 10px;border-radius:12px;font-size:0.8em'>{nhom}</span>",
            unsafe_allow_html=True)
        cot2.metric("Nhiệt độ (DS18B20)",
                    f"{r['temperature_c']} °C" if r.get("temperature_c") is not None else "—")
        cot3.metric("Độ ẩm đất", f"{r['moisture_pct']} %" if r.get("moisture_pct") is not None else "—")
        stab = r.get("stabilization_time_s")
        on_dinh = "ổn định" if (stab is not None and stab < 6.0) else "cần chờ"
        cot4.metric("Trạng thái đo", on_dinh,
                    delta=f"σ={r.get('adc_std')} V" if r.get("adc_std") is not None else None,
                    delta_color="off")
        st.caption(f"Mẫu: **{r['sample_id']}** | Người đo: {r.get('operator_id') or '—'} | "
                   f"Thiết bị: {r.get('device_id') or '—'} | "
                   f"Nhận lúc: {r.get('received_at', '')} | "
                   f"ID bản ghi: #{r.get('id')}")

    if (ban_ghi_moi and ban_ghi_moi.get("baseline_ph") is not None
            and pd.notna(ban_ghi_moi.get("baseline_ph"))):
        ph_value = float(ban_ghi_moi["baseline_ph"])
        ph_position = min(100, max(0, ph_value / 14 * 100))
        st.markdown(
            f"""
            <div class="ph-scale-card">
              <div class="ph-scale-head">
                <span>Thang pH đất</span>
                <strong>{ph_value:.2f} · {ban_ghi_moi.get('ph_group') or 'chưa rõ'}</strong>
              </div>
              <div class="ph-track">
                <span class="ph-marker" style="left:{ph_position:.2f}%"></span>
              </div>
              <div class="ph-scale-ticks">
                <span>0 · Axit</span><span>6.5</span><span>7.5</span><span>14 · Kiềm</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.divider()
    st.subheader("2. Phân nhóm pH của các mẫu đã đo")
    st.caption('"Mẫu thuộc nhóm axit, gần trung tính hay kiềm; các mẫu đã đo phân bố ra sao?"')
    if lich_su:
        df_phan_loai = pd.DataFrame([
            {"sample_id": x["sample_id"], "ph_group": x.get("ph_group") or "chưa rõ",
             "baseline_ph": x.get("baseline_ph")}
            for x in lich_su
        ])
        dem_nhom = df_phan_loai["ph_group"].value_counts().reset_index()
        dem_nhom.columns = ["nhom", "so_ban_ghi"]
        fig_nhom = px.bar(
            dem_nhom, x="so_ban_ghi", y="nhom", color="nhom",
            color_discrete_map=NHOM_MAU, orientation="h",
            category_orders={"nhom": ["axit", "gần trung tính", "kiềm", "chưa rõ"]},
            text="so_ban_ghi",
            labels={"nhom": "Nhóm pH", "so_ban_ghi": "Số bản ghi"},
            title="Số bản ghi theo nhóm pH",
        )
        _lam_dep_bieu_do(fig_nhom, 340)
        fig_nhom.update_layout(showlegend=False)
        fig_nhom.update_traces(textposition="outside", cliponaxis=False,
                               marker_line_width=0)
        fig_nhom.update_xaxes(title_text="Số bản ghi", rangemode="tozero")
        st.plotly_chart(fig_nhom, use_container_width=True)
        with st.expander("Xem phân bố theo số MẪU độc lập"):
            dem_mau = df_phan_loai.drop_duplicates("sample_id")["ph_group"].value_counts().reset_index()
            dem_mau.columns = ["nhom", "so_mau"]
            fig_mau = px.bar(
                dem_mau, x="so_mau", y="nhom", color="nhom",
                color_discrete_map=NHOM_MAU, orientation="h",
                category_orders={"nhom": ["axit", "gần trung tính", "kiềm", "chưa rõ"]},
                text="so_mau",
                labels={"nhom": "Nhóm pH", "so_mau": "Số mẫu độc lập"},
                title="Số mẫu độc lập theo nhóm pH",
            )
            _lam_dep_bieu_do(fig_mau, 300)
            fig_mau.update_layout(showlegend=False)
            fig_mau.update_traces(textposition="outside", cliponaxis=False,
                                  marker_line_width=0)
            fig_mau.update_xaxes(title_text="Số mẫu", rangemode="tozero")
            st.plotly_chart(fig_mau, use_container_width=True)
    else:
        st.info("Chưa có dữ liệu để phân nhóm.")

# ------------------------------------------
# Widget 3: Lịch sử đo
# ------------------------------------------
with tab_lich_su:
    st.subheader("3. Lịch sử đo")
    st.caption('"Phép đo có ổn định không; các lần đo và các mẫu khác nhau thế nào?"')
    if lich_su:
        df_lich_su = pd.DataFrame(lich_su)
        loc = st.multiselect("Lọc theo sample_id (để trống = tất cả)",
                             sorted(df_lich_su["sample_id"].unique().tolist()))
        df_loc = df_lich_su[df_lich_su["sample_id"].isin(loc)] if loc else df_lich_su
        df_loc = df_loc.sort_values("id")
        df_loc = df_loc.dropna(subset=["baseline_ph"]).copy()
        if not df_loc.empty:
            fig_ls = px.line(
                df_loc, x="id", y="baseline_ph", color="sample_id", markers=True,
                hover_data=["received_at", "reference_ph"],
                labels={"id": "Thứ tự bản ghi (ID)", "baseline_ph": "pH đo được",
                        "sample_id": "Mẫu", "received_at": "Thời điểm nhận",
                        "reference_ph": "pH tham chiếu"},
                title="Diễn biến pH theo thứ tự ghi nhận",
            )
            _lam_dep_bieu_do(fig_ls, 440)
            fig_ls.update_layout(showlegend=False)
            fig_ls.update_traces(mode="lines+markers", line=dict(width=2),
                                 marker=dict(size=7), connectgaps=True)
            fig_ls.update_xaxes(title_text="")
            # Khi mỗi mẫu chỉ mới có 1 bản ghi, các đường theo sample_id không có
            # đoạn nối. Thêm đường tổng để biểu đồ vẫn thể hiện diễn biến giữa các lần đo.
            if len(df_loc) > 1:
                fig_ls.add_scatter(
                    x=df_loc["id"], y=df_loc["baseline_ph"],
                    mode="lines+markers", name="Tất cả bản ghi",
                    line=dict(color="#287451", width=3),
                    marker=dict(color="#287451", size=7, line=dict(color="#ffffff", width=1)),
                    customdata=df_loc["received_at"],
                    hovertemplate="ID %{x}<br>pH: %{y:.2f}<br>Nhận lúc: %{customdata}<extra>Tất cả bản ghi</extra>",
                )
            fig_ls.update_yaxes(title_text="pH", range=[0, 14])
            # So sánh pH tham chiếu tại từng lần đo, nếu mẫu đã đăng ký.
            co_tham_chieu = df_loc["reference_ph"].notna().any()
            if co_tham_chieu:
                df_tham_chieu = df_loc.dropna(subset=["reference_ph"])
                fig_ls.add_scatter(
                    x=df_tham_chieu["id"], y=df_tham_chieu["reference_ph"],
                    mode="markers", name="pH tham chiếu",
                    marker=dict(color="#e17b58", symbol="diamond", size=10,
                                line=dict(color="#ffffff", width=1)),
                    hovertemplate="ID %{x}<br>pH tham chiếu: %{y:.2f}<extra></extra>",
                )
            st.plotly_chart(fig_ls, use_container_width=True)

            cot_a, cot_b = st.columns(2)
            with cot_a:
                fig_stab = px.box(df_loc, x="sample_id", y="stabilization_time_s",
                                  points="all",
                                  labels={"stabilization_time_s": "Thời gian ổn định (s)",
                                          "sample_id": "Mẫu"},
                                  title="Độ ổn định (stabilization_time_s)")
                _lam_dep_bieu_do(fig_stab, 360)
                fig_stab.update_layout(showlegend=False)
                fig_stab.update_traces(marker=dict(color="#168a63", size=6,
                                                   opacity=0.7),
                                       line=dict(color="#126b4d"))
                fig_stab.update_yaxes(title_text="Thời gian (giây)", rangemode="tozero")
                fig_stab.update_xaxes(tickangle=-25)
                st.plotly_chart(fig_stab, use_container_width=True)
            with cot_b:
                fig_moi = px.scatter(
                    df_loc, x="moisture_pct", y="baseline_ph", color="sample_id",
                    hover_data=["id", "received_at"],
                    labels={"moisture_pct": "Độ ẩm đất (%)", "baseline_ph": "pH đo được",
                            "sample_id": "Mẫu", "id": "ID bản ghi",
                            "received_at": "Thời điểm nhận"},
                    title="Mối liên hệ giữa độ ẩm và pH",
                )
                _lam_dep_bieu_do(fig_moi, 360)
                fig_moi.update_layout(showlegend=False)
                fig_moi.update_traces(marker=dict(size=9, opacity=0.8,
                                                   line=dict(width=1, color="#ffffff")))
                fig_moi.update_yaxes(title_text="pH", range=[0, 14])
                st.plotly_chart(fig_moi, use_container_width=True)
            st.dataframe(df_loc[["id", "received_at", "sample_id", "operator_id", "baseline_ph",
                                 "ph_group", "temperature_c", "moisture_pct",
                                 "stabilization_time_s"]].tail(50),
                         use_container_width=True, hide_index=True)
        else:
            st.info("Không có bản ghi cho lựa chọn này.")
    else:
        st.info("Chưa có lịch sử đo.")

# ------------------------------------------
# AI giải thích
# ------------------------------------------
with tab_ai:
    st.subheader("AI giải thích kết quả (tiếng Việt)")
    st.caption("Máy chủ gọi LLM API diễn giải dữ liệu đã đo — chỉ tham khảo, "
               "không thay thế phân tích phòng thí nghiệm (đề xuất C4).")
    if not lich_su:
        st.info("Chưa có bản ghi nào để giải thích.")
    else:
        df_chon = pd.DataFrame(lich_su)
        lua_chon = st.selectbox(
            "Chọn bản ghi",
            df_chon["id"].astype(str) + " — " + df_chon["sample_id"] + " — pH "
            + df_chon["baseline_ph"].astype(str),
        )
        record_id = int(lua_chon.split(" — ")[0])
        if st.button("Yêu cầu AI giải thích", type="primary"):
            with st.spinner("Đang gọi dịch vụ AI…"):
                try:
                    ket_qua = api_post("/api/explain", {"record_id": record_id})
                    if ket_qua.status_code >= 400:
                        st.error(ket_qua.json().get("detail", "Lỗi dịch vụ AI"))
                    else:
                        kq = ket_qua.json()
                        nha_cc = kq.get("provider")
                        if nha_cc == "llm":
                            st.success("Giải thích từ LLM API")
                        else:
                            st.warning("Dùng LUẬT DỰ PHÒNG (LLM chưa cấu hình/ không phản hồi) — "
                                       "kiểm tra server/.env")
                        st.markdown(kq["text"])
                        # Web TTS vi-VN — phương án phát tiếng Việt dự phòng (đề xuất J)
                        # Tự lọc và chọn giọng tiếng Việt của browser; nếu máy chưa cài
                        # giọng Việt thì cảnh báo + hướng dẫn cài (tránh đọc kiểu tiếng Anh).
                        st.divider()
                        components.html(
                            f"""
                            <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">
                              <button id="doc" style="padding:8px 14px;font-size:14px;
                                border-radius:8px;border:1px solid #888;cursor:pointer">
                                Đọc lời giải thích (TTS vi-VN)
                              </button>
                              <select id="giong" style="max-width:230px;font-size:12px"></select>
                              <select id="tocdo" style="font-size:12px">
                                <option value="0.8">Chậm 0.8×</option>
                                <option value="1" selected>Thường 1.0×</option>
                                <option value="1.15">Nhanh 1.15×</option>
                              </select>
                            </div>
                            <div id="trangthai" style="font-size:12px;margin-top:6px"></div>
                            <script>
                            const van_ban = {json.dumps(kq["text"])};
                            const stt = document.getElementById("trangthai");
                            function nap_giong() {{
                              const tat_ca = speechSynthesis.getVoices();
                              const giong_vi = tat_ca.filter(v =>
                                (v.lang || "").toLowerCase().startsWith("vi"));
                              const dung_duoc = giong_vi.length ? giong_vi : tat_ca;
                              const sel = document.getElementById("giong");
                              sel.innerHTML = "";
                              dung_duoc.forEach(v => {{
                                const o = document.createElement("option");
                                o.value = tat_ca.indexOf(v);
                                o.textContent = v.name + " (" + v.lang + ")";
                                sel.appendChild(o);
                              }});
                              if (giong_vi.length) {{
                                stt.textContent = "✔ Giọng tiếng Việt sẵn sàng: " + giong_vi[0].name;
                                stt.style.color = "#0a0";
                              }} else if (tat_ca.length) {{
                                stt.innerHTML = "⚠ Browser chưa có giọng tiếng Việt (đang dùng " +
                                  tat_ca[0].name + ") nên sẽ đọc kiểu tiếng Anh. Cài giọng Việt: " +
                                  "Windows Settings → Time &amp; Language → Language &amp; region → " +
                                  "Add a language → Tiếng Việt (tick Speech) → mở lại trình duyệt; " +
                                  "hoặc dùng Chrome khi online (có Google Tiếng Việt).";
                                stt.style.color = "#b60";
                              }} else {{
                                stt.textContent = "Đang nạp danh sách giọng đọc…";
                              }}
                            }}
                            nap_giong();
                            speechSynthesis.onvoiceschanged = nap_giong;
                            document.getElementById("doc").onclick = () => {{
                              speechSynthesis.cancel();
                              const u = new SpeechSynthesisUtterance(van_ban);
                              const sel = document.getElementById("giong");
                              const v = speechSynthesis.getVoices()[parseInt(sel.value || "0", 10)];
                              if (v) {{ u.voice = v; }}
                              u.lang = (v && v.lang) || "vi-VN";
                              u.rate = parseFloat(document.getElementById("tocdo").value);
                              speechSynthesis.speak(u);
                            }};
                            </script>
                            """,
                            height=250,
                        )
                except requests.exceptions.ConnectionError:
                    st.error("Không kết nối được máy chủ.")
        else:
            try:
                cache = api_get(f"/api/explain/{record_id}", ttl=1)
                st.caption(f"Đã có lời giải thích (nguồn: {cache['provider']}, "
                           f"lúc {cache['created_at']}) — nhấn nút để giải thích lại.")
            except Exception:
                pass

# ------------------------------------------
# Widget 4: Đánh giá mô hình
# ------------------------------------------
with tab_mo_hinh:
    st.subheader("4. Đánh giá mô hình: ML có cải thiện so với baseline?")
    st.caption('"Mô hình ML có cải thiện so với baseline không?" — MAE/RMSE của baseline và ML')
    duong_dan_metrics = st.text_input("Đường dẫn metrics.json", value=MAC_DINH_METRICS)
    p_metrics = Path(duong_dan_metrics)
    if not p_metrics.exists():
        st.info(
            "Chưa có kết quả dữ liệu đo thật. Chạy pipeline:\n\n"
            "```\npython ml/import_measurements.py --input <maudo.xlsx> "
            "--registered-samples <dangkymau.csv> --out ml/data/measured\n"
            "python ml/train_measured.py --data ml/data/measured/labeled.csv "
            "--out ml/data/measured --models-out ml/models\n```")
    else:
        metrics = json.loads(p_metrics.read_text(encoding="utf-8"))
        if "simulated" in str(metrics.get("data_file", "")):
            st.error("Từ chối hiển thị: metrics này đến từ dữ liệu giả lập, không dùng cho mô hình.")
        elif metrics.get("warning"):
            st.warning(metrics["warning"])
        ket_qua = metrics["results"]
        df_so_sanh = pd.DataFrame([
            {"mo_hinh": ten, "MAE (pH)": k["mae"], "RMSE (pH)": k["rmse"]}
            for ten, k in ket_qua.items()
        ])
        fig_mae = px.bar(
            df_so_sanh.melt(id_vars="mo_hinh"), x="mo_hinh", y="value",
            color="variable", barmode="group",
            color_discrete_map={"MAE (pH)": "#168a63", "RMSE (pH)": "#3b82f6"},
            text_auto=".3f",
            labels={"mo_hinh": "Mô hình", "value": "Sai số (pH)",
                    "variable": "Chỉ số"},
            title=f"Sai số dự đoán trên tập kiểm thử ({metrics['n_test_samples']} mẫu độc lập)",
        )
        _lam_dep_bieu_do(fig_mae, 390)
        fig_mae.update_traces(textposition="outside", cliponaxis=False)
        fig_mae.update_yaxes(title_text="Sai số (đơn vị pH)", rangemode="tozero")
        st.plotly_chart(fig_mae, use_container_width=True)
        cot1, cot2, cot3 = st.columns(3)
        cot1.metric("Mô hình tốt nhất", metrics["best_model"])
        cot2.metric("ML thắng baseline?",
                    "CÓ" if metrics["ml_beats_baseline"] else "CHƯA",
                    delta="đề xuất: MAE ML < baseline", delta_color="off")
        df_chi_so = pd.DataFrame([
            {"mo_hinh": ten, "Accuracy nhóm pH": k["group_accuracy"],
             "Macro-F1": k["macro_f1"], "std ổn định": k["stability_std_mean"]}
            for ten, k in ket_qua.items()
        ])
        cot_acc, cot_std = st.columns(2)
        with cot_acc:
            df_phan_loai = df_chi_so.melt(
                id_vars="mo_hinh", value_vars=["Accuracy nhóm pH", "Macro-F1"],
                var_name="chi_so", value_name="gia_tri",
            )
            fig_phan_loai = px.bar(
                df_phan_loai, x="mo_hinh", y="gia_tri", color="chi_so",
                barmode="group", text="gia_tri",
                color_discrete_map={"Accuracy nhóm pH": "#168a63",
                                    "Macro-F1": "#8b5cf6"},
                labels={"mo_hinh": "Mô hình", "gia_tri": "Tỷ lệ",
                        "chi_so": "Chỉ số"},
                title="Chất lượng phân loại nhóm pH",
            )
            _lam_dep_bieu_do(fig_phan_loai, 360)
            fig_phan_loai.update_traces(
                texttemplate="%{y:.1%}", textposition="outside", cliponaxis=False,
            )
            fig_phan_loai.update_yaxes(title_text="Tỷ lệ", range=[0, 1.12],
                                       tickformat=".0%")
            st.plotly_chart(fig_phan_loai, use_container_width=True)
        with cot_std:
            df_on_dinh = df_chi_so.dropna(subset=["std ổn định"])
            if not df_on_dinh.empty:
                fig_on_dinh = px.bar(
                    df_on_dinh, x="std ổn định", y="mo_hinh", orientation="h",
                    text="std ổn định",
                    labels={"mo_hinh": "Mô hình", "std ổn định": "Độ lệch chuẩn pH"},
                    title="Độ ổn định giữa các lần đo cùng mẫu",
                )
                _lam_dep_bieu_do(fig_on_dinh, 360)
                fig_on_dinh.update_layout(showlegend=False)
                fig_on_dinh.update_traces(
                    marker_color="#f59e0b", texttemplate="%{x:.3f}",
                    textposition="outside", cliponaxis=False,
                )
                fig_on_dinh.add_vline(
                    x=0.2, line_dash="dash", line_color="#dc2626",
                    annotation_text="Mục tiêu ≤ 0,2",
                    annotation_position="top",
                )
                fig_on_dinh.update_xaxes(title_text="Độ lệch chuẩn pH", rangemode="tozero")
                st.plotly_chart(fig_on_dinh, use_container_width=True)
        st.dataframe(df_chi_so, use_container_width=True, hide_index=True)
        with st.expander("Danh sách mẫu kiểm thử đã khóa (đề xuất F6)"):
            st.write(metrics.get("test_sample_ids"))
        with st.expander("Phân bố nhóm trong tập kiểm thử"):
            st.write(metrics.get("class_distribution_test"))

# ------------------------------------------
# Đăng ký mẫu
# ------------------------------------------
with tab_mau:
    st.subheader("Đăng ký mẫu (bảng mã mẫu → pH tham chiếu)")
    st.caption("Đây chính là 'bảng mẫu' của đề xuất F2: nhập 1 lần khi pha mẫu, "
               "script tự gán reference_ph cho mọi bản ghi của mẫu đó.")
    with st.form("form_mau"):
        cot1, cot2 = st.columns(2)
        ma_moi = cot1.text_input("Mã mẫu (sample_id)", value="M001",
                                 help="Đệm thì đặt BUF401 / BUF686")
        ph_tham_chieu = cot2.number_input("pH tham chiếu (reference_ph)", min_value=0.0,
                                          max_value=14.0, value=7.0, step=0.01,
                                          help="Đệm: theo nhãn chai; đất: theo máy đo tham chiếu")
        cot3, cot4 = st.columns(2)
        nguon_ph = cot3.selectbox("Nguồn pH", ["reference_meter", "buffer", "declared"])
        ghi_chu_moi = cot4.text_input("Ghi chú (loại đất, địa điểm…)")
        if st.form_submit_button("Đăng ký mẫu", type="primary"):
            try:
                phan_hoi = api_post("/api/samples", {
                    "sample_id": ma_moi.strip(), "reference_ph": float(ph_tham_chieu),
                    "ph_source": nguon_ph, "is_buffer": nguon_ph == "buffer",
                    "note": ghi_chu_moi,
                })
                if phan_hoi.status_code >= 400:
                    st.error(phan_hoi.json().get("detail", "Lỗi đăng ký mẫu"))
                else:
                    st.success(f"Đã đăng ký mẫu {ma_moi} (pH tham chiếu {ph_tham_chieu})")
                    st.cache_data.clear()  # làm mới danh sách mẫu & dữ liệu
            except requests.exceptions.ConnectionError:
                st.error("Không kết nối được máy chủ.")
    st.dataframe(pd.DataFrame(bang_mau), use_container_width=True, hide_index=True)
