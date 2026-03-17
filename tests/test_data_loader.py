"""
tests/test_data_loader.py — 数据加载模块测试
"""
import os, sys, pytest
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.data_loader import (
    load_study_data, get_visit_num, get_strict_rank, get_display_name,
    get_subject_list, get_subject_dm, get_subject_dose_group,
    STRICT_ORDER, DISPLAY_NAME, CATEGORY_MAP,
    list_studies, get_study_file,
)


TEST_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "CSU-2025-001", "test_data.xlsx")


@pytest.fixture(scope="module")
def study_data():
    """加载测试数据"""
    if not os.path.exists(TEST_DATA_PATH):
        pytest.skip("测试数据文件不存在，请先运行 generate_test_data.py")
    return load_study_data(TEST_DATA_PATH)


# ── 访视排序 ──────────────────────────────────────────────

class TestVisitOrdering:
    def test_strict_order_length(self):
        assert len(STRICT_ORDER) == 10

    def test_visit_num_baseline(self):
        assert get_visit_num("基线/随机化") == 1

    def test_visit_num_screening(self):
        assert get_visit_num("筛选期") == 0

    def test_visit_num_w12(self):
        assert get_visit_num("D85(W12)") == 5

    def test_visit_num_unknown(self):
        assert get_visit_num("未知访视") == 999

    def test_display_name(self):
        assert get_display_name("D85(W12)") == "W12"
        assert get_display_name("基线/随机化") == "基线"
        assert get_display_name("unknown") == "unknown"


# ── 指标排序 ──────────────────────────────────────────────

class TestMetricOrdering:
    def test_uas7_before_alt(self):
        assert get_strict_rank("UAS7") < get_strict_rank("ALT")

    def test_efficacy_before_safety(self):
        assert get_strict_rank("UCT") < get_strict_rank("嗜酸性粒细胞计数")

    def test_liver_before_renal(self):
        assert get_strict_rank("ALT") < get_strict_rank("肌酐")

    def test_unknown_metric(self):
        assert get_strict_rank("未知指标") == 9999

    def test_category_map(self):
        assert CATEGORY_MAP["UAS7"] == "efficacy"
        assert CATEGORY_MAP["ALT"] == "liver"
        assert CATEGORY_MAP["嗜酸性粒细胞计数"] == "immune"


# ── 数据加载 ──────────────────────────────────────────────

class TestDataLoading:
    def test_all_sheets_loaded(self, study_data):
        expected = ["DM", "UAS", "PRO", "LB", "VS", "AE", "CM", "EX", "DS"]
        for sheet in expected:
            assert sheet in study_data
            assert study_data[sheet] is not None, f"Sheet {sheet} 应该不为 None"

    def test_dm_columns(self, study_data):
        dm = study_data["DM"]
        assert "受试者代码" in dm.columns
        assert "年龄" in dm.columns
        assert "性别" in dm.columns

    def test_dm_row_count(self, study_data):
        dm = study_data["DM"]
        assert len(dm) == 80, f"应有 80 例受试者，实际 {len(dm)}"

    def test_uas_has_uas7(self, study_data):
        uas = study_data["UAS"]
        assert "UAS7" in uas.columns

    def test_lb_has_required_columns(self, study_data):
        lb = study_data["LB"]
        for col in ["受试者代码", "访视名称", "检查项", "结果", "参考范围下限", "参考范围上限"]:
            assert col in lb.columns, f"LB 缺少列 {col}"

    def test_ds_has_dose_group(self, study_data):
        ds = study_data["DS"]
        assert "分配的剂量组" in ds.columns
        groups = ds["分配的剂量组"].unique()
        assert "安慰剂" in groups
        assert "高剂量" in groups

    def test_visit_sorting(self, study_data):
        """验证访视已排序"""
        uas = study_data["UAS"]
        subj = uas["受试者代码"].iloc[0]
        sub = uas[uas["受试者代码"] == subj]
        ranks = sub["_visit_rank"].tolist()
        assert ranks == sorted(ranks), "访视应按顺序排列"


# ── 受试者工具函数 ────────────────────────────────────────

class TestSubjectUtils:
    def test_subject_list(self, study_data):
        subjects = get_subject_list(study_data["DS"])
        assert len(subjects) > 0
        assert len(subjects) <= 80

    def test_subject_dm(self, study_data):
        subjects = get_subject_list(study_data["DS"])
        info = get_subject_dm(study_data["DM"], subjects[0])
        assert "年龄" in info
        assert "性别" in info
        assert info.get("BMI") is not None

    def test_subject_dose_group(self, study_data):
        subjects = get_subject_list(study_data["DS"])
        dose = get_subject_dose_group(study_data["DS"], subjects[0])
        assert dose in ["安慰剂", "低剂量", "中剂量", "高剂量"]

    def test_subject_dm_missing(self, study_data):
        info = get_subject_dm(study_data["DM"], "NONEXISTENT-999")
        assert info == {}


# ── 多研究管理 ────────────────────────────────────────────

class TestStudyManagement:
    def test_list_studies(self):
        data_dir = os.path.join(os.path.dirname(__file__), "..", "data")
        studies = list_studies(data_dir)
        if os.path.exists(os.path.join(data_dir, "CSU-2025-001")):
            assert "CSU-2025-001" in studies

    def test_get_study_file(self):
        data_dir = os.path.join(os.path.dirname(__file__), "..", "data")
        path = get_study_file("CSU-2025-001", data_dir)
        if os.path.exists(os.path.join(data_dir, "CSU-2025-001")):
            assert path is not None
            assert path.endswith(".xlsx")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
