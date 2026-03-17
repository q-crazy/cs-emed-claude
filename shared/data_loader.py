"""
shared/data_loader.py — Excel 解析 & 缓存 (CSU II 期试验)
"""
import os, hashlib, json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import numpy as np
import streamlit as st

# ── 访视排序常量 ──────────────────────────────────────────
STRICT_ORDER: List[str] = [
    "筛选期", "基线/随机化",
    "D15(W2)", "D29(W4)", "D57(W8)", "D85(W12)",
    "D113(W16)", "D141(W20)", "D169(W24)",
    "随访 F/U D197(W28)",
]

DISPLAY_NAME: Dict[str, str] = {
    "筛选期": "筛选",
    "基线/随机化": "基线",
    "D15(W2)": "W2",
    "D29(W4)": "W4",
    "D57(W8)": "W8",
    "D85(W12)": "W12",
    "D113(W16)": "W16",
    "D141(W20)": "W20",
    "D169(W24)": "W24",
    "随访 F/U D197(W28)": "W28",
}

# 指标排序优先级
_METRIC_GROUP_ORDER = {
    # 疗效指标
    "UAS7": 100, "HSS": 101, "ISS": 102, "UCT": 103,
    "DLQI": 104, "CU-Q2oL": 105, "PGIC": 106, "PGIS": 107,
    # 体征
    "体重": 200, "收缩压": 201, "舒张压": 202, "脉搏": 203, "体温": 204,
    # 免疫标志物
    "总IgE": 300, "特异性IgE": 301, "嗜酸性粒细胞计数": 302,
    "嗜酸性粒细胞百分比": 303, "嗜碱性粒细胞": 304,
    "补体C3": 305, "补体C4": 306, "类胰蛋白酶": 307, "抗FcεRI抗体": 308,
    "CRP": 309, "ESR": 310, "D-二聚体": 311,
    # 血常规
    "WBC": 400, "RBC": 401, "Hgb": 402, "Plt": 403,
    "中性粒细胞": 404, "淋巴细胞": 405,
    # 肝功
    "ALT": 500, "AST": 501, "ALP": 502, "GGT": 503,
    "TBil": 504, "DBil": 505, "Alb": 506, "总胆红素": 507,
    # 肾功
    "肌酐": 600, "BUN": 601, "eGFR": 602,
    # 血脂
    "TC": 700, "TG": 701, "HDL": 702, "LDL": 703,
    # 甲功
    "TSH": 800, "FT3": 801, "FT4": 802,
    # 尿常规
    "尿蛋白": 900, "尿潜血": 901, "尿糖": 902,
}

CATEGORY_MAP: Dict[str, str] = {}
for k, v in _METRIC_GROUP_ORDER.items():
    if v < 200:
        CATEGORY_MAP[k] = "efficacy"
    elif v < 300:
        CATEGORY_MAP[k] = "vitals"
    elif v < 400:
        CATEGORY_MAP[k] = "immune"
    elif v < 500:
        CATEGORY_MAP[k] = "hematology"
    elif v < 600:
        CATEGORY_MAP[k] = "liver"
    elif v < 700:
        CATEGORY_MAP[k] = "renal"
    elif v < 800:
        CATEGORY_MAP[k] = "lipid"
    elif v < 900:
        CATEGORY_MAP[k] = "thyroid"
    else:
        CATEGORY_MAP[k] = "urinalysis"


def get_visit_num(visit_name: str) -> int:
    """返回访视排序序号，未知访视排最后"""
    try:
        return STRICT_ORDER.index(visit_name)
    except ValueError:
        return 999


def get_strict_rank(metric_name: str) -> int:
    """返回指标排序序号"""
    return _METRIC_GROUP_ORDER.get(metric_name, 9999)


def get_display_name(visit_name: str) -> str:
    """返回访视的简短显示名"""
    return DISPLAY_NAME.get(visit_name, visit_name)


# ── Sheet 解析 ────────────────────────────────────────────

def _safe_read(xls: pd.ExcelFile, sheet: str) -> Optional[pd.DataFrame]:
    """安全读取 Sheet，缺失时返回 None"""
    if sheet in xls.sheet_names:
        df = pd.read_excel(xls, sheet_name=sheet)
        return df
    return None


