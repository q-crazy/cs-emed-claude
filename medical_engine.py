"""
medical_engine.py — CSU 专病医学规则引擎
离线规则化质疑检测引擎，针对 CSU II 期临床试验
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple

import pandas as pd
import numpy as np

from shared.data_loader import get_visit_num, STRICT_ORDER


# ── 数据结构 ──────────────────────────────────────────────

@dataclass
class DataBundle:
    file_path: str = ""
    df_lb: Optional[pd.DataFrame] = None
    df_ae: Optional[pd.DataFrame] = None
    df_cm: Optional[pd.DataFrame] = None
    df_uas: Optional[pd.DataFrame] = None
    df_pro: Optional[pd.DataFrame] = None
    df_ex: Optional[pd.DataFrame] = None
    df_ds: Optional[pd.DataFrame] = None
    df_dm: Optional[pd.DataFrame] = None
    df_vs: Optional[pd.DataFrame] = None
    # 预处理索引
    _baseline_cache: Dict = field(default_factory=dict)
    _ref_range: Dict = field(default_factory=dict)


@dataclass
class QueryItem:
    test_item: str       # 检查项 / 量表名
    visit: str           # 涉及访视
    severity: str        # CRITICAL / HIGH / MEDIUM / LOW
    detail: str          # 详细说明
    category: str        # efficacy / safety / compliance / data_quality

    @property
    def severity_rank(self) -> int:
        return {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}.get(self.severity, 9)


# ── 辅助函数 ──────────────────────────────────────────────

def _safe_float(val) -> Optional[float]:
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _get_baseline(df: Optional[pd.DataFrame], subj: str,
                  item_col: str, item_val: str, val_col: str = "结果") -> Optional[float]:
    if df is None or df.empty:
        return None
    mask = (df["受试者代码"] == subj)
    if item_col and item_col in df.columns:
        mask = mask & (df[item_col] == item_val)
    if "访视名称" in df.columns:
        mask = mask & (df["访视名称"] == "基线/随机化")
    rows = df[mask]
    if rows.empty:
        return None
    return _safe_float(rows.iloc[0].get(val_col))


def _get_subj_data(df: Optional[pd.DataFrame], subj: str) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    return df[df["受试者代码"] == subj].copy()


def _get_dose_group(bundle: DataBundle, subj: str) -> str:
    if bundle.df_ds is None or bundle.df_ds.empty:
        return ""
    row = bundle.df_ds[bundle.df_ds["受试者代码"] == subj]
    if row.empty or "分配的剂量组" not in row.columns:
        return ""
    return str(row.iloc[0]["分配的剂量组"])


def _ref_range_for(bundle: DataBundle, item: str) -> Tuple[Optional[float], Optional[float]]:
    """获取参考范围"""
    if bundle.df_lb is None or bundle.df_lb.empty:
        return (None, None)
    rows = bundle.df_lb[bundle.df_lb["检查项"] == item]
    if rows.empty:
        return (None, None)
    lo = _safe_float(rows.iloc[0].get("参考范围下限"))
    hi = _safe_float(rows.iloc[0].get("参考范围上限"))
    return (lo, hi)


# ── 预处理 ────────────────────────────────────────────────

def build_index(bundle: DataBundle) -> None:
    """构建预处理索引"""
    bundle._baseline_cache = {}
    bundle._ref_range = {}

    # 缓存 LB 基线
    if bundle.df_lb is not None and not bundle.df_lb.empty:
        bl = bundle.df_lb[bundle.df_lb["访视名称"] == "基线/随机化"]
        for _, row in bl.iterrows():
            key = (row.get("受试者代码"), row.get("检查项"))
            val = _safe_float(row.get("结果"))
            if val is not None:
                bundle._baseline_cache[key] = val
        # 参考范围
        for item in bundle.df_lb["检查项"].dropna().unique():
            sub = bundle.df_lb[bundle.df_lb["检查项"] == item]
            lo = sub["参考范围下限"].dropna()
            hi = sub["参考范围上限"].dropna()
            bundle._ref_range[item] = (
                _safe_float(lo.iloc[0]) if len(lo) > 0 else None,
                _safe_float(hi.iloc[0]) if len(hi) > 0 else None,
            )

    # 缓存 UAS 基线
    if bundle.df_uas is not None and not bundle.df_uas.empty:
        bl = bundle.df_uas[bundle.df_uas["访视名称"] == "基线/随机化"]
        for _, row in bl.iterrows():
            subj = row.get("受试者代码")
            val = _safe_float(row.get("UAS7"))
            if val is not None:
                bundle._baseline_cache[(subj, "UAS7")] = val


def load_data(file_path: str) -> DataBundle:
    """从 Excel 文件加载并返回 DataBundle"""
    from shared.data_loader import load_study_data
    data = load_study_data(file_path)
    bundle = DataBundle(
        file_path=file_path,
        df_lb=data.get("LB"),
        df_ae=data.get("AE"),
        df_cm=data.get("CM"),
        df_uas=data.get("UAS"),
        df_pro=data.get("PRO"),
        df_ex=data.get("EX"),
        df_ds=data.get("DS"),
        df_dm=data.get("DM"),
        df_vs=data.get("VS"),
    )
    build_index(bundle)
    return bundle


# ── 规则实现 ──────────────────────────────────────────────

def _check_uas7_response(subj: str, bundle: DataBundle) -> List[QueryItem]:
    """规则 1: UAS7 应答异常"""
    queries: List[QueryItem] = []
    uas = _get_subj_data(bundle.df_uas, subj)
    if uas.empty or "UAS7" not in uas.columns:
        return queries

    baseline_uas7 = bundle._baseline_cache.get((subj, "UAS7"))
    if baseline_uas7 is None or baseline_uas7 == 0:
        return queries

    dose = _get_dose_group(bundle, subj)

    for _, row in uas.iterrows():
        visit = row.get("访视名称", "")
        val = _safe_float(row.get("UAS7"))
        if val is None:
            continue
        change_pct = (val - baseline_uas7) / baseline_uas7 * 100

        # 安慰剂组 W4 快速大幅下降
        if "安慰剂" in dose and visit == "D29(W4)" and change_pct <= -75:
            queries.append(QueryItem(
                test_item="UAS7", visit=visit, severity="HIGH",
                detail=f"安慰剂组 UAS7 在 W4 即大幅下降 {change_pct:.0f}%（基线 {baseline_uas7:.0f} → {val:.0f}），"
                       f"提示安慰剂效应异常或评分可靠性问题",
                category="efficacy"
            ))

        # 活性药组 W12 无改善
        if "安慰剂" not in dose and visit == "D85(W12)" and abs(change_pct) < 10:
            queries.append(QueryItem(
                test_item="UAS7", visit=visit, severity="MEDIUM",
                detail=f"活性药组（{dose}）UAS7 在 W12 较基线变化仅 {change_pct:.0f}%（{baseline_uas7:.0f} → {val:.0f}），"
                       f"提示可能的无应答者",
                category="efficacy"
            ))

    # UAS7=0 后反弹
    sorted_uas = uas.sort_values("_visit_rank") if "_visit_rank" in uas.columns else uas
    prev_zero = False
    for _, row in sorted_uas.iterrows():
        val = _safe_float(row.get("UAS7"))
        visit = row.get("访视名称", "")
        if val is not None:
            if prev_zero and val > 6:
                queries.append(QueryItem(
                    test_item="UAS7", visit=visit, severity="HIGH",
                    detail=f"UAS7 在达到完全应答(0)后反弹至 {val:.0f}，提示疗效不持久或依从性问题",
                    category="efficacy"
                ))
            prev_zero = (val == 0)

    return queries


def _check_uas7_pro_consistency(subj: str, bundle: DataBundle) -> List[QueryItem]:
    """规则 2: UAS7 与 PRO 不一致"""
    queries: List[QueryItem] = []
    uas = _get_subj_data(bundle.df_uas, subj)
    pro = _get_subj_data(bundle.df_pro, subj)
    if uas.empty or pro.empty:
        return queries

    baseline_uas7 = bundle._baseline_cache.get((subj, "UAS7"))

    for visit in uas["访视名称"].unique():
        uas_row = uas[uas["访视名称"] == visit]
        pro_row = pro[pro["访视名称"] == visit]
        if uas_row.empty or pro_row.empty:
            continue

        uas7_val = _safe_float(uas_row.iloc[0].get("UAS7"))
        uct_val = _safe_float(pro_row.iloc[0].get("UCT"))
        dlqi_val = _safe_float(pro_row.iloc[0].get("DLQI"))
        pgic_val = _safe_float(pro_row.iloc[0].get("PGIC"))

        if uas7_val is None or baseline_uas7 is None or baseline_uas7 == 0:
            continue

        change_pct = (baseline_uas7 - uas7_val) / baseline_uas7 * 100  # improvement

        # UAS7 改善 ≥ 50% 但 PGIC 无变化/恶化
        if change_pct >= 50 and pgic_val is not None and pgic_val >= 4:
            queries.append(QueryItem(
                test_item="UAS7 vs PGIC", visit=visit, severity="HIGH",
                detail=f"UAS7 较基线改善 {change_pct:.0f}% 但 PGIC = {pgic_val:.0f}（≥4 表示无变化/恶化），评分不一致",
                category="efficacy"
            ))

        # UCT ≥ 12 但 UAS7 > 16
        if uct_val is not None and uct_val >= 12 and uas7_val > 16:
            queries.append(QueryItem(
                test_item="UCT vs UAS7", visit=visit, severity="HIGH",
                detail=f"UCT = {uct_val:.0f}（控制良好）但 UAS7 = {uas7_val:.0f}（>16），评分矛盾",
                category="efficacy"
            ))

        # UAS7 大幅改善但 DLQI 无相应改善
        bl_dlqi = _get_baseline(bundle.df_pro, subj, None, None, "DLQI")
        if change_pct >= 50 and dlqi_val is not None and bl_dlqi is not None and bl_dlqi > 0:
            dlqi_change = (bl_dlqi - dlqi_val) / bl_dlqi * 100
            if dlqi_change < 20:
                queries.append(QueryItem(
                    test_item="UAS7 vs DLQI", visit=visit, severity="MEDIUM",
                    detail=f"UAS7 改善 {change_pct:.0f}% 但 DLQI 仅改善 {dlqi_change:.0f}%，生活质量未同步改善",
                    category="efficacy"
                ))

    return queries


def _check_scoring_pattern(subj: str, bundle: DataBundle) -> List[QueryItem]:
    """规则 3: 评分模式异常"""
    queries: List[QueryItem] = []
    uas = _get_subj_data(bundle.df_uas, subj)
    if uas.empty:
        return queries

    # 相邻访视间 UAS7 波动 > 20
    sorted_uas = uas.sort_values("_visit_rank") if "_visit_rank" in uas.columns else uas
    prev_val = None
    prev_visit = None
    for _, row in sorted_uas.iterrows():
        val = _safe_float(row.get("UAS7"))
        visit = row.get("访视名称", "")
        if val is not None and prev_val is not None:
            if abs(val - prev_val) > 20:
                queries.append(QueryItem(
                    test_item="UAS7 波动", visit=visit, severity="MEDIUM",
                    detail=f"UAS7 在 {prev_visit} ({prev_val:.0f}) 与 {visit} ({val:.0f}) 之间波动 {abs(val-prev_val):.0f} 分（>20），"
                           f"提示评分异常或疾病状态突变",
                    category="data_quality"
                ))
        prev_val = val
        prev_visit = visit

    return queries


def _check_immune_lab(subj: str, bundle: DataBundle) -> List[QueryItem]:
    """规则 4: 免疫相关实验室异常"""
    queries: List[QueryItem] = []
    lb = _get_subj_data(bundle.df_lb, subj)
    if lb.empty:
        return queries

    for _, row in lb.iterrows():
        item = row.get("检查项", "")
        val = _safe_float(row.get("结果"))
        visit = row.get("访视名称", "")
        if val is None:
            continue

        baseline = bundle._baseline_cache.get((subj, item))

        # 嗜酸性粒细胞绝对计数 > 1.5
        if "嗜酸性粒细胞计数" in item and val > 1.5:
            queries.append(QueryItem(
                test_item=item, visit=visit, severity="HIGH",
                detail=f"嗜酸性粒细胞 {visit} = {val}×10⁹/L（>1.5），提示药物相关嗜酸性粒细胞增多症，"
                       f"建议复查并评估是否需要停药",
                category="safety"
            ))

        # 嗜酸性粒细胞 > 0.5 且较基线升高 > 100%
        if "嗜酸性粒细胞计数" in item and val > 0.5 and baseline and baseline > 0:
            change = (val - baseline) / baseline * 100
            if change > 100:
                queries.append(QueryItem(
                    test_item=item, visit=visit, severity="MEDIUM",
                    detail=f"嗜酸性粒细胞 {visit} = {val}×10⁹/L，较基线({baseline})升高 {change:.0f}%",
                    category="safety"
                ))

        # 总 IgE 较基线升高 > 3 倍
        if "总IgE" in item and baseline and baseline > 0:
            if val > baseline * 3:
                queries.append(QueryItem(
                    test_item=item, visit=visit, severity="MEDIUM",
                    detail=f"总IgE {visit} = {val}，较基线({baseline})升高 >{val/baseline:.1f}倍，"
                           f"如使用抗IgE药物可能为药效标志物，需结合方案评估",
                    category="safety"
                ))

        # 补体 C3/C4 低于下限
        if item in ("补体C3", "补体C4"):
            lo, _ = bundle._ref_range.get(item, (None, None))
            if lo is not None and val < lo:
                queries.append(QueryItem(
                    test_item=item, visit=visit, severity="MEDIUM",
                    detail=f"{item} {visit} = {val}（参考下限 {lo}），提示补体消耗/自身免疫活化",
                    category="safety"
                ))

    return queries


def _check_liver_injury(subj: str, bundle: DataBundle) -> List[QueryItem]:
    """规则 5: 肝损伤检测（Hy's Law）"""
    queries: List[QueryItem] = []
    lb = _get_subj_data(bundle.df_lb, subj)
    if lb.empty:
        return queries

    for _, row in lb.iterrows():
        item = row.get("检查项", "")
        val = _safe_float(row.get("结果"))
        visit = row.get("访视名称", "")
        if val is None:
            continue

        _, uln = bundle._ref_range.get(item, (None, None))

        if item in ("ALT", "AST") and uln and uln > 0:
            ratio = val / uln
            if ratio > 5:
                queries.append(QueryItem(
                    test_item=item, visit=visit, severity="CRITICAL",
                    detail=f"{item} {visit} = {val}（>{ratio:.1f}×ULN），需立即停药评估",
                    category="safety"
                ))
            elif ratio > 3:
                # 检查是否同时胆红素升高 (Hy's Law)
                tbil_rows = lb[(lb["检查项"].isin(["TBil", "总胆红素"])) & (lb["访视名称"] == visit)]
                tbil_uln_val = None
                if not tbil_rows.empty:
                    tbil_val = _safe_float(tbil_rows.iloc[0].get("结果"))
                    _, tbil_uln = bundle._ref_range.get("TBil", bundle._ref_range.get("总胆红素", (None, None)))
                    if tbil_val and tbil_uln and tbil_uln > 0:
                        tbil_uln_val = tbil_val / tbil_uln

                if tbil_uln_val and tbil_uln_val > 2:
                    queries.append(QueryItem(
                        test_item=item, visit=visit, severity="CRITICAL",
                        detail=f"{item} {visit} = {val}（>{ratio:.1f}×ULN）且总胆红素 >{tbil_uln_val:.1f}×ULN，"
                               f"触发 Hy's Law 标准，需立即评估药物性肝损伤",
                        category="safety"
                    ))
                else:
                    queries.append(QueryItem(
                        test_item=item, visit=visit, severity="HIGH",
                        detail=f"{item} {visit} = {val}（>{ratio:.1f}×ULN），建议密切监测肝功能",
                        category="safety"
                    ))

    # 连续两次 ALT 升高
    for item_name in ("ALT", "AST"):
        item_data = lb[lb["检查项"] == item_name].sort_values("_visit_rank") if "_visit_rank" in lb.columns else lb[lb["检查项"] == item_name]
        _, uln = bundle._ref_range.get(item_name, (None, None))
        if uln is None or item_data.empty:
            continue
        consec = 0
        for _, row in item_data.iterrows():
            val = _safe_float(row.get("结果"))
            if val and val > uln:
                consec += 1
                if consec >= 2:
                    queries.append(QueryItem(
                        test_item=item_name, visit=row.get("访视名称", ""), severity="MEDIUM",
                        detail=f"{item_name} 连续两次访视持续升高（虽未达 3×ULN），建议关注趋势",
                        category="safety"
                    ))
                    break
            else:
                consec = 0

    return queries


