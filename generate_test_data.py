"""
generate_test_data.py — 生成模拟 CSU II 期试验数据
4 个中心，80 例受试者，4 个剂量组
"""
import os
import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

random.seed(42)
np.random.seed(42)

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "data", "CSU-2025-001")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "test_data.xlsx")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── 常量 ──────────────────────────────────────────────────
CENTERS = ["C01", "C02", "C03", "C04"]
DOSE_GROUPS = ["安慰剂", "低剂量", "中剂量", "高剂量"]
N_PER_GROUP = 20
TOTAL = N_PER_GROUP * len(DOSE_GROUPS)

VISITS = [
    ("筛选期", -14),
    ("基线/随机化", 0),
    ("D15(W2)", 15),
    ("D29(W4)", 29),
    ("D57(W8)", 57),
    ("D85(W12)", 85),
    ("D113(W16)", 113),
    ("D141(W20)", 141),
    ("D169(W24)", 169),
    ("随访 F/U D197(W28)", 197),
]

BASE_DATE = datetime(2025, 3, 1)

# Lab reference ranges
LAB_ITEMS = {
    "嗜酸性粒细胞计数": (0.02, 0.5, "×10⁹/L"),
    "嗜酸性粒细胞百分比": (0.4, 8.0, "%"),
    "嗜碱性粒细胞": (0.0, 0.1, "×10⁹/L"),
    "总IgE": (0, 100, "IU/mL"),
    "CRP": (0, 10, "mg/L"),
    "ESR": (0, 20, "mm/h"),
    "补体C3": (0.9, 1.8, "g/L"),
    "补体C4": (0.1, 0.4, "g/L"),
    "类胰蛋白酶": (0, 11.4, "μg/L"),
    "D-二聚体": (0, 0.5, "mg/L"),
    "WBC": (3.5, 9.5, "×10⁹/L"),
    "RBC": (4.3, 5.8, "×10¹²/L"),
    "Hgb": (130, 175, "g/L"),
    "Plt": (125, 350, "×10⁹/L"),
    "中性粒细胞": (1.8, 6.3, "×10⁹/L"),
    "淋巴细胞": (1.1, 3.2, "×10⁹/L"),
    "ALT": (7, 40, "U/L"),
    "AST": (13, 35, "U/L"),
    "ALP": (45, 125, "U/L"),
    "GGT": (10, 60, "U/L"),
    "TBil": (3.4, 17.1, "μmol/L"),
    "总胆红素": (3.4, 17.1, "μmol/L"),
    "DBil": (0, 3.4, "μmol/L"),
    "Alb": (40, 55, "g/L"),
    "肌酐": (57, 111, "μmol/L"),
    "BUN": (3.1, 8.0, "mmol/L"),
    "eGFR": (90, 120, "mL/min"),
    "TC": (2.8, 5.2, "mmol/L"),
    "TG": (0.56, 1.7, "mmol/L"),
    "HDL": (1.0, 1.6, "mmol/L"),
    "LDL": (2.1, 3.4, "mmol/L"),
    "TSH": (0.27, 4.2, "mIU/L"),
    "FT3": (3.1, 6.8, "pmol/L"),
    "FT4": (12, 22, "pmol/L"),
}


def _gen_subjects():
    subjects = []
    for i in range(TOTAL):
        center = CENTERS[i % len(CENTERS)]
        dose_idx = i // N_PER_GROUP
        dose = DOSE_GROUPS[dose_idx]
        subj_id = f"{center}-{i+1:03d}"
        subjects.append({
            "subject_id": subj_id,
            "center": center,
            "dose_group": dose,
            "dose_idx": dose_idx,
        })
    return subjects


def _gen_dm(subjects):
    rows = []
    for s in subjects:
        age = random.randint(18, 65)
        sex = random.choice(["男", "女"])
        height = round(random.gauss(168 if sex == "男" else 160, 8), 1)
        weight = round(random.gauss(70 if sex == "男" else 58, 12), 1)
        rows.append({
            "受试者代码": s["subject_id"],
            "年龄": age, "性别": sex,
            "身高": height, "体重": weight,
            "种族": "亚洲人",
            "病程": random.randint(6, 120),
            "既往抗组胺药治疗失败次数": random.randint(1, 5),
        })
    return pd.DataFrame(rows)


