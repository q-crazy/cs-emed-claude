"""
desktop_data.py — 桌面端数据计算（摘要/趋势/甘特图）
"""
from typing import List, Dict, Optional, Tuple
import pandas as pd
import numpy as np

from shared.data_loader import (
    get_visit_num, get_display_name, get_strict_rank,
    STRICT_ORDER, DISPLAY_NAME, CATEGORY_MAP,
    get_baseline_value, _safe_read,
)


def _safe_float(val) -> Optional[float]:
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


# ── 指标摘要 ──────────────────────────────────────────────

def build_metric_summaries(subject_id: str,
                           df_lb: Optional[pd.DataFrame],
                           df_uas: Optional[pd.DataFrame],
                           df_pro: Optional[pd.DataFrame],
                           df_vs: Optional[pd.DataFrame],
                           df_ae: Optional[pd.DataFrame] = None,
                           ) -> List[Dict]:
    """返回 list[dict]，每个 dict 代表一个指标的跨访视摘要"""
    summaries: List[Dict] = []

    # ── 疗效指标 ──────────────
    if df_uas is not None and not df_uas.empty:
        sub_uas = df_uas[df_uas["受试者代码"] == subject_id].copy()
        if not sub_uas.empty and "UAS7" in sub_uas.columns:
            if "_visit_rank" in sub_uas.columns:
                sub_uas = sub_uas.sort_values("_visit_rank")
            bl = sub_uas[sub_uas["访视名称"] == "基线/随机化"]
            bl_val = _safe_float(bl.iloc[0]["UAS7"]) if not bl.empty else None
            latest_row = sub_uas.iloc[-1]
            latest_val = _safe_float(latest_row.get("UAS7"))
            vals = [_safe_float(v) for v in sub_uas["UAS7"] if _safe_float(v) is not None]

            change = (latest_val - bl_val) if latest_val is not None and bl_val is not None else None
            change_pct = (change / bl_val * 100) if change is not None and bl_val and bl_val != 0 else None

            # Trend: improving if consistently going down
            trend = "stable"
            if len(vals) >= 3:
                if vals[-1] < vals[0] * 0.7:
                    trend = "improving"
                elif vals[-1] > vals[0] * 1.1:
                    trend = "worsening"

            summaries.append({
                "name": "UAS7", "display_name": "UAS7 (0-42)",
                "category": "efficacy", "baseline": bl_val,
                "latest": latest_val, "change": change,
                "change_pct": change_pct, "trend": trend,
                "out_of_range_count": sum(1 for v in vals if v > 6),
                "has_cs": False, "has_ae": False,
            })

    if df_pro is not None and not df_pro.empty:
        sub_pro = df_pro[df_pro["受试者代码"] == subject_id].copy()
        if not sub_pro.empty:
            if "_visit_rank" in sub_pro.columns:
                sub_pro = sub_pro.sort_values("_visit_rank")
            for col, dname, improve_dir in [
                ("UCT", "UCT (0-16)", "up"),
                ("DLQI", "DLQI (0-30)", "down"),
            ]:
                if col not in sub_pro.columns:
                    continue
                bl = sub_pro[sub_pro["访视名称"] == "基线/随机化"]
                bl_val = _safe_float(bl.iloc[0][col]) if not bl.empty else None
                latest_val = _safe_float(sub_pro.iloc[-1].get(col))
                vals = [_safe_float(v) for v in sub_pro[col] if _safe_float(v) is not None]

                change = (latest_val - bl_val) if latest_val is not None and bl_val is not None else None
                change_pct = (change / bl_val * 100) if change is not None and bl_val and bl_val != 0 else None

                trend = "stable"
                if len(vals) >= 3:
                    if improve_dir == "up" and vals[-1] > vals[0] * 1.2:
                        trend = "improving"
                    elif improve_dir == "up" and vals[-1] < vals[0] * 0.8:
                        trend = "worsening"
                    elif improve_dir == "down" and vals[-1] < vals[0] * 0.7:
                        trend = "improving"
                    elif improve_dir == "down" and vals[-1] > vals[0] * 1.2:
                        trend = "worsening"

                summaries.append({
                    "name": col, "display_name": dname,
                    "category": "efficacy", "baseline": bl_val,
                    "latest": latest_val, "change": change,
                    "change_pct": change_pct, "trend": trend,
                    "out_of_range_count": 0, "has_cs": False, "has_ae": False,
                })

    # ── 实验室指标 ─────────────
    if df_lb is not None and not df_lb.empty:
        sub_lb = df_lb[df_lb["受试者代码"] == subject_id].copy()
        if not sub_lb.empty:
            for item_name in sub_lb["检查项"].dropna().unique():
                item_data = sub_lb[sub_lb["检查项"] == item_name]
                if "_visit_rank" in item_data.columns:
                    item_data = item_data.sort_values("_visit_rank")

                bl = item_data[item_data["访视名称"] == "基线/随机化"]
                bl_val = _safe_float(bl.iloc[0]["结果"]) if not bl.empty else None
                latest_val = _safe_float(item_data.iloc[-1].get("结果"))
                vals = [_safe_float(v) for v in item_data["结果"] if _safe_float(v) is not None]

                change = (latest_val - bl_val) if latest_val is not None and bl_val is not None else None
                change_pct = (change / bl_val * 100) if change is not None and bl_val and bl_val != 0 else None

                # Out of range
                lo_vals = item_data["参考范围下限"].dropna()
                hi_vals = item_data["参考范围上限"].dropna()
                lo = _safe_float(lo_vals.iloc[0]) if len(lo_vals) > 0 else None
                hi = _safe_float(hi_vals.iloc[0]) if len(hi_vals) > 0 else None

                oor = 0
                has_cs = False
                for v in vals:
                    if (lo is not None and v < lo) or (hi is not None and v > hi):
                        oor += 1
                if "临床意义" in item_data.columns:
                    has_cs = item_data["临床意义"].astype(str).str.contains("CS|有临床意义", na=False).any()

                trend = "stable"
                if len(vals) >= 3:
                    if vals[-1] > vals[0] * 1.15:
                        trend = "worsening"
                    elif vals[-1] < vals[0] * 0.85:
                        trend = "improving"

                cat = CATEGORY_MAP.get(item_name, "safety")

                summaries.append({
                    "name": item_name, "display_name": item_name,
                    "category": cat, "baseline": bl_val,
                    "latest": latest_val, "change": change,
                    "change_pct": change_pct, "trend": trend,
                    "out_of_range_count": oor, "has_cs": has_cs, "has_ae": False,
                })

    # ── 生命体征 ───────────────
    if df_vs is not None and not df_vs.empty:
        sub_vs = df_vs[df_vs["受试者代码"] == subject_id].copy()
        if not sub_vs.empty and "检查项" in sub_vs.columns:
            for item_name in sub_vs["检查项"].dropna().unique():
                item_data = sub_vs[sub_vs["检查项"] == item_name]
                if "_visit_rank" in item_data.columns:
                    item_data = item_data.sort_values("_visit_rank")

                bl = item_data[item_data["访视名称"] == "基线/随机化"]
                bl_val = _safe_float(bl.iloc[0]["结果"]) if not bl.empty else None
                latest_val = _safe_float(item_data.iloc[-1].get("结果"))

                change = (latest_val - bl_val) if latest_val is not None and bl_val is not None else None
                change_pct = (change / bl_val * 100) if change is not None and bl_val and bl_val != 0 else None

                summaries.append({
                    "name": item_name, "display_name": item_name,
                    "category": "vitals", "baseline": bl_val,
                    "latest": latest_val, "change": change,
                    "change_pct": change_pct, "trend": "stable",
                    "out_of_range_count": 0, "has_cs": False, "has_ae": False,
                })

    # Sort by strict rank
    summaries.sort(key=lambda s: get_strict_rank(s["name"]))
    return summaries


