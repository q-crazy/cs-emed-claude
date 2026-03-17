"""
shared/styles.py — 全局 CSS 注入
"""
import streamlit as st


def inject_global_css():
    st.markdown("""
<style>
/* ── 全局布局 ─────────────────────────── */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
    color: #e2e8f0;
}
[data-testid="stSidebar"] .stMarkdown, [data-testid="stSidebar"] label,
[data-testid="stSidebar"] .stRadio label {
    color: #e2e8f0 !important;
}
[data-testid="stSidebar"] .stSelectbox label { color: #94a3b8 !important; }
.main .block-container { padding-top: 1rem; max-width: 100%; }

/* 隐藏默认菜单 */
#MainMenu, footer, header { visibility: hidden; }
[data-testid="stHeader"] { display: none; }

/* ── 双色调设计 ──────────────────────────── */
.main { background-color: #f8fafc; }

/* ── 矩阵表格 ────────────────────────────── */
.matrix-table {
    width: 100%; border-collapse: collapse; font-size: 13px;
    table-layout: auto; position: relative;
}
.matrix-table th {
    position: sticky; top: 0; z-index: 2;
    background: #1e293b; color: #e2e8f0;
    padding: 6px 10px; text-align: center;
    font-weight: 600; white-space: nowrap;
}
.matrix-table td {
    padding: 5px 8px; border-bottom: 1px solid #e2e8f0;
    text-align: center; vertical-align: middle;
    transition: background .15s;
}
.matrix-table td:first-child {
    position: sticky; left: 0; z-index: 1;
    background: #f1f5f9; text-align: left; font-weight: 600;
    min-width: 140px; white-space: nowrap;
}
.matrix-table tr:hover td { background-color: #f0f9ff; }
.matrix-table tr:hover td:first-child { background-color: #e0f2fe; }

/* ── 单元格着色 ──────────────────────────── */
.hl-hi { background-color: rgba(239, 68, 68, 0.15) !important; }
.hl-lo { background-color: rgba(59, 130, 246, 0.15) !important; }
.hl-base { background-color: rgba(139, 92, 246, 0.10) !important; }
.hl-norm { background-color: transparent; }
.hl-cs { border-left: 3px solid #ef4444 !important; }
.hl-ncs { border-left: 3px solid #9ca3af !important; }
.hl-ai-flag { border: 2px dashed #f97316 !important; border-radius: 4px; }

/* UAS7 色标 */
.uas-green { background-color: rgba(16, 185, 129, 0.2) !important; }
.uas-yellow { background-color: rgba(245, 158, 11, 0.2) !important; }
.uas-red { background-color: rgba(239, 68, 68, 0.2) !important; }

/* UCT/DLQI 色标 */
.uct-good { background-color: rgba(16, 185, 129, 0.2) !important; }
.uct-bad { background-color: rgba(239, 68, 68, 0.15) !important; }

/* ── 徽章 ─────────────────────────────── */
.badge-cs {
    display: inline-block; padding: 1px 5px; font-size: 10px;
    background: #fecaca; color: #991b1b; border-radius: 4px;
    font-weight: 700; margin-left: 3px;
}
.badge-ncs {
    display: inline-block; padding: 1px 5px; font-size: 10px;
    background: #e5e7eb; color: #4b5563; border-radius: 4px;
    font-weight: 700; margin-left: 3px;
}

/* ── 基线变化 ────────────────────────────── */
.cell-delta {
    font-size: 10px; color: #64748b; display: block; margin-top: 1px;
}
.cell-delta.up { color: #ef4444; }
.cell-delta.down { color: #3b82f6; }

/* ── 火花线 ──────────────────────────────── */
.spark-wrap {
    display: inline-block; cursor: pointer; position: relative;
}
.spark-wrap:hover .spark-big {
    display: block;
}
.spark-big {
    display: none; position: absolute; left: 100%; top: -40px;
    z-index: 100; background: white; border: 1px solid #e2e8f0;
    border-radius: 8px; padding: 8px; box-shadow: 0 4px 16px rgba(0,0,0,0.12);
}

/* ── 侧边栏卡片 ──────────────────────────── */
.compact-card {
    background: rgba(255,255,255,0.06); border-radius: 12px;
    padding: 14px; margin-bottom: 12px;
    border: 1px solid rgba(255,255,255,0.08);
}
.glass-card {
    background: rgba(255,255,255,0.04); border-radius: 12px;
    padding: 14px; margin-bottom: 12px;
    backdrop-filter: blur(8px);
    border: 1px solid rgba(255,255,255,0.06);
}

/* ── KPI 卡片 ─────────────────────────────── */
.kpi-card {
    background: white; border-radius: 12px; padding: 20px;
    box-shadow: 0 1px 6px rgba(0,0,0,0.06);
    border: 1px solid #e2e8f0; text-align: center;
}
.kpi-card .kpi-value {
    font-size: 28px; font-weight: 700; color: #1e293b;
}
.kpi-card .kpi-label {
    font-size: 13px; color: #64748b; margin-top: 4px;
}
.kpi-card .kpi-sub {
    font-size: 12px; color: #94a3b8; margin-top: 2px;
}

/* ── 审阅状态色 ──────────────────────────── */
.status-no-query { color: #10b981; }
.status-has-query { color: #ef4444; }
.status-skipped { color: #f59e0b; }
.status-pending { color: #94a3b8; }

/* ── 方格图 ──────────────────────────────── */
.grid-cell {
    width: 32px; height: 32px; border-radius: 6px;
    display: inline-flex; align-items: center; justify-content: center;
    margin: 2px; cursor: pointer; font-size: 10px; font-weight: 700;
    transition: transform .1s;
}
.grid-cell:hover { transform: scale(1.3); z-index: 10; }

/* ── 响应式 ──────────────────────────────── */
@media (min-width: 768px) { .mobile-only { display: none !important; } }
@media (max-width: 767px) { .pc-only { display: none !important; } }

/* ── 顶栏 ────────────────────────────────── */
.topbar {
    position: sticky; top: 0; z-index: 50;
    background: white; border-bottom: 1px solid #e2e8f0;
    padding: 8px 16px; display: flex; align-items: center;
    justify-content: space-between; gap: 12px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.04);
}
.topbar-left { display: flex; align-items: center; gap: 12px; }
.topbar-badge {
    padding: 3px 10px; border-radius: 20px; font-size: 12px;
    font-weight: 600;
}

/* ── 审阅判定区 ──────────────────────────── */
.review-panel {
    background: #f0fdf4; border: 1px solid #bbf7d0;
    border-radius: 12px; padding: 20px; margin-top: 16px;
}
</style>
""", unsafe_allow_html=True)