def _gen_uas(subjects):
    rows = []
    for s in subjects:
        bl_uas7 = random.randint(16, 42)
        dose = s["dose_group"]

        # Improvement rates
        if dose == "安慰剂":
            improvement = 0.20
        elif dose == "低剂量":
            improvement = 0.40
        elif dose == "中剂量":
            improvement = 0.60
        else:
            improvement = 0.70

        # Special cases
        is_placebo_superresponder = (dose == "安慰剂" and s["subject_id"] in ["C01-001", "C02-021"])
        is_nonresponder = (dose == "高剂量" and s["subject_id"] == "C04-061")
        is_rebound = (dose == "中剂量" and s["subject_id"] == "C03-041")

        for visit_name, day in VISITS:
            visit_date = BASE_DATE + timedelta(days=day + random.randint(-2, 2))

            if visit_name == "筛选期":
                uas7 = bl_uas7 + random.randint(-2, 2)
            elif visit_name == "基线/随机化":
                uas7 = bl_uas7
            else:
                progress = day / 169  # fraction of study
                if is_placebo_superresponder:
                    uas7 = max(0, bl_uas7 * (1 - 0.85 * progress) + random.gauss(0, 2))
                elif is_nonresponder:
                    uas7 = max(0, bl_uas7 * (1 - 0.05 * progress) + random.gauss(0, 3))
                elif is_rebound:
                    if progress < 0.5:
                        uas7 = max(0, bl_uas7 * (1 - 0.8 * progress) + random.gauss(0, 2))
                    else:
                        uas7 = max(0, bl_uas7 * 0.3 + bl_uas7 * 0.4 * (progress - 0.5) + random.gauss(0, 3))
                else:
                    uas7 = max(0, bl_uas7 * (1 - improvement * progress) + random.gauss(0, 3))

            uas7 = round(max(0, min(42, uas7)))
            hss = round(uas7 / 14 * 3 + random.gauss(0, 0.3), 1)
            hss = max(0, min(3, hss))
            iss = round(uas7 / 14 * 3 + random.gauss(0, 0.3), 1)
            iss = max(0, min(3, iss))

            rows.append({
                "受试者代码": s["subject_id"],
                "访视名称": visit_name,
                "评估日期": visit_date.strftime("%Y-%m-%d"),
                "每日风团评分": round(hss, 1),
                "每日瘙痒评分": round(iss, 1),
                "UAS7": uas7,
                "UAS7较基线变化": uas7 - bl_uas7 if visit_name != "筛选期" else None,
                "UAS7较基线变化百分比": round((uas7 - bl_uas7) / bl_uas7 * 100, 1) if visit_name not in ("筛选期", "基线/随机化") and bl_uas7 > 0 else None,
            })
    return pd.DataFrame(rows)


def _gen_pro(subjects):
    rows = []
    for s in subjects:
        bl_uct = random.randint(4, 10)
        bl_dlqi = random.randint(10, 25)
        dose = s["dose_group"]
        improvement = {"安慰剂": 0.15, "低剂量": 0.35, "中剂量": 0.55, "高剂量": 0.65}[dose]

        for visit_name, day in VISITS:
            if visit_name == "筛选期":
                continue
            progress = max(0, day / 169)
            uct = min(16, max(0, round(bl_uct + (16 - bl_uct) * improvement * progress + random.gauss(0, 1))))
            dlqi = max(0, round(bl_dlqi * (1 - improvement * progress) + random.gauss(0, 2)))
            cuq2ol = round(random.uniform(20, 80) * (1 - improvement * progress), 1)
            pgic = max(1, min(7, round(4 - improvement * 3 * progress + random.gauss(0, 0.5))))
            pgis = max(1, min(5, round(3 - improvement * 2 * progress + random.gauss(0, 0.3))))

            visit_date = BASE_DATE + timedelta(days=day)
            rows.append({
                "受试者代码": s["subject_id"],
                "访视名称": visit_name,
                "评估日期": visit_date.strftime("%Y-%m-%d"),
                "UCT": uct, "DLQI": dlqi, "CU-Q2oL": round(cuq2ol, 1),
                "PGIC": pgic, "PGIS": pgis,
            })
    return pd.DataFrame(rows)