def load_study_data(file_path: str) -> Dict[str, Optional[pd.DataFrame]]:
    """解析 Excel 中所有 Sheet，返回 dict"""
    xls = pd.ExcelFile(file_path)
    data: Dict[str, Optional[pd.DataFrame]] = {
        "DM": _safe_read(xls, "DM"),
        "UAS": _safe_read(xls, "UAS"),
        "PRO": _safe_read(xls, "PRO"),
        "LB": _safe_read(xls, "LB"),
        "VS": _safe_read(xls, "VS"),
        "AE": _safe_read(xls, "AE"),
        "CM": _safe_read(xls, "CM"),
        "EX": _safe_read(xls, "EX"),
        "DS": _safe_read(xls, "DS"),
        "PK": _safe_read(xls, "PK"),
    }
    # 排序访视
    for key in ["UAS", "PRO", "LB", "VS", "EX"]:
        df = data.get(key)
        if df is not None and "访视名称" in df.columns:
            df["_visit_rank"] = df["访视名称"].apply(get_visit_num)
            data[key] = df.sort_values(["受试者代码", "_visit_rank"]).reset_index(drop=True)
    return data


# ── 随机化名单缓存 ─────────────────────────────────────────

_DB_DIR: str = ""


def set_db_dir(path: str):
    global _DB_DIR
    _DB_DIR = path
    os.makedirs(path, exist_ok=True)


def _cache_path() -> str:
    return os.path.join(_DB_DIR or ".", "dsrand_cache.json")


def cache_dsrand(df_ds: pd.DataFrame):
    """缓存随机化名单到 JSON"""
    if df_ds is None or df_ds.empty:
        return
    records = df_ds.to_dict(orient="records")
    with open(_cache_path(), "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, default=str)


def load_cached_dsrand() -> Optional[pd.DataFrame]:
    """加载缓存的随机化名单"""
    cp = _cache_path()
    if not os.path.exists(cp):
        return None
    with open(cp, "r", encoding="utf-8") as f:
        records = json.load(f)
    return pd.DataFrame(records) if records else None


# ── 多研究管理 ─────────────────────────────────────────────

def list_studies(data_dir: str = "data") -> List[str]:
    """列出 data/ 下的研究目录"""
    if not os.path.isdir(data_dir):
        return []
    return sorted([
        d for d in os.listdir(data_dir)
        if os.path.isdir(os.path.join(data_dir, d))
    ])


def get_study_file(study_name: str, data_dir: str = "data") -> Optional[str]:
    """获取研究目录下的第一个 xlsx 文件路径"""
    study_path = os.path.join(data_dir, study_name)
    if not os.path.isdir(study_path):
        return None
    for f in os.listdir(study_path):
        if f.endswith(".xlsx") and not f.startswith("~"):
            return os.path.join(study_path, f)
    return None


def get_subject_list(df_ds: Optional[pd.DataFrame],
                     randomized_only: bool = True) -> List[str]:
    """获取受试者列表"""
    if df_ds is None or df_ds.empty:
        return []
    if randomized_only and "随机号" in df_ds.columns:
        df = df_ds[df_ds["随机号"].notna() & (df_ds["随机号"] != "")]
    else:
        df = df_ds
    if "受试者代码" in df.columns:
        return sorted(df["受试者代码"].unique().tolist())
    return []


def get_subject_dm(df_dm: Optional[pd.DataFrame], subject_id: str) -> Dict:
    """获取单个受试者的人口学信息"""
    if df_dm is None or df_dm.empty:
        return {}
    row = df_dm[df_dm["受试者代码"] == subject_id]
    if row.empty:
        return {}
    r = row.iloc[0]
    info = {}
    for col in ["年龄", "性别", "身高", "体重", "种族", "病程", "既往抗组胺药治疗失败次数"]:
        if col in r.index:
            info[col] = r[col]
    # BMI
    if "身高" in info and "体重" in info:
        try:
            h = float(info["身高"]) / 100
            w = float(info["体重"])
            info["BMI"] = round(w / (h * h), 1) if h > 0 else None
        except (ValueError, TypeError):
            info["BMI"] = None
    return info


def get_subject_dose_group(df_ds: Optional[pd.DataFrame], subject_id: str) -> str:
    """获取受试者的剂量组"""
    if df_ds is None or df_ds.empty:
        return "未知"
    row = df_ds[df_ds["受试者代码"] == subject_id]
    if row.empty:
        return "未知"
    col = "分配的剂量组"
    if col in row.columns:
        return str(row.iloc[0][col])
    return "未知"


def get_baseline_value(df: Optional[pd.DataFrame], subject_id: str,
                       item_col: str, item_name: str,
                       value_col: str = "结果") -> Optional[float]:
    """获取基线值"""
    if df is None or df.empty:
        return None
    mask = (df["受试者代码"] == subject_id)
    if item_col in df.columns:
        mask = mask & (df[item_col] == item_name)
    if "访视名称" in df.columns:
        mask = mask & (df["访视名称"] == "基线/随机化")
    rows = df[mask]
    if rows.empty:
        return None
    try:
        return float(rows.iloc[0][value_col])
    except (ValueError, TypeError):
        return None
