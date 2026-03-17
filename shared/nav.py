"""
shared/nav.py — 顶栏导航
"""
import streamlit as st
from shared.db import get_review_status


def inject_topbar(subject_id: str, dose_group: str, total: int, current_idx: int,
                  study_name: str = "", page_name: str = "个体审阅"):
    """注入固定顶栏"""
    status = get_review_status(subject_id)
    status_color = {
        "无质疑": "#10b981", "有质疑": "#ef4444",
        "跳过": "#f59e0b", "待审阅": "#94a3b8"
    }.get(status, "#94a3b8")

    progress = f"{current_idx + 1}/{total}" if total else "0/0"

    st.markdown(f"""
    <div class="topbar pc-only">
        <div class="topbar-left">
            <strong style="font-size:15px;">{page_name}</strong>
            <span style="font-size:14px;color:#475569;">|</span>
            <span style="font-size:14px;font-weight:600;">{subject_id}</span>
            <span class="topbar-badge" style="background:{status_color}20;color:{status_color};">
                {status}
            </span>
            <span class="topbar-badge" style="background:#6366f120;color:#6366f1;">
                {dose_group}
            </span>
        </div>
        <div style="display:flex;align-items:center;gap:10px;">
            <span style="font-size:13px;color:#64748b;">{progress}</span>
            <span style="font-size:13px;color:#94a3b8;">{study_name}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_nav_buttons(total: int):
    """渲染前进/后退按钮"""
    col1, col2, col3, col4, col5 = st.columns([1, 1, 2, 1, 1])
    with col1:
        if st.button("⬅ 上一个", use_container_width=True):
            idx = st.session_state.get("curr_idx", 0)
            if idx > 0:
                st.session_state["curr_idx"] = idx - 1
                st.rerun()
    with col2:
        if st.button("下一个 ➡", use_container_width=True):
            idx = st.session_state.get("curr_idx", 0)
            if idx < total - 1:
                st.session_state["curr_idx"] = idx + 1
                st.rerun()
    with col4:
        if st.button("📋 个体审阅", use_container_width=True):
            st.session_state["active_page"] = "review"
            st.rerun()
    with col5:
        if st.button("📊 审阅情况", use_container_width=True):
            st.session_state["active_page"] = "overview"
            st.rerun()