def _gen_lb(subjects):
    rows = []
    # Subjects with special lab patterns
    eos_high_subj = ["C01-002", "C02-022"]  # 嗜酸性粒细胞升高
    alt_high_subj = ["C03-043"]  # ALT > 3×ULN
    hys_law_subj = ["C04-064"]  # Hy's Law
    trend_bad_subj = ["C01-005", "C02-025", "C03-045"]  # 趋势恶化

    for s in subjects:
        subj_id = s["subject_id"]
        for visit_name, day in VISITS:
            visit_date = BASE_DATE + timedelta(days=day)
            for item_name, (lo, hi, unit) in LAB_ITEMS.items():
                mean = (lo + hi) / 2
                std = (hi - lo) / 6

                val = round(random.gauss(mean, std), 2)

                # Special patterns
                progress = max(0, day / 169)

                if subj_id in eos_high_subj and item_name == "嗜酸性粒细胞计数":
                    if day > 0:
                        val = round(0.3 + 1.5 * progress + random.gauss(0, 0.1), 2)
                        if subj_id == "C01-002" and day >= 85:
                            val = round(1.8 + random.gauss(0, 0.2), 2)  # > 1.5

                if subj_id == alt_high_subj[0] and item_name == "ALT":
                    if day >= 85:
                        val = round(hi * 3.5 + random.gauss(0, 5), 1)  # > 3×ULN

                if subj_id == hys_law_subj[0]:
                    if item_name == "ALT" and day >= 85:
                        val = round(hi * 4.0 + random.gauss(0, 3), 1)
                    if item_name in ("TBil", "总胆红素") and day >= 85:
                        val = round(hi * 2.5 + random.gauss(0, 1), 1)

                if subj_id in trend_bad_subj and item_name == "ALT":
                    val = round(mean + std * progress * 4 + random.gauss(0, 2), 1)

                val = max(0, val)

                cs = ""
                if val > hi:
                    cs = "CS" if val > hi * 1.5 else "NCS"
                elif val < lo:
                    cs = "CS" if val < lo * 0.5 else "NCS"

                rows.append({
                    "受试者代码": subj_id,
                    "访视名称": visit_name,
                    "检查项": item_name,
                    "结果": val,
                    "单位": unit,
                    "参考范围下限": lo,
                    "参考范围上限": hi,
                    "临床意义": cs,
                    "检查日期": visit_date.strftime("%Y-%m-%d"),
                })
    return pd.DataFrame(rows)


def _gen_vs(subjects):
    rows = []
    vs_items = {
        "收缩压": (90, 140, "mmHg"),
        "舒张压": (60, 90, "mmHg"),
        "脉搏": (60, 100, "次/分"),
        "体温": (36.0, 37.3, "℃"),
        "体重": (50, 90, "kg"),
    }
    for s in subjects:
        base_weight = random.gauss(65, 12)
        for visit_name, day in VISITS:
            visit_date = BASE_DATE + timedelta(days=day)
            for item, (lo, hi, unit) in vs_items.items():
                if item == "体重":
                    val = round(base_weight + random.gauss(0, 1), 1)
                else:
                    val = round(random.gauss((lo + hi) / 2, (hi - lo) / 6), 1)
                rows.append({
                    "受试者代码": s["subject_id"],
                    "访视名称": visit_name,
                    "检查项": item,
                    "结果": round(val, 1),
                    "检查日期": visit_date.strftime("%Y-%m-%d"),
                })
    return pd.DataFrame(rows)


