"""
app.py — CSU-eMed 主入口 & 路由
慢性荨麻疹（CSU）II 期临床试验数据审阅平台
"""
import os, io, sys
from pathlib import Path

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px

# 确保项目根目录在 path
sys.path.insert(0, str(Path(__file__).parent))

from shared.auth import require_login, current_user, current_role, logout, is_admin
from shared.db import (
    set_db_dir, save_review_log, load_review_log,
    get_all_review_progress, get_review_stats, get_review_status,
)
from shared.styles import inject_global_css
from shared.nav import inject_topbar, render_nav_buttons
from shared.data_loader import (
    load_study_data, list_studies, get_study_file,
    get_subject_list, get_subject_dm, get_subject_dose_group,
    get_visit_num, get_display_name, get_strict_rank,
    STRICT_ORDER, DISPLAY_NAME, CATEGORY_MAP,
    set_db_dir as set_loader_db_dir,
)
from medical_engine import load_data, get_patient_queries, DataBundle
from desktop_data import (
    build_metric_summaries, build_plot_df, build_gantt_rows,
    build_uas7_trend_data,
)
from mobile_ui import render_mobile

# ── 页面配置 ──────────────────────────────────────────────
st.set_page_config(
    page_title="CSU-eMed",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# PWA meta
st.markdown("""
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="CSU-eMed 荨麻疹审阅">
<meta name="theme-color" content="#6366f1">
<link rel="manifest" href="data:application/json;base64,eyJuYW1lIjoiQ1NVLWVNZWQiLCJzaG9ydF9uYW1lIjoiQ1NVLWVNZWQiLCJkaXNwbGF5Ijoic3RhbmRhbG9uZSIsInRoZW1lX2NvbG9yIjoiIzYzNjZmMSJ9">
""", unsafe_allow_html=True)

# ── 全局初始化 ────────────────────────────────────────────
inject_global_css()
require_login()

# 数据目录
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)
set_db_dir(DATA_DIR)
set_loader_db_dir(DATA_DIR)


def _detect_mobile() -> bool:
    """简单的移动端检测"""
    return st.session_state.get("force_mobile", False)


# ── 数据加载 ──────────────────────────────────────────────

@st.cache_data(ttl=3600, show_spinner="加载研究数据...")
def _load_cached(file_path: str):
    return load_study_data(file_path)


def _init_study_data():
    """初始化研究数据"""
    if "study_data" in st.session_state and st.session_state["study_data"]:
        return

    studies = list_studies(DATA_DIR)

    if not studies:
        # 上传界面
        st.markdown("## 🧬 CSU-eMed 荨麻疹审阅平台")
        st.info("请上传研究数据 Excel 文件（.xlsx）以开始审阅")

        uploaded = st.file_uploader("上传数据文件", type=["xlsx"], key="data_upload")
        if uploaded:
            study_name = uploaded.name.replace(".xlsx", "").replace(" ", "_")
            study_dir = os.path.join(DATA_DIR, study_name)
            os.makedirs(study_dir, exist_ok=True)
            file_path = os.path.join(study_dir, uploaded.name)
            with open(file_path, "wb") as f:
                f.write(uploaded.getvalue())
            st.success(f"✅ 文件已保存到 {study_name}/")
            st.session_state["current_study"] = study_name
            st.rerun()

        # 或使用测试数据
        test_file = os.path.join(DATA_DIR, "CSU-2025-001", "test_data.xlsx")
        if os.path.exists(test_file):
            st.info("检测到测试数据，点击下方按钮加载")
            if st.button("📂 加载测试数据"):
                st.session_state["current_study"] = "CSU-2025-001"
                st.rerun()

        st.stop()

    # 选择研究
    if "current_study" not in st.session_state:
        st.session_state["current_study"] = studies[0]

    study_name = st.session_state["current_study"]
    file_path = get_study_file(study_name, DATA_DIR)

    if file_path is None:
        st.error(f"研究 {study_name} 下未找到 xlsx 文件")
        st.stop()

    data = _load_cached(file_path)
    bundle = load_data(file_path)

    st.session_state["study_data"] = data
    st.session_state["bundle"] = bundle
    st.session_state["file_path"] = file_path

    # 受试者列表
    subjects = get_subject_list(data.get("DS"))
    if not subjects and data.get("DM") is not None:
        subjects = sorted(data["DM"]["受试者代码"].unique().tolist())
    st.session_state["subjects"] = subjects
    st.session_state.setdefault("curr_idx", 0)
    st.session_state.setdefault("active_page", "review")