def _check_allergy_injection(subj: str, bundle: DataBundle) -> List[QueryItem]:
    """规则 6: 过敏/注射反应"""
    queries: List[QueryItem] = []
    ae = _get_subj_data(bundle.df_ae, subj)
    if ae.empty:
        return queries

    keywords_critical = ["过敏", "荨麻疹加重", "血管性水肿", "喉头水肿", "速发过敏反应", "Anaphylaxis", "anaphylaxis"]
    keywords_injection = ["注射部位"]

    injection_count = 0

    for _, row in ae.iterrows():
        ae_name = str(row.get("不良事件名称", ""))
        severity = str(row.get("严重程度", ""))
        visit = str(row.get("开始日期", ""))

        # 过敏关键词
        for kw in keywords_critical:
            if kw in ae_name:
                queries.append(QueryItem(
                    test_item="过敏反应", visit=visit, severity="CRITICAL",
                    detail=f"发生 '{ae_name}'，需立即评估是否继续用药",
                    category="safety"
                ))
                break

        # 注射部位反应
        for kw in keywords_injection:
            if kw in ae_name:
                injection_count += 1
                if severity in ("中度", "重度"):
                    queries.append(QueryItem(
                        test_item="注射部位反应", visit=visit, severity="HIGH",
                        detail=f"注射部位反应（{severity}）：{ae_name}",
                        category="safety"
                    ))

    if injection_count >= 3:
        queries.append(QueryItem(
            test_item="注射部位反应", visit="多次", severity="HIGH",
            detail=f"注射部位反应反复出现（{injection_count}次），需评估耐受性",
            category="safety"
        ))

    return queries