def _gen_ae(subjects):
    rows = []
    common_aes = [
        ("注射部位红斑", "轻度"), ("注射部位疼痛", "轻度"),
        ("头痛", "轻度"), ("鼻咽炎", "轻度"),
        ("上呼吸道感染", "轻度"), ("疲劳", "轻度"),
    ]

    for s in subjects:
        subj_id = s["subject_id"]
        n_ae = random.randint(0, 5)
        for _ in range(n_ae):
            ae_name, base_sev = random.choice(common_aes)
            start_day = random.randint(1, 169)
            dur = random.randint(1, 21)
            start_date = BASE_DATE + timedelta(days=start_day)
            end_date = start_date + timedelta(days=dur)
            sev = random.choice(["轻度", "轻度", "轻度", "中度"]) if base_sev == "轻度" else base_sev
            rel = random.choice(["可能有关", "可能无关", "无关", "肯定有关"])

            rows.append({
                "受试者代码": subj_id,
                "不良事件名称": ae_name,
                "开始日期": start_date.strftime("%Y-%m-%d"),
                "转归日期": end_date.strftime("%Y-%m-%d"),
                "严重程度": sev,
                "与研究药关系": rel,
                "是否SAE": "否",
                "转归结局": "痊愈",
                "是否注射部位反应": "是" if "注射部位" in ae_name else "否",
                "是否过敏反应": "否",
            })

    # Special AEs
    # 血管性水肿
    rows.append({
        "受试者代码": "C01-003", "不良事件名称": "血管性水肿",
        "开始日期": (BASE_DATE + timedelta(days=90)).strftime("%Y-%m-%d"),
        "转归日期": (BASE_DATE + timedelta(days=95)).strftime("%Y-%m-%d"),
        "严重程度": "中度", "与研究药关系": "可能有关",
        "是否SAE": "否", "转归结局": "痊愈",
        "是否注射部位反应": "否", "是否过敏反应": "是",
    })

    # 严重感染 (SAE)
    rows.append({
        "受试者代码": "C02-023", "不良事件名称": "蜂窝织炎",
        "开始日期": (BASE_DATE + timedelta(days=100)).strftime("%Y-%m-%d"),
        "转归日期": (BASE_DATE + timedelta(days=114)).strftime("%Y-%m-%d"),
        "严重程度": "重度", "与研究药关系": "可能有关",
        "是否SAE": "是", "转归结局": "痊愈",
        "是否注射部位反应": "否", "是否过敏反应": "否",
    })

    # 荨麻疹加重 x2
    for subj in ["C01-004", "C03-044"]:
        rows.append({
            "受试者代码": subj, "不良事件名称": "荨麻疹加重",
            "开始日期": (BASE_DATE + timedelta(days=random.randint(60, 120))).strftime("%Y-%m-%d"),
            "转归日期": (BASE_DATE + timedelta(days=random.randint(121, 150))).strftime("%Y-%m-%d"),
            "严重程度": "中度", "与研究药关系": "可能无关",
            "是否SAE": "否", "转归结局": "未痊愈",
            "是否注射部位反应": "否", "是否过敏反应": "否",
        })

    # 注射部位反应 ≥ 3 times
    for i in range(4):
        rows.append({
            "受试者代码": "C04-065", "不良事件名称": f"注射部位红斑",
            "开始日期": (BASE_DATE + timedelta(days=15 + i * 28)).strftime("%Y-%m-%d"),
            "转归日期": (BASE_DATE + timedelta(days=18 + i * 28)).strftime("%Y-%m-%d"),
            "严重程度": "中度" if i > 1 else "轻度",
            "与研究药关系": "肯定有关",
            "是否SAE": "否", "转归结局": "痊愈",
            "是否注射部位反应": "是", "是否过敏反应": "否",
        })

    return pd.DataFrame(rows)


def _gen_cm(subjects):
    rows = []
    for s in subjects:
        subj_id = s["subject_id"]
        # 20-30% use rescue medication
        if random.random() < 0.25:
            n_rescue = random.randint(1, 5)
            for i in range(n_rescue):
                start_day = random.randint(15, 169)
                start_date = BASE_DATE + timedelta(days=start_day)
                end_date = start_date + timedelta(days=random.randint(1, 7))
                drug = random.choice(["氯雷他定", "西替利嗪", "非索非那定", "泼尼松"])
                is_steroid = drug == "泼尼松"
                rows.append({
                    "受试者代码": subj_id,
                    "药物名称": drug,
                    "适应症": "荨麻疹症状控制",
                    "开始日期": start_date.strftime("%Y-%m-%d"),
                    "结束日期": end_date.strftime("%Y-%m-%d"),
                    "剂量": "10mg" if not is_steroid else "20mg",
                    "是否急救用药": "是",
                })

        # Regular concomitant meds
        if random.random() < 0.4:
            rows.append({
                "受试者代码": subj_id,
                "药物名称": random.choice(["对乙酰氨基酚", "布洛芬", "奥美拉唑"]),
                "适应症": random.choice(["头痛", "胃部不适", "关节痛"]),
                "开始日期": (BASE_DATE + timedelta(days=random.randint(1, 100))).strftime("%Y-%m-%d"),
                "结束日期": (BASE_DATE + timedelta(days=random.randint(101, 169))).strftime("%Y-%m-%d"),
                "剂量": "常规剂量",
                "是否急救用药": "否",
            })
    return pd.DataFrame(rows)