_init_study_data()

# 验证数据是否加载
if "study_data" not in st.session_state or not st.session_state.get("subjects"):
    st.warning("未加载数据或无受试者")
    st.stop()

data = st.session_state["study_data"]
bundle: DataBundle = st.session_state["bundle"]
subjects = st.session_state["subjects"]
curr_idx = st.session_state.get("curr_idx", 0)
curr_idx = min(curr_idx, len(subjects) - 1)
subject_id = subjects[curr_idx]

# ── 侧边栏 ───────────────────────────────────────────────

with st.sidebar:
    # 用户 & 研究
    st.markdown(f"**👤 {current_user()}** ({current_role()})")
    studies = list_studies(DATA_DIR)
    if len(studies) > 1:
        sel_study = st.selectbox("研究", studies,
                                 index=studies.index(st.session_state.get("current_study", studies[0])),
                                 key="study_selector")
        if sel_study != st.session_state.get("current_study"):
            st.session_state["current_study"] = sel_study
            st.session_state.pop("study_data", None)
            st.rerun()

    if st.button("🚪 退出登录", use_container_width=True):
        logout()

    st.divider()

    # 搜索
    search = st.text_input("🔍 搜索受试者", key="subj_search")
    if search:
        matches = [s for s in subjects if search.upper() in s.upper()]
        if matches:
            sel = st.selectbox("匹配结果", matches, key="search_match")
            if sel and st.button("跳转"):
                st.session_state["curr_idx"] = subjects.index(sel)
                st.rerun()

    # 受试者信息卡片
    dm_info = get_subject_dm(data.get("DM"), subject_id)
    dose_group = get_subject_dose_group(data.get("DS"), subject_id)

    st.markdown(f"""
    <div class="compact-card">
        <div style="font-size:22px;font-weight:700;color:#e2e8f0;">{subject_id}</div>
        <div style="margin-top:8px;font-size:13px;color:#94a3b8;">
            {dm_info.get('年龄', '-')}岁 · {dm_info.get('性别', '-')} · {dose_group}
        </div>
        <div style="font-size:12px;color:#64748b;margin-top:4px;">
            体重 {dm_info.get('体重', '-')}kg · BMI {dm_info.get('BMI', '-')} ·
            病程 {dm_info.get('病程', '-')}月
        </div>
    </div>
    """, unsafe_allow_html=True)

    # 疗效快照
    summaries = build_metric_summaries(
        subject_id, data.get("LB"), data.get("UAS"), data.get("PRO"), data.get("VS")
    )

    uas7_s = next((s for s in summaries if s["name"] == "UAS7"), None)
    uct_s = next((s for s in summaries if s["name"] == "UCT"), None)
    dlqi_s = next((s for s in summaries if s["name"] == "DLQI"), None)

    # Check rescue medication
    has_rescue = False
    if data.get("CM") is not None:
        sub_cm = data["CM"][data["CM"]["受试者代码"] == subject_id]
        if "是否急救用药" in sub_cm.columns:
            has_rescue = sub_cm["是否急救用药"].isin(["是", "Yes", "Y", "抗组胺药", "短程激素"]).any()

    snapshot_html = '<div class="glass-card"><div style="font-size:13px;font-weight:600;color:#e2e8f0;margin-bottom:8px;">📊 疗效快照</div>'
    if uas7_s:
        cp = uas7_s.get("change_pct")
        color = "#10b981" if cp and cp < 0 else "#ef4444" if cp and cp > 0 else "#94a3b8"
        snapshot_html += f'<div style="font-size:12px;color:#94a3b8;">UAS7: <span style="color:{color};font-weight:700;">{uas7_s["latest"] if uas7_s["latest"] is not None else "-"}</span> ({cp:+.0f}% vs 基线)' if cp is not None else f'<div style="font-size:12px;color:#94a3b8;">UAS7: {uas7_s["latest"] if uas7_s["latest"] is not None else "-"}'
        snapshot_html += '</div>'
    if uct_s:
        uct_ok = uct_s["latest"] is not None and uct_s["latest"] >= 12
        uct_color = "#10b981" if uct_ok else "#ef4444"
        snapshot_html += f'<div style="font-size:12px;color:#94a3b8;">UCT: <span style="color:{uct_color};font-weight:700;">{uct_s["latest"] if uct_s["latest"] is not None else "-"}</span> {"✅达标" if uct_ok else "❌未达标"}</div>'
    if dlqi_s:
        snapshot_html += f'<div style="font-size:12px;color:#94a3b8;">DLQI: {dlqi_s["latest"] if dlqi_s["latest"] is not None else "-"}</div>'
    if has_rescue:
        snapshot_html += '<div style="font-size:12px;color:#f59e0b;">🚨 使用过急救用药</div>'
    snapshot_html += '</div>'
    st.markdown(snapshot_html, unsafe_allow_html=True)

    # 审阅进度
    review_stats = get_review_stats()
    total_subj = len(subjects)
    reviewed = review_stats.get("reviewed", 0)
    progress = reviewed / total_subj if total_subj > 0 else 0
    st.progress(progress)
    st.caption(f"已审阅 {reviewed}/{total_subj} ({progress*100:.0f}%)")

    # 医学引擎提示
    queries = get_patient_queries(subject_id, bundle)
    if queries:
        q_html = '<div class="glass-card"><div style="font-size:13px;font-weight:600;color:#e2e8f0;margin-bottom:8px;">🤖 医学提示</div>'
        for q in queries[:5]:
            icon = {"CRITICAL": "⛔", "HIGH": "🔴", "MEDIUM": "🟡", "LOW": "🔵"}.get(q.severity, "⚪")
            q_html += f'<div style="font-size:11px;color:#cbd5e1;margin-bottom:4px;">{icon} {q.test_item}: {q.detail[:60]}...</div>'
        if len(queries) > 5:
            q_html += f'<div style="font-size:11px;color:#64748b;">... 共 {len(queries)} 条提示</div>'
        q_html += '</div>'
        st.markdown(q_html, unsafe_allow_html=True)