# ── 趋势图数据 ────────────────────────────────────────────

def build_plot_df(metric_name: str, subject_id: str,
                  df_lb: Optional[pd.DataFrame] = None,
                  df_uas: Optional[pd.DataFrame] = None,
                  df_pro: Optional[pd.DataFrame] = None,
                  df_vs: Optional[pd.DataFrame] = None,
                  ) -> Tuple[Optional[pd.DataFrame], Optional[float], Optional[float], str]:
    """返回 (DataFrame[visit, value], ref_lo, ref_hi, color)"""
    records = []
    ref_lo, ref_hi = None, None
    color = "#6366f1"

    if metric_name in ("UAS7", "HSS", "ISS"):
        if df_uas is not None:
            sub = df_uas[df_uas["受试者代码"] == subject_id]
            if "_visit_rank" in sub.columns:
                sub = sub.sort_values("_visit_rank")
            for _, row in sub.iterrows():
                val = _safe_float(row.get(metric_name if metric_name == "UAS7" else f"每日{'风团' if metric_name == 'HSS' else '瘙痒'}评分"))
                if val is None and metric_name == "UAS7":
                    val = _safe_float(row.get("UAS7"))
                visit = row.get("访视名称", "")
                if val is not None:
                    records.append({"visit": get_display_name(visit), "value": val, "visit_rank": get_visit_num(visit)})
            if metric_name == "UAS7":
                ref_hi = 6.0  # 完全应答阈值
                color = "#10b981"

    elif metric_name in ("UCT", "DLQI", "CU-Q2oL", "PGIC", "PGIS"):
        if df_pro is not None:
            sub = df_pro[df_pro["受试者代码"] == subject_id]
            if "_visit_rank" in sub.columns:
                sub = sub.sort_values("_visit_rank")
            for _, row in sub.iterrows():
                val = _safe_float(row.get(metric_name))
                visit = row.get("访视名称", "")
                if val is not None:
                    records.append({"visit": get_display_name(visit), "value": val, "visit_rank": get_visit_num(visit)})
            if metric_name == "UCT":
                ref_hi = 12.0
                color = "#6366f1"

    elif df_lb is not None:
        sub = df_lb[(df_lb["受试者代码"] == subject_id) & (df_lb["检查项"] == metric_name)]
        if "_visit_rank" in sub.columns:
            sub = sub.sort_values("_visit_rank")
        for _, row in sub.iterrows():
            val = _safe_float(row.get("结果"))
            visit = row.get("访视名称", "")
            if val is not None:
                records.append({"visit": get_display_name(visit), "value": val, "visit_rank": get_visit_num(visit)})
        lo_vals = sub["参考范围下限"].dropna()
        hi_vals = sub["参考范围上限"].dropna()
        ref_lo = _safe_float(lo_vals.iloc[0]) if len(lo_vals) > 0 else None
        ref_hi = _safe_float(hi_vals.iloc[0]) if len(hi_vals) > 0 else None
        color = "#ef4444"

    elif df_vs is not None:
        sub = df_vs[(df_vs["受试者代码"] == subject_id) & (df_vs["检查项"] == metric_name)]
        if "_visit_rank" in sub.columns:
            sub = sub.sort_values("_visit_rank")
        for _, row in sub.iterrows():
            val = _safe_float(row.get("结果"))
            visit = row.get("访视名称", "")
            if val is not None:
                records.append({"visit": get_display_name(visit), "value": val, "visit_rank": get_visit_num(visit)})
        color = "#3b82f6"

    if not records:
        return None, ref_lo, ref_hi, color

    df = pd.DataFrame(records).sort_values("visit_rank").reset_index(drop=True)
    return df, ref_lo, ref_hi, color


