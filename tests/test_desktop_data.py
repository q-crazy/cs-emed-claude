"""
tests/test_desktop_data.py — 桌面端数据计算测试
"""
import os, sys, pytest
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.data_loader import load_study_data, get_subject_list
from desktop_data import (
    build_metric_summaries, build_plot_df,
    build_gantt_rows, build_uas7_trend_data,
)


TEST_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "CSU-2025-001", "test_data.xlsx")


@pytest.fixture(scope="module")
def study_data():
    if not os.path.exists(TEST_DATA_PATH):
        pytest.skip("测试数据不存在")
    return load_study_data(TEST_DATA_PATH)


@pytest.fixture(scope="module")
def subject_id(study_data):
    subjects = get_subject_list(study_data["DS"])
    return subjects[0]


# ── 指标摘要 ──────────────────────────────────────────────

class TestMetricSummaries:
    def test_returns_list(self, study_data, subject_id):
        summaries = build_metric_summaries(
            subject_id, study_data["LB"], study_data["UAS"],
            study_data["PRO"], study_data["VS"]
        )
        assert isinstance(summaries, list)
        assert len(summaries) > 0

    def test_uas7_included(self, study_data, subject_id):
        summaries = build_metric_summaries(
            subject_id, study_data["LB"], study_data["UAS"],
            study_data["PRO"], study_data["VS"]
        )
        names = [s["name"] for s in summaries]
        assert "UAS7" in names

    def test_summary_structure(self, study_data, subject_id):
        summaries = build_metric_summaries(
            subject_id, study_data["LB"], study_data["UAS"],
            study_data["PRO"], study_data["VS"]
        )
        required_keys = ["name", "display_name", "category", "baseline",
                        "latest", "change", "change_pct", "trend",
                        "out_of_range_count", "has_cs", "has_ae"]
        for s in summaries:
            for key in required_keys:
                assert key in s, f"Missing key: {key}"

    def test_categories_valid(self, study_data, subject_id):
        summaries = build_metric_summaries(
            subject_id, study_data["LB"], study_data["UAS"],
            study_data["PRO"], study_data["VS"]
        )
        valid_cats = {"efficacy", "vitals", "immune", "hematology",
                     "liver", "renal", "lipid", "thyroid", "urinalysis", "safety"}
        for s in summaries:
            assert s["category"] in valid_cats, f"Invalid category: {s['category']}"

    def test_trend_values(self, study_data, subject_id):
        summaries = build_metric_summaries(
            subject_id, study_data["LB"], study_data["UAS"],
            study_data["PRO"], study_data["VS"]
        )
        valid_trends = {"improving", "stable", "worsening"}
        for s in summaries:
            assert s["trend"] in valid_trends, f"Invalid trend: {s['trend']}"

    def test_sorted_by_rank(self, study_data, subject_id):
        """摘要应按指标排序"""
        from shared.data_loader import get_strict_rank
        summaries = build_metric_summaries(
            subject_id, study_data["LB"], study_data["UAS"],
            study_data["PRO"], study_data["VS"]
        )
        ranks = [get_strict_rank(s["name"]) for s in summaries]
        assert ranks == sorted(ranks), "指标应按预定义顺序排列"


# ── 趋势图数据 ────────────────────────────────────────────

class TestPlotData:
    def test_uas7_plot(self, study_data, subject_id):
        df, ref_lo, ref_hi, color = build_plot_df(
            "UAS7", subject_id, df_uas=study_data["UAS"]
        )
        assert df is not None
        assert len(df) > 0
        assert "visit" in df.columns
        assert "value" in df.columns

    def test_lab_plot(self, study_data, subject_id):
        df, ref_lo, ref_hi, color = build_plot_df(
            "ALT", subject_id, df_lb=study_data["LB"]
        )
        assert df is not None
        assert ref_lo is not None or ref_hi is not None

    def test_nonexistent_metric(self, study_data, subject_id):
        df, _, _, _ = build_plot_df(
            "不存在的指标", subject_id, df_lb=study_data["LB"]
        )
        assert df is None


# ── 甘特图 ────────────────────────────────────────────────

class TestGanttRows:
    def test_returns_list(self, study_data, subject_id):
        rows = build_gantt_rows(
            subject_id, study_data["AE"], study_data["CM"], study_data["EX"]
        )
        assert isinstance(rows, list)

    def test_row_structure(self, study_data, subject_id):
        rows = build_gantt_rows(
            subject_id, study_data["AE"], study_data["CM"], study_data["EX"]
        )
        for r in rows:
            assert "type" in r
            assert "name" in r
            assert "start" in r
            assert "color" in r
            assert r["type"] in ("AE", "CM", "EX")

    def test_rescue_color(self, study_data):
        """急救用药应为红色"""
        subjects = get_subject_list(study_data["DS"])
        for subj in subjects:
            rows = build_gantt_rows(subj, study_data["AE"], study_data["CM"], study_data["EX"])
            for r in rows:
                if r["type"] == "CM" and r.get("is_rescue"):
                    assert r["color"] == "#dc2626", "急救用药应为红色"

    def test_ex_missed_dosing(self, study_data):
        """C02-026 应有漏给药记录"""
        rows = build_gantt_rows("C02-026", study_data["AE"], study_data["CM"], study_data["EX"])
        missed = [r for r in rows if r["type"] == "EX" and r.get("is_missed")]
        assert len(missed) >= 2, "C02-026 应有至少 2 次漏给药"


# ── UAS7 趋势大图 ─────────────────────────────────────────

class TestUAS7Trend:
    def test_trend_data(self, study_data, subject_id):
        result = build_uas7_trend_data(
            subject_id, study_data["UAS"], study_data["AE"], study_data["CM"]
        )
        assert "uas7" in result
        assert "visits" in result
        assert len(result["uas7"]) > 0
        assert len(result["visits"]) == len(result["uas7"])


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