def _gen_ex(subjects):
    rows = []
    dosing_visits = [v for v in VISITS if v[0] not in ("筛选期", "随访 F/U D197(W28)")]
    for s in subjects:
        subj_id = s["subject_id"]
        dose = s["dose_group"]
        dose_val = {"安慰剂": "安慰剂", "低剂量": "150mg", "中剂量": "300mg", "高剂量": "600mg"}[dose]

        for visit_name, day in dosing_visits:
            visit_date = BASE_DATE + timedelta(days=day)
            is_missed = False

            # 5% miss rate, one subject with 2 consecutive misses
            if subj_id == "C02-026" and visit_name in ("D29(W4)", "D57(W8)"):
                is_missed = True
            elif random.random() < 0.05:
                is_missed = True

            rows.append({
                "受试者代码": subj_id,
                "访视名称": visit_name,
                "给药日期": visit_date.strftime("%Y-%m-%d"),
                "剂量组": dose,
                "实际给药剂量": dose_val if not is_missed else "未给药",
                "给药部位": random.choice(["左臂", "右臂", "左腹", "右腹"]) if not is_missed else "",
                "是否漏给药": "是" if is_missed else "否",
            })
    return pd.DataFrame(rows)


def _gen_ds(subjects):
    rows = []
    for s in subjects:
        rand_date = BASE_DATE + timedelta(days=random.randint(-3, 3))
        completed = random.random() > 0.1
        early_term = None
        early_reason = ""
        if not completed:
            early_term = (BASE_DATE + timedelta(days=random.randint(30, 150))).strftime("%Y-%m-%d")
            early_reason = random.choice(["撤回知情同意", "AE", "失访", "方案违背"])

        rows.append({
            "受试者代码": s["subject_id"],
            "随机化日期": rand_date.strftime("%Y-%m-%d"),
            "随机号": f"R-{s['subject_id'][-3:]}",
            "分配的剂量组": s["dose_group"],
            "是否完成研究": "是" if completed else "否",
            "提前终止原因": early_reason,
            "提前终止日期": early_term or "",
        })
    return pd.DataFrame(rows)


def main():
    print("生成 CSU II 期模拟数据...")
    subjects = _gen_subjects()

    print(f"  受试者: {len(subjects)} 例")

    dm = _gen_dm(subjects)
    uas = _gen_uas(subjects)
    pro = _gen_pro(subjects)
    lb = _gen_lb(subjects)
    vs = _gen_vs(subjects)
    ae = _gen_ae(subjects)
    cm = _gen_cm(subjects)
    ex = _gen_ex(subjects)
    ds = _gen_ds(subjects)

    print(f"  DM: {len(dm)} 行")
    print(f"  UAS: {len(uas)} 行")
    print(f"  PRO: {len(pro)} 行")
    print(f"  LB: {len(lb)} 行")
    print(f"  VS: {len(vs)} 行")
    print(f"  AE: {len(ae)} 行")
    print(f"  CM: {len(cm)} 行")
    print(f"  EX: {len(ex)} 行")
    print(f"  DS: {len(ds)} 行")

    with pd.ExcelWriter(OUTPUT_FILE, engine="openpyxl") as writer:
        dm.to_excel(writer, sheet_name="DM", index=False)
        uas.to_excel(writer, sheet_name="UAS", index=False)
        pro.to_excel(writer, sheet_name="PRO", index=False)
        lb.to_excel(writer, sheet_name="LB", index=False)
        vs.to_excel(writer, sheet_name="VS", index=False)
        ae.to_excel(writer, sheet_name="AE", index=False)
        cm.to_excel(writer, sheet_name="CM", index=False)
        ex.to_excel(writer, sheet_name="EX", index=False)
        ds.to_excel(writer, sheet_name="DS", index=False)

    print(f"\n✅ 数据已保存到: {OUTPUT_FILE}")
    print(f"   文件大小: {os.path.getsize(OUTPUT_FILE) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
