"""
mobile_ui.py — 移动端独立渲染
"""
import streamlit as st
import plotly.graph_objects as go
from typing import Dict, List, Optional

from shared.data_loader import get_display_name, DISPLAY_NAME
from shared.db import save_review_log, load_review_log
from shared.auth import current_user


def render_mobile(ctx: Dict):
    """渲染适配手机屏幕的审阅界面"""
    subject_id = ctx.get("subject_id", "")
    dose_group = ctx.get("dose_group", "未知")
    dm_info = ctx.get("dm_info", {})
    summaries = ctx.get("summaries", [])
    queries = ctx.get("queries", [])
    gantt_rows = ctx.get("gantt_rows", [])
    uas7_trend = ctx.get("uas7_trend", {})
    review_rec = ctx.get("review_rec")
    status = review_rec.get("status", "待审阅") if review_rec else "待审阅"

    status_colors = {
        "无质疑": "#10b981", "有质疑": "#ef4444",
        "跳过": "#f59e0b", "待审阅": "#94a3b8"
    }

    # ── 1. 顶部卡片 ───────────
    st.markdown(f"""
    <div style="background:linear-gradient(135deg,#6366f1,#8b5cf6);color:white;
                border-radius:16px;padding:20px;margin-bottom:16px;">
        <div style="font-size:24px;font-weight:700;">{subject_id}</div>
        <div style="display:flex;gap:8px;margin-top:8px;">
            <span style="background:rgba(255,255,255,0.2);padding:3px 10px;
                         border-radius:12px;font-size:13px;">{dose_group}</span>
            <span style="background:{status_colors.get(status,'#94a3b8')}40;
                         padding:3px 10px;border-radius:12px;font-size:13px;">{status}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── 2. 疗效速览 ───────────
    uas7_summary = next((s for s in summaries if s["name"] == "UAS7"), None)
    if uas7_summary:
        bl = uas7_summary.get("baseline")
        latest = uas7_summary.get("latest")
        change_pct = uas7_summary.get("change_pct")
        trend_arrow = "↓" if change_pct and change_pct < 0 else ("↑" if change_pct and change_pct > 0 else "→")
        trend_color = "#10b981" if change_pct and change_pct < 0 else ("#ef4444" if change_pct and change_pct > 0 else "#94a3b8")

        st.markdown(f"""
        <div style="background:white;border-radius:16px;padding:20px;margin-bottom:16px;
                    box-shadow:0 2px 8px rgba(0,0,0,0.06);">
            <div style="font-size:13px;color:#64748b;">UAS7 评分</div>
            <div style="display:flex;align-items:baseline;gap:8px;">
                <span style="font-size:36px;font-weight:700;color:#1e293b;">
                    {latest if latest is not None else '-'}</span>
                <span style="font-size:20px;color:{trend_color};">{trend_arrow}</span>
                <span style="font-size:14px;color:{trend_color};">
                    {f'{change_pct:+.0f}%' if change_pct is not None else ''}</span>
            </div>
            <div style="font-size:12px;color:#94a3b8;margin-top:4px;">
                基线: {bl if bl is not None else '-'}</div>
        </div>
        """, unsafe_allow_html=True)

    # ── 3. 可折叠区域 ─────────
    with st.expander("📊 UAS7 趋势图", expanded=False):
        if uas7_trend and uas7_trend.get("uas7"):
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=uas7_trend["visits"], y=uas7_trend["uas7"],
                mode="lines+markers", name="UAS7",
                line=dict(color="#6366f1", width=2),
                marker=dict(size=8)
            ))
            fig.add_hline(y=6, line_dash="dot", line_color="#10b981",
                         annotation_text="UAS7=6 (完全应答)")
            fig.update_layout(
                height=250, margin=dict(l=20, r=20, t=20, b=20),
                xaxis_title="", yaxis_title="UAS7",
                yaxis=dict(range=[0, 42]),
                template="plotly_white"
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("暂无 UAS7 数据")

    with st.expander("🧪 关键实验室指标", expanded=False):
        key_items = [s for s in summaries if s["category"] in ("immune", "liver", "renal")]
        if key_items:
            for s in key_items[:15]:
                val_str = f"{s['latest']}" if s['latest'] is not None else "-"
                change_str = ""
                if s.get("change_pct") is not None:
                    change_str = f" ({s['change_pct']:+.0f}%)"
                oor = " 🔴" if s.get("out_of_range_count", 0) > 0 else ""
                cs = " CS" if s.get("has_cs") else ""
                st.markdown(f"**{s['display_name']}**: {val_str}{change_str}{oor}{cs}")
        else:
            st.info("暂无实验室数据")

    with st.expander("⚠️ 不良事件", expanded=False):
        ae_rows = [r for r in gantt_rows if r["type"] == "AE"]
        if ae_rows:
            for r in ae_rows:
                sev_icon = {"重度": "🔴", "中度": "🟡", "轻度": "🟢"}.get(r.get("severity", ""), "⚪")
                st.markdown(f"""
                <div style="background:#f8fafc;border-radius:8px;padding:10px;margin-bottom:8px;
                            border-left:3px solid {r['color']};">
                    <div>{sev_icon} <strong>{r['name']}</strong></div>
                    <div style="font-size:12px;color:#64748b;">{r['start']} ~ {r['end']}</div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("暂无 AE 数据")

    with st.expander("💊 伴随用药", expanded=False):
        cm_rows = [r for r in gantt_rows if r["type"] == "CM"]
        if cm_rows:
            for r in cm_rows:
                st.markdown(f"""
                <div style="background:#f8fafc;border-radius:8px;padding:10px;margin-bottom:8px;
                            border-left:3px solid {r['color']};">
                    <strong>{r['name']}</strong>
                    <div style="font-size:12px;color:#64748b;">{r['start']} ~ {r['end']}</div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("暂无伴随用药数据")

    with st.expander("🤖 医学引擎提示", expanded=len(queries) > 0):
        if queries:
            for q in queries:
                icon = {"CRITICAL": "⛔", "HIGH": "🔴", "MEDIUM": "🟡", "LOW": "🔵"}.get(q.severity, "⚪")
                st.markdown(f"{icon} **[{q.severity}]** {q.test_item} — {q.detail}")
        else:
            st.success("✅ 未发现异常")

    # ── 4. 底部审阅栏 ─────────
    st.divider()
    st.markdown("##### 审阅判定")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("🔴 有质疑", use_container_width=True, key="mob_query"):
            save_review_log(subject_id, "有质疑", "", current_user())
            _advance(ctx)
    with col2:
        if st.button("🟢 无质疑", use_container_width=True, key="mob_noquery"):
            save_review_log(subject_id, "无质疑", "", current_user())
            _advance(ctx)
    with col3:
        if st.button("🟡 跳过", use_container_width=True, key="mob_skip"):
            save_review_log(subject_id, "跳过", "", current_user())
            _advance(ctx)

    # ── 5. 底部导航 ───────────
    st.divider()
    nav_cols = st.columns(4)
    with nav_cols[0]:
        if st.button("🏠 首页", use_container_width=True, key="mob_home"):
            st.session_state["active_page"] = "overview"
            st.rerun()
    with nav_cols[1]:
        if st.button("⬅ 上一个", use_container_width=True, key="mob_prev"):
            idx = st.session_state.get("curr_idx", 0)
            if idx > 0:
                st.session_state["curr_idx"] = idx - 1
                st.rerun()
    with nav_cols[2]:
        if st.button("下一个 ➡", use_container_width=True, key="mob_next"):
            idx = st.session_state.get("curr_idx", 0)
            total = ctx.get("total", 0)
            if idx < total - 1:
                st.session_state["curr_idx"] = idx + 1
                st.rerun()
    with nav_cols[3]:
        if st.button("📊 审阅", use_container_width=True, key="mob_overview"):
            st.session_state["active_page"] = "overview"
            st.rerun()


def _advance(ctx: Dict):
    idx = st.session_state.get("curr_idx", 0)
    total = ctx.get("total", 0)
    if idx < total - 1:
        st.session_state["curr_idx"] = idx + 1
    st.rerun()