# ── 路由 ──────────────────────────────────────────────────

active_page = st.session_state.get("active_page", "review")

# Routing is done at the bottom after all functions are defined


# ── 桌面端主界面 ──────────────────────────────────────────

def _render_desktop():
    # 顶栏
    inject_topbar(subject_id, dose_group, len(subjects), curr_idx,
                  st.session_state.get("current_study", ""),
                  "个体审阅")
    render_nav_buttons(len(subjects))

    # ═══ 1. 疗效仪表板 ═══════
    st.markdown("### 📊 疗效仪表板")

    kpi_cols = st.columns(4)

    # UAS7 KPI
    with kpi_cols[0]:
        uas7_s = next((s for s in summaries if s["name"] == "UAS7"), None)
        if uas7_s:
            val = uas7_s["latest"]
            bl = uas7_s["baseline"]
            cp = uas7_s["change_pct"]
            val_color = "#10b981" if val is not None and val <= 6 else "#f59e0b" if val is not None and val <= 16 else "#ef4444"
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">UAS7</div>
                <div class="kpi-value" style="color:{val_color};">{val if val is not None else '-'}</div>
                <div class="kpi-sub">基线 {bl if bl is not None else '-'} | {f'{cp:+.0f}%' if cp is not None else '-'}</div>
            </div>
            """, unsafe_allow_html=True)

    # UCT KPI
    with kpi_cols[1]:
        uct_s = next((s for s in summaries if s["name"] == "UCT"), None)
        if uct_s:
            val = uct_s["latest"]
            ok = val is not None and val >= 12
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">UCT</div>
                <div class="kpi-value" style="color:{'#10b981' if ok else '#ef4444'};">{val if val is not None else '-'}</div>
                <div class="kpi-sub">{'✅ 控制良好' if ok else '❌ 未达标'}</div>
            </div>
            """, unsafe_allow_html=True)

    # DLQI KPI
    with kpi_cols[2]:
        dlqi_s = next((s for s in summaries if s["name"] == "DLQI"), None)
        if dlqi_s:
            val = dlqi_s["latest"]
            bl = dlqi_s["baseline"]
            if val is not None:
                if val <= 1:
                    grade = "无影响"
                elif val <= 5:
                    grade = "轻微"
                elif val <= 10:
                    grade = "中度"
                elif val <= 20:
                    grade = "重度"
                else:
                    grade = "极重度"
            else:
                grade = "-"
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-label">DLQI</div>
                <div class="kpi-value">{val if val is not None else '-'}</div>
                <div class="kpi-sub">{grade} | 基线 {bl if bl is not None else '-'}</div>
            </div>
            """, unsafe_allow_html=True)

    # 急救用药 KPI
    with kpi_cols[3]:
        rescue_count = 0
        rescue_last = "-"
        if data.get("CM") is not None:
            sub_cm = data["CM"][data["CM"]["受试者代码"] == subject_id]
            if "是否急救用药" in sub_cm.columns:
                rescue = sub_cm[sub_cm["是否急救用药"].isin(["是", "Yes", "Y", "抗组胺药", "短程激素"])]
                rescue_count = len(rescue)
                if not rescue.empty and "开始日期" in rescue.columns:
                    rescue_last = str(rescue.iloc[-1].get("开始日期", "-"))[:10]
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">急救用药</div>
            <div class="kpi-value" style="color:{'#ef4444' if rescue_count > 0 else '#10b981'};">
                {rescue_count} 次</div>
            <div class="kpi-sub">最近: {rescue_last}</div>
        </div>
        """, unsafe_allow_html=True)

    # UAS7 趋势大图
    trend_data = build_uas7_trend_data(subject_id, data.get("UAS"), data.get("AE"), data.get("CM"))
    if trend_data and trend_data.get("uas7"):
        fig = go.Figure()

        # UAS7 主线
        fig.add_trace(go.Scatter(
            x=trend_data["visits"], y=trend_data["uas7"],
            mode="lines+markers", name="UAS7",
            line=dict(color="#6366f1", width=3),
            marker=dict(size=8, color="#6366f1"),
            fill="tozeroy", fillcolor="rgba(99,102,241,0.1)",
        ))

        # 参考线
        fig.add_hline(y=6, line_dash="dot", line_color="#10b981",
                      annotation_text="UAS7=6 完全应答")
        fig.add_hline(y=16, line_dash="dot", line_color="#f59e0b",
                      annotation_text="UAS7=16")

        # 急救用药标记
        for rd in trend_data.get("rescue_dates", []):
            fig.add_vline(x=rd, line_dash="dot", line_color="#ef4444",
                         annotation_text="🚨")

        fig.update_layout(
            title="UAS7 趋势",
            height=350, margin=dict(l=40, r=20, t=50, b=40),
            yaxis=dict(range=[0, 42], title="UAS7 (0-42)"),
            xaxis_title="访视",
            template="plotly_white",
            showlegend=True,
        )
        st.plotly_chart(fig, use_container_width=True)

    # ═══ 2. AE/CM/EX 甘特图 ═══════
    st.markdown("### 📋 AE / CM / EX 时间线")
    gantt_rows = build_gantt_rows(subject_id, data.get("AE"), data.get("CM"), data.get("EX"))
    if gantt_rows:
        gantt_df_rows = []
        for i, r in enumerate(gantt_rows):
            start = pd.to_datetime(r.get("start"), errors="coerce")
            end = pd.to_datetime(r.get("end"), errors="coerce")
            if pd.isna(start):
                continue
            if pd.isna(end):
                end = start + pd.Timedelta(days=1)
            if end <= start:
                end = start + pd.Timedelta(days=1)
            gantt_df_rows.append({
                "Task": f"[{r['type']}] {r['name'][:30]}",
                "Start": start, "Finish": end,
                "Type": r["type"], "Color": r["color"],
            })

        if gantt_df_rows:
            gantt_df = pd.DataFrame(gantt_df_rows)
            fig_gantt = px.timeline(gantt_df, x_start="Start", x_end="Finish",
                                   y="Task", color="Type",
                                   color_discrete_map={"AE": "#ef4444", "CM": "#3b82f6", "EX": "#8b5cf6"})
            fig_gantt.update_layout(
                height=max(250, len(gantt_df_rows) * 30),
                margin=dict(l=20, r=20, t=30, b=20),
                showlegend=True,
                xaxis_title="日期", yaxis_title="",
            )
            fig_gantt.update_yaxes(autorange="reversed")
            st.plotly_chart(fig_gantt, use_container_width=True)
    else:
        st.info("暂无 AE/CM/EX 数据")

    # ═══ 3. 全访视矩阵 ═══════
    st.markdown("### 🧪 全访视矩阵")
    _render_matrix(subject_id, summaries)

    # ═══ 4. 趋势图 Tab ═══════
    st.markdown("### 📈 趋势图")
    metric_names = [s["name"] for s in summaries]
    if metric_names:
        selected_metric = st.selectbox("选择指标", metric_names,
                                       index=0, key="metric_selector")
        plot_df, ref_lo, ref_hi, color = build_plot_df(
            selected_metric, subject_id,
            data.get("LB"), data.get("UAS"), data.get("PRO"), data.get("VS")
        )
        if plot_df is not None and not plot_df.empty:
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=plot_df["visit"], y=plot_df["value"],
                mode="lines+markers", name=selected_metric,
                line=dict(color=color, width=2),
                marker=dict(size=8),
            ))
            if ref_lo is not None:
                fig.add_hline(y=ref_lo, line_dash="dash", line_color="#3b82f6",
                             annotation_text=f"下限 {ref_lo}")
            if ref_hi is not None:
                fig.add_hline(y=ref_hi, line_dash="dash", line_color="#ef4444",
                             annotation_text=f"上限 {ref_hi}")
            fig.update_layout(
                height=350, template="plotly_white",
                xaxis_title="访视", yaxis_title=selected_metric,
                margin=dict(l=40, r=20, t=30, b=40),
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info(f"暂无 {selected_metric} 数据")

    # ═══ 5. 审阅判定区 ═══════
    st.markdown("### ✍️ 审阅判定")
    review_rec = load_review_log(subject_id)

    with st.container():
        col1, col2 = st.columns(2)
        with col1:
            uas7_trend_opt = st.radio(
                "疗效趋势判断",
                ["改善", "稳定", "恶化", "无法判断"],
                index=0 if not review_rec else ["改善", "稳定", "恶化", "无法判断"].index(
                    review_rec.get("uas7_trend", "改善")) if review_rec.get("uas7_trend") in ["改善", "稳定", "恶化", "无法判断"] else 0,
                horizontal=True, key="uas7_trend_radio"
            )
        with col2:
            safety_flag_opt = st.radio(
                "安全性标记",
                ["正常", "关注", "严重关注"],
                index=0 if not review_rec else ["正常", "关注", "严重关注"].index(
                    review_rec.get("safety_flag", "正常")) if review_rec.get("safety_flag") in ["正常", "关注", "严重关注"] else 0,
                horizontal=True, key="safety_flag_radio"
            )

        notes = st.text_area(
            "备注",
            value=review_rec.get("notes", "") if review_rec else "",
            height=100, key="review_notes"
        )

        # AI 提示一键填入
        if queries:
            ai_summary = "; ".join([f"[{q.severity}]{q.test_item}: {q.detail[:40]}" for q in queries[:3]])
            if st.button("📋 填入引擎提示", key="fill_ai"):
                st.session_state["review_notes"] = ai_summary
                st.rerun()

        btn_cols = st.columns(3)
        with btn_cols[0]:
            if st.button("🔴 登记质疑，下一个", type="primary", use_container_width=True, key="btn_query"):
                save_review_log(subject_id, "有质疑", notes, current_user(),
                              uas7_trend_opt, "", safety_flag_opt)
                if curr_idx < len(subjects) - 1:
                    st.session_state["curr_idx"] = curr_idx + 1
                st.rerun()
        with btn_cols[1]:
            if st.button("🟢 已审阅，无质疑", use_container_width=True, key="btn_noquery"):
                save_review_log(subject_id, "无质疑", notes, current_user(),
                              uas7_trend_opt, "", safety_flag_opt)
                if curr_idx < len(subjects) - 1:
                    st.session_state["curr_idx"] = curr_idx + 1
                st.rerun()
        with btn_cols[2]:
            if st.button("🟡 未审阅，跳过", use_container_width=True, key="btn_skip"):
                save_review_log(subject_id, "跳过", notes, current_user(),
                              uas7_trend_opt, "", safety_flag_opt)
                if curr_idx < len(subjects) - 1:
                    st.session_state["curr_idx"] = curr_idx + 1
                st.rerun()


def _render_matrix(subject_id: str, summaries: list):
    """渲染全访视矩阵"""
    df_lb = data.get("LB")
    df_uas = data.get("UAS")
    df_pro = data.get("PRO")
    df_vs = data.get("VS")

    # 收集所有访视
    all_visits = set()
    for df in [df_lb, df_uas, df_pro, df_vs]:
        if df is not None and "访视名称" in df.columns:
            sub = df[df["受试者代码"] == subject_id]
            all_visits.update(sub["访视名称"].unique())

    visits = sorted(all_visits, key=get_visit_num)
    if not visits:
        st.info("暂无矩阵数据")
        return

    visit_display = [get_display_name(v) for v in visits]

    # Build matrix rows
    rows_html = []
    prev_category = None

    for s in summaries:
        name = s["name"]
        cat = s.get("category", "")

        # Category separator
        cat_labels = {
            "efficacy": "📊 疗效量表", "vitals": "🫀 体征",
            "immune": "🔬 免疫标志物", "hematology": "🩸 血常规",
            "liver": "🟤 肝功", "renal": "🟡 肾功",
            "lipid": "🟠 血脂", "thyroid": "🟣 甲功",
            "urinalysis": "💧 尿常规",
        }
        if cat != prev_category and cat in cat_labels:
            rows_html.append(
                f'<tr><td colspan="{len(visits)+1}" style="background:#e2e8f0;font-weight:700;'
                f'padding:6px 10px;font-size:12px;">{cat_labels[cat]}</td></tr>'
            )
            prev_category = cat

        # Row cells
        cells = [f'<td>{name}</td>']
        for visit in visits:
            cell_val = _get_matrix_cell(subject_id, name, visit, s)
            cells.append(cell_val)
        rows_html.append(f'<tr>{"".join(cells)}</tr>')

    # Render
    header = "".join([f"<th>{v}</th>" for v in visit_display])
    table_html = f"""
    <div style="overflow-x:auto;max-height:600px;overflow-y:auto;">
        <table class="matrix-table">
            <thead><tr><th>指标</th>{header}</tr></thead>
            <tbody>{"".join(rows_html)}</tbody>
        </table>
    </div>
    """
    st.markdown(table_html, unsafe_allow_html=True)


def _get_matrix_cell(subject_id: str, metric: str, visit: str, summary: dict) -> str:
    """获取矩阵单元格 HTML"""
    val = None
    ref_lo, ref_hi = None, None
    baseline = summary.get("baseline")
    css_class = "hl-norm"
    is_baseline = (visit == "基线/随机化")

    # 查找值
    if metric in ("UAS7",):
        df = data.get("UAS")
        if df is not None:
            row = df[(df["受试者代码"] == subject_id) & (df["访视名称"] == visit)]
            if not row.empty:
                val = row.iloc[0].get(metric)
    elif metric in ("UCT", "DLQI", "CU-Q2oL", "PGIC", "PGIS"):
        df = data.get("PRO")
        if df is not None:
            row = df[(df["受试者代码"] == subject_id) & (df["访视名称"] == visit)]
            if not row.empty:
                val = row.iloc[0].get(metric)
    elif metric in ("收缩压", "舒张压", "脉搏", "体温", "体重"):
        df = data.get("VS")
        if df is not None:
            row = df[(df["受试者代码"] == subject_id) & (df["访视名称"] == visit) & (df["检查项"] == metric)]
            if not row.empty:
                val = row.iloc[0].get("结果")
    else:
        df = data.get("LB")
        if df is not None:
            row = df[(df["受试者代码"] == subject_id) & (df["访视名称"] == visit) & (df["检查项"] == metric)]
            if not row.empty:
                val = row.iloc[0].get("结果")
                ref_lo_raw = row.iloc[0].get("参考范围下限")
                ref_hi_raw = row.iloc[0].get("参考范围上限")
                try:
                    ref_lo = float(ref_lo_raw) if ref_lo_raw is not None else None
                except (ValueError, TypeError):
                    ref_lo = None
                try:
                    ref_hi = float(ref_hi_raw) if ref_hi_raw is not None else None
                except (ValueError, TypeError):
                    ref_hi = None

    if val is None:
        return '<td class="hl-norm">-</td>'

    try:
        val_f = float(val)
    except (ValueError, TypeError):
        return f'<td class="hl-norm">{val}</td>'

    # Color coding
    if is_baseline:
        css_class = "hl-base"
    elif metric == "UAS7":
        if val_f <= 6:
            css_class = "uas-green"
        elif val_f <= 16:
            css_class = "uas-yellow"
        else:
            css_class = "uas-red"
    elif metric == "UCT":
        css_class = "uct-good" if val_f >= 12 else "uct-bad"
    elif ref_hi is not None and val_f > ref_hi:
        css_class = "hl-hi"
    elif ref_lo is not None and val_f < ref_lo:
        css_class = "hl-lo"

    # Delta from baseline
    delta_html = ""
    if baseline is not None and not is_baseline:
        try:
            delta = val_f - float(baseline)
            delta_pct = delta / float(baseline) * 100 if float(baseline) != 0 else 0
            d_class = "up" if delta > 0 else "down" if delta < 0 else ""
            delta_html = f'<span class="cell-delta {d_class}">{delta:+.1f} ({delta_pct:+.0f}%)</span>'
        except (ValueError, TypeError):
            pass

    return f'<td class="{css_class}">{val_f:.1f}{delta_html}</td>'


# ── 审阅总览页 ────────────────────────────────────────────

def _render_overview():
    st.markdown("## 📊 审阅情况总览")

    stats = get_review_stats()
    total_subj = len(subjects)
    reviewed = stats.get("reviewed", 0)
    with_query = stats.get("with_query", 0)
    pending = total_subj - reviewed - stats.get("skipped", 0)
    worsening = stats.get("worsening", 0)
    serious_safety = stats.get("serious_safety", 0)

    # KPI 卡片
    kpi_cols = st.columns(6)
    kpis = [
        ("总受试者", total_subj, "#6366f1"),
        ("已审阅", f"{reviewed} ({reviewed/total_subj*100:.0f}%)" if total_subj > 0 else "0", "#10b981"),
        ("有质疑", f"{with_query} ({with_query/total_subj*100:.0f}%)" if total_subj > 0 else "0", "#ef4444"),
        ("待审阅", pending, "#94a3b8"),
        ("疗效恶化", worsening, "#f59e0b"),
        ("严重关注", serious_safety, "#dc2626"),
    ]
    for col, (label, value, color) in zip(kpi_cols, kpis):
        with col:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-value" style="color:{color};">{value}</div>
                <div class="kpi-label">{label}</div>
            </div>
            """, unsafe_allow_html=True)

    st.divider()

    # 筛选
    filter_status = st.selectbox("状态筛选", ["全部", "无质疑", "有质疑", "跳过", "待审阅"], key="overview_filter")

    # 方格图
    st.markdown("### 方格图")
    progress_df = get_all_review_progress()
    status_map = {}
    if not progress_df.empty:
        for _, row in progress_df.iterrows():
            status_map[row["subject_id"]] = row["status"]

    # Group by dose group
    dose_groups = {}
    for subj in subjects:
        dg = get_subject_dose_group(data.get("DS"), subj)
        dose_groups.setdefault(dg, []).append(subj)

    for dg, subj_list in sorted(dose_groups.items()):
        st.markdown(f"**{dg}** ({len(subj_list)}人)")
        grid_html = '<div style="display:flex;flex-wrap:wrap;gap:2px;">'
        for subj in subj_list:
            s = status_map.get(subj, "待审阅")
            if filter_status != "全部" and s != filter_status:
                continue
            color = {"无质疑": "#10b981", "有质疑": "#ef4444", "跳过": "#f59e0b", "待审阅": "#d1d5db"}.get(s, "#d1d5db")
            grid_html += f'<div class="grid-cell" style="background:{color};" title="{subj}: {s}">{subj[-3:]}</div>'
        grid_html += '</div>'
        st.markdown(grid_html, unsafe_allow_html=True)

    # 导出
    st.divider()
    if st.button("📥 导出审阅报告 Excel", key="export_btn"):
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
            # Sheet 1: 总览
            overview_rows = []
            for subj in subjects:
                rec = load_review_log(subj)
                dg = get_subject_dose_group(data.get("DS"), subj)
                overview_rows.append({
                    "受试者": subj, "剂量组": dg,
                    "状态": rec.get("status", "待审阅") if rec else "待审阅",
                    "审阅者": rec.get("reviewer", "") if rec else "",
                    "疗效趋势": rec.get("uas7_trend", "") if rec else "",
                    "安全性标记": rec.get("safety_flag", "") if rec else "",
                    "备注": rec.get("notes", "") if rec else "",
                })
            pd.DataFrame(overview_rows).to_excel(writer, sheet_name="审阅总览", index=False)

            # Sheet 2: 明细
            if not progress_df.empty:
                progress_df.to_excel(writer, sheet_name="审阅明细", index=False)

        output.seek(0)
        st.download_button("⬇️ 下载", output, "审阅报告.xlsx",
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ── 执行路由 ──────────────────────────────────────────────
if _detect_mobile():
    review_rec = load_review_log(subject_id)
    render_mobile({
        "subject_id": subject_id,
        "dose_group": dose_group,
        "dm_info": dm_info,
        "summaries": summaries,
        "queries": queries,
        "gantt_rows": build_gantt_rows(subject_id, data.get("AE"), data.get("CM"), data.get("EX")),
        "uas7_trend": build_uas7_trend_data(subject_id, data.get("UAS"), data.get("AE"), data.get("CM")),
        "review_rec": review_rec,
        "total": len(subjects),
    })
elif active_page == "overview":
    _render_overview()
else:
    _render_desktop()