def _check_infection(subj: str, bundle: DataBundle) -> List[QueryItem]:
    """规则 7: 感染信号"""
    queries: List[QueryItem] = []
    ae = _get_subj_data(bundle.df_ae, subj)
    lb = _get_subj_data(bundle.df_lb, subj)
    if ae.empty:
        return queries

    infection_keywords = ["感染", "呼吸道感染", "尿路感染", "蜂窝织炎", "肺炎", "鼻咽炎"]

    for _, row in ae.iterrows():
        ae_name = str(row.get("不良事件名称", ""))
        is_sae = str(row.get("是否SAE", ""))
        visit = str(row.get("开始日期", ""))

        is_infection = any(kw in ae_name for kw in infection_keywords)

        if is_infection and is_sae in ("是", "Yes", "Y", True, "TRUE"):
            queries.append(QueryItem(
                test_item="严重感染", visit=visit, severity="CRITICAL",
                detail=f"严重感染(SAE)：{ae_name}",
                category="safety"
            ))
        elif is_infection and not lb.empty:
            # 检查同期中性粒细胞
            neut = lb[lb["检查项"].str.contains("中性粒细胞", na=False)]
            for _, lr in neut.iterrows():
                n_val = _safe_float(lr.get("结果"))
                if n_val is not None and n_val < 1.5:
                    queries.append(QueryItem(
                        test_item="感染+中性粒细胞减少", visit=visit, severity="HIGH",
                        detail=f"感染（{ae_name}）同期中性粒细胞 = {n_val}×10⁹/L（<1.5），感染风险升高",
                        category="safety"
                    ))

    return queries