# ── 甘特图 ────────────────────────────────────────────────

def build_gantt_rows(subject_id: str,
                     df_ae: Optional[pd.DataFrame],
                     df_cm: Optional[pd.DataFrame],
                     df_ex: Optional[pd.DataFrame],
                     randomization_date: Optional[str] = None,
                     ) -> List[Dict]:
    """返回甘特图行数据"""
    rows: List[Dict] = []

    # ── AE ───────────────────
    if df_ae is not None and not df_ae.empty:
        sub_ae = df_ae[df_ae["受试者代码"] == subject_id]
        for _, row in sub_ae.iterrows():
            severity = str(row.get("严重程度", "轻度"))
            color = {"重度": "#dc2626", "中度": "#f97316", "轻度": "#22c55e"}.get(severity, "#94a3b8")
            ae_name = str(row.get("不良事件名称", ""))

            annotations = []
            if str(row.get("是否注射部位反应", "")) in ("是", "Yes", "Y"):
                annotations.append("💉注射部位")
            if str(row.get("是否过敏反应", "")) in ("是", "Yes", "Y"):
                annotations.append("⚠️过敏")

            rows.append({
                "type": "AE",
                "name": ae_name + (" " + " ".join(annotations) if annotations else ""),
                "start": str(row.get("开始日期", "")),
                "end": str(row.get("转归日期", row.get("开始日期", ""))),
                "color": color,
                "severity": severity,
                "is_sae": str(row.get("是否SAE", "否")),
                "relation": str(row.get("与研究药关系", "")),
            })

    # ── CM ───────────────────
    if df_cm is not None and not df_cm.empty:
        sub_cm = df_cm[df_cm["受试者代码"] == subject_id]
        for _, row in sub_cm.iterrows():
            is_rescue = str(row.get("是否急救用药", "")) in ("是", "Yes", "Y", "抗组胺药", "短程激素")
            color = "#dc2626" if is_rescue else "#3b82f6"
            name = str(row.get("药物名称", ""))
            if is_rescue:
                name = "🚨 " + name

            rows.append({
                "type": "CM",
                "name": name,
                "start": str(row.get("开始日期", "")),
                "end": str(row.get("结束日期", row.get("开始日期", ""))),
                "color": color,
                "is_rescue": is_rescue,
            })

    # ── EX ───────────────────
    if df_ex is not None and not df_ex.empty:
        sub_ex = df_ex[df_ex["受试者代码"] == subject_id]
        for _, row in sub_ex.iterrows():
            is_missed = str(row.get("是否漏给药", "")) in ("是", "Yes", "Y")
            rows.append({
                "type": "EX",
                "name": f"研究药 {row.get('实际给药剂量', '')} {'(漏给药)' if is_missed else ''}",
                "start": str(row.get("给药日期", "")),
                "end": str(row.get("给药日期", "")),
                "color": "#8b5cf6" if not is_missed else "#ef4444",
                "is_missed": is_missed,
                "dose": str(row.get("实际给药剂量", "")),
                "site": str(row.get("给药部位", "")),
            })

    return rows


