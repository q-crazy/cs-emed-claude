"""
tests/test_db.py — SQLite 审阅记录测试
"""
import os, sys, pytest, tempfile, shutil

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.db import (
    set_db_dir, save_review_log, load_review_log,
    get_all_review_progress, get_review_stats, get_review_status,
    _table_ensured,
)


@pytest.fixture(autouse=True)
def setup_temp_db(tmp_path):
    """每个测试使用临时数据库 (tmp_path is managed by pytest, avoids Windows lock issues)"""
    db_dir = str(tmp_path / "testdb")
    set_db_dir(db_dir)
    yield
    # pytest's tmp_path handles cleanup automatically after the session


class TestReviewLog:
    def test_save_and_load(self):
        save_review_log("SUBJ-001", "有质疑", "测试备注", "md1",
                       uas7_trend="恶化", safety_flag="关注")
        rec = load_review_log("SUBJ-001")
        assert rec is not None
        assert rec["subject_id"] == "SUBJ-001"
        assert rec["status"] == "有质疑"
        assert rec["notes"] == "测试备注"
        assert rec["reviewer"] == "md1"
        assert rec["uas7_trend"] == "恶化"
        assert rec["safety_flag"] == "关注"

    def test_overwrite(self):
        save_review_log("SUBJ-002", "有质疑", "第一次", "md1")
        save_review_log("SUBJ-002", "无质疑", "第二次", "md2")
        rec = load_review_log("SUBJ-002")
        assert rec["status"] == "无质疑"
        assert rec["notes"] == "第二次"
        assert rec["reviewer"] == "md2"

    def test_load_nonexistent(self):
        rec = load_review_log("NONEXISTENT")
        assert rec is None

    def test_review_status(self):
        assert get_review_status("NEW") == "待审阅"
        save_review_log("NEW", "有质疑", "", "md1")
        assert get_review_status("NEW") == "有质疑"


class TestReviewStats:
    def test_stats_empty(self):
        stats = get_review_stats()
        assert stats["total"] == 0
        assert stats["reviewed"] == 0

    def test_stats_with_data(self):
        save_review_log("S1", "有质疑", "", "md1", safety_flag="严重关注")
        save_review_log("S2", "无质疑", "", "md1")
        save_review_log("S3", "跳过", "", "md1")
        save_review_log("S4", "有质疑", "", "md2", uas7_trend="恶化")

        stats = get_review_stats()
        assert stats["total"] == 4
        assert stats["reviewed"] == 3  # 有质疑 + 无质疑
        assert stats["with_query"] == 2
        assert stats["skipped"] == 1
        assert stats["worsening"] == 1
        assert stats["serious_safety"] == 1

    def test_progress_filter_by_reviewer(self):
        save_review_log("S1", "有质疑", "", "md1")
        save_review_log("S2", "无质疑", "", "md2")

        df_md1 = get_all_review_progress(reviewer="md1")
        assert len(df_md1) == 1
        assert df_md1.iloc[0]["reviewer"] == "md1"

        df_all = get_all_review_progress()
        assert len(df_all) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