def _check_lab_trend(subj: str, bundle: DataBundle) -> List[QueryItem]:
    """规则 8: 常规实验室趋势恶化"""
    queries: List[QueryItem] = []
    lb = _get_subj_data(bundle.df_lb, subj)
    if lb.empty:
        return queries

    for item_name in lb["检查项"].dropna().unique():
        item_data = lb[lb["检查项"] == item_name]
        if "_visit_rank" in item_data.columns:
            item_data = item_data.sort_values("_visit_rank")

        vals = [(r.get("访视名称", ""), _safe_float(r.get("结果"))) for _, r in item_data.iterrows()]
        vals = [(v, x) for v, x in vals if x is not None]
        if len(vals) < 3:
            continue

        # 连续 3 次同向偏离
        for i in range(len(vals) - 2):
            v0, x0 = vals[i]
            v1, x1 = vals[i + 1]
            v2, x2 = vals[i + 2]
            _, uln = bundle._ref_range.get(item_name, (None, None))
            lo, _ = bundle._ref_range.get(item_name, (None, None))

            if x0 < x1 < x2:  # 持续升高
                if uln and x2 > uln:
                    queries.append(QueryItem(
                        test_item=item_name, visit=vals[i+2][0], severity="MEDIUM",
                        detail=f"{item_name} 连续3次访视持续升高（{x0}→{x1}→{x2}），末次值超出参考上限({uln})",
                        category="safety"
                    ))
                    break
            elif x0 > x1 > x2:  # 持续降低
                if lo and x2 < lo:
                    queries.append(QueryItem(
                        test_item=item_name, visit=vals[i+2][0], severity="MEDIUM",
                        detail=f"{item_name} 连续3次访视持续下降（{x0}→{x1}→{x2}），末次值低于参考下限({lo})",
                        category="safety"
                    ))
                    break

        # 肌酐 / eGFR
        baseline = bundle._baseline_cache.get((subj, item_name))
        if item_name == "肌酐" and baseline and baseline > 0:
            for visit, val in vals:
                if val > baseline * 1.5:
                    queries.append(QueryItem(
                        test_item="肌酐", visit=visit, severity="HIGH",
                        detail=f"肌酐 {visit} = {val}，>1.5倍基线值({baseline})，提示肾功能恶化",
                        category="safety"
                    ))
        if item_name == "eGFR":
            for visit, val in vals:
                if val < 60:
                    queries.append(QueryItem(
                        test_item="eGFR", visit=visit, severity="HIGH",
                        detail=f"eGFR {visit} = {val} mL/min（<60），提示肾功能不全",
                        category="safety"
                    ))

    return queries