# ── UAS7 趋势大图数据 ─────────────────────────────────────

def build_uas7_trend_data(subject_id: str,
                          df_uas: Optional[pd.DataFrame],
                          df_ae: Optional[pd.DataFrame] = None,
                          df_cm: Optional[pd.DataFrame] = None,
                          ) -> Dict:
    """返回 UAS7 趋势大图所需的数据"""
    result = {
        "uas7": [], "hss": [], "iss": [],
        "visits": [], "rescue_dates": [], "ae_periods": []
    }
    if df_uas is None or df_uas.empty:
        return result

    sub = df_uas[df_uas["受试者代码"] == subject_id].copy()
    if "_visit_rank" in sub.columns:
        sub = sub.sort_values("_visit_rank")

    for _, row in sub.iterrows():
        visit = get_display_name(row.get("访视名称", ""))
        result["visits"].append(visit)
        result["uas7"].append(_safe_float(row.get("UAS7")))
        result["hss"].append(_safe_float(row.get("每日风团评分")))
        result["iss"].append(_safe_float(row.get("每日瘙痒评分")))

    # 急救用药时间点
    if df_cm is not None and not df_cm.empty:
        sub_cm = df_cm[df_cm["受试者代码"] == subject_id]
        rescue = sub_cm[sub_cm.get("是否急救用药", pd.Series(dtype=str)).isin(
            ["是", "Yes", "Y", "抗组胺药", "短程激素"]
        )] if "是否急救用药" in sub_cm.columns else pd.DataFrame()
        for _, row in rescue.iterrows():
            result["rescue_dates"].append(str(row.get("开始日期", "")))

    # AE periods
    if df_ae is not None and not df_ae.empty:
        sub_ae = df_ae[df_ae["受试者代码"] == subject_id]
        for _, row in sub_ae.iterrows():
            result["ae_periods"].append({
                "name": str(row.get("不良事件名称", "")),
                "start": str(row.get("开始日期", "")),
                "end": str(row.get("转归日期", "")),
                "severity": str(row.get("严重程度", "")),
            })

    return result