def _check_rescue_medication(subj: str, bundle: DataBundle) -> List[QueryItem]:
    """规则 9: 急救用药使用"""
    queries: List[QueryItem] = []
    cm = _get_subj_data(bundle.df_cm, subj)
    if cm.empty or "是否急救用药" not in cm.columns:
        return queries

    rescue = cm[cm["是否急救用药"].isin(["是", "Yes", "Y", True, "TRUE", "抗组胺药", "短程激素"])]
    if rescue.empty:
        return queries

    rescue_count = len(rescue)

    if rescue_count >= 3:
        queries.append(QueryItem(
            test_item="急救用药", visit="多次", severity="MEDIUM",
            detail=f"基线后使用急救用药 {rescue_count} 次（≥3次/月），频率较高",
            category="compliance"
        ))

    # 急救用药与 UAS7 评估同周
    uas = _get_subj_data(bundle.df_uas, subj)
    if not uas.empty and "评估日期" in uas.columns:
        for _, cm_row in rescue.iterrows():
            cm_start = pd.to_datetime(cm_row.get("开始日期"), errors="coerce")
            if pd.isna(cm_start):
                continue
            for _, uas_row in uas.iterrows():
                uas_date = pd.to_datetime(uas_row.get("评估日期"), errors="coerce")
                if pd.isna(uas_date):
                    continue
                if abs((cm_start - uas_date).days) <= 7:
                    queries.append(QueryItem(
                        test_item="急救用药影响疗效评价", visit=uas_row.get("访视名称", ""),
                        severity="HIGH",
                        detail=f"急救用药（{cm_row.get('药物名称', '')}）使用时间与 {uas_row.get('访视名称', '')} UAS7评估在同一周内，"
                               f"可能影响疗效评价，该访视UAS7可靠性存疑",
                        category="compliance"
                    ))
                    break  # 每个急救用药只报一次

    return queries


def _check_dosing_compliance(subj: str, bundle: DataBundle) -> List[QueryItem]:
    """规则 10: 给药依从性"""
    queries: List[QueryItem] = []
    ex = _get_subj_data(bundle.df_ex, subj)
    if ex.empty:
        return queries

    if "是否漏给药" in ex.columns:
        missed = ex[ex["是否漏给药"].isin(["是", "Yes", "Y", True, "TRUE"])]
        if not missed.empty:
            if len(missed) >= 2:
                queries.append(QueryItem(
                    test_item="给药依从性", visit="多次", severity="HIGH",
                    detail=f"漏给药 {len(missed)} 次（≥2次），可能影响疗效和 PK 评价",
                    category="compliance"
                ))
            else:
                queries.append(QueryItem(
                    test_item="给药依从性", visit=str(missed.iloc[0].get("访视名称", "")),
                    severity="MEDIUM",
                    detail=f"存在漏给药记录（{len(missed)}次）",
                    category="compliance"
                ))

    return queries


# ── 主入口 ────────────────────────────────────────────────

def get_patient_queries(subject_id: str, bundle: DataBundle) -> List[QueryItem]:
    """返回该受试者的所有质疑项，按 severity 降序排列"""
    all_queries: List[QueryItem] = []

    checkers = [
        _check_uas7_response,
        _check_uas7_pro_consistency,
        _check_scoring_pattern,
        _check_immune_lab,
        _check_liver_injury,
        _check_allergy_injection,
        _check_infection,
        _check_lab_trend,
        _check_rescue_medication,
        _check_dosing_compliance,
    ]

    for checker in checkers:
        try:
            all_queries.extend(checker(subject_id, bundle))
        except Exception as e:
            all_queries.append(QueryItem(
                test_item="引擎异常", visit="",
                severity="LOW",
                detail=f"规则 {checker.__name__} 执行异常: {str(e)}",
                category="data_quality"
            ))

    # 去重 + 按严重度排序
    seen = set()
    unique = []
    for q in all_queries:
        key = (q.test_item, q.visit, q.detail[:50])
        if key not in seen:
            seen.add(key)
            unique.append(q)

    unique.sort(key=lambda q: q.severity_rank)
    return unique
