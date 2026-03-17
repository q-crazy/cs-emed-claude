"""
shared/db.py — SQLite 审阅记录持久化
"""
import os, sqlite3, datetime
from typing import List, Dict, Optional
import pandas as pd

_DB_DIR = "."
_DB_NAME = "review_log.db"
_table_ensured: Dict[str, bool] = {}   # track which DB paths have been initialised


def set_db_dir(path: str):
    global _DB_DIR, _table_ensured
    _DB_DIR = path
    os.makedirs(path, exist_ok=True)
    # Force re-init for the new directory
    db = _db_path()
    if db in _table_ensured:
        del _table_ensured[db]


def _db_path() -> str:
    return os.path.join(_DB_DIR, _DB_NAME)


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path(), timeout=10)
    conn.row_factory = sqlite3.Row
    _lazy_ensure_table(conn)
    return conn


def _lazy_ensure_table(conn: sqlite3.Connection):
    """Create the table if we haven't already for this DB file."""
    db = _db_path()
    if db not in _table_ensured:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS review_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id  TEXT NOT NULL,
                status      TEXT NOT NULL DEFAULT '待审阅',
                notes       TEXT DEFAULT '',
                reviewer    TEXT DEFAULT '',
                timestamp   DATETIME DEFAULT CURRENT_TIMESTAMP,
                uas7_trend      TEXT DEFAULT '',
                efficacy_comment TEXT DEFAULT '',
                safety_flag     TEXT DEFAULT '正常'
            )
        """)
        conn.commit()
        _table_ensured[db] = True


# ---------- public API (unchanged signatures) ----------

def save_review_log(subject_id: str, status: str, notes: str,
                    reviewer: str,
                    uas7_trend: str = "",
                    efficacy_comment: str = "",
                    safety_flag: str = "正常"):
    """保存或更新审阅记录（每受试者保留最新一条）"""
    conn = _get_conn()
    # 删除旧记录
    conn.execute("DELETE FROM review_log WHERE subject_id = ?", (subject_id,))
    conn.execute("""
        INSERT INTO review_log
            (subject_id, status, notes, reviewer, timestamp,
             uas7_trend, efficacy_comment, safety_flag)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (subject_id, status, notes, reviewer,
          datetime.datetime.now().isoformat(),
          uas7_trend, efficacy_comment, safety_flag))
    conn.commit()
    conn.close()


def load_review_log(subject_id: str) -> Optional[Dict]:
    """加载指定受试者的审阅记录"""
    conn = _get_conn()
    row = conn.execute(
        "SELECT * FROM review_log WHERE subject_id = ? ORDER BY timestamp DESC LIMIT 1",
        (subject_id,)
    ).fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def get_all_review_progress(reviewer: Optional[str] = None) -> pd.DataFrame:
    """获取所有审阅进度"""
    conn = _get_conn()
    if reviewer:
        df = pd.read_sql_query(
            "SELECT * FROM review_log WHERE reviewer = ? ORDER BY timestamp DESC",
            conn, params=(reviewer,))
    else:
        df = pd.read_sql_query(
            "SELECT * FROM review_log ORDER BY timestamp DESC", conn)
    conn.close()
    return df


def get_review_stats() -> Dict:
    """统计审阅概况"""
    conn = _get_conn()
    cur = conn.cursor()
    total = cur.execute("SELECT COUNT(DISTINCT subject_id) FROM review_log").fetchone()[0]
    reviewed = cur.execute(
        "SELECT COUNT(DISTINCT subject_id) FROM review_log WHERE status IN ('有质疑','无质疑')"
    ).fetchone()[0]
    with_query = cur.execute(
        "SELECT COUNT(DISTINCT subject_id) FROM review_log WHERE status = '有质疑'"
    ).fetchone()[0]
    skipped = cur.execute(
        "SELECT COUNT(DISTINCT subject_id) FROM review_log WHERE status = '跳过'"
    ).fetchone()[0]
    worsening = cur.execute(
        "SELECT COUNT(DISTINCT subject_id) FROM review_log WHERE uas7_trend = '恶化'"
    ).fetchone()[0]
    serious_safety = cur.execute(
        "SELECT COUNT(DISTINCT subject_id) FROM review_log WHERE safety_flag = '严重关注'"
    ).fetchone()[0]
    conn.close()
    return {
        "total": total,
        "reviewed": reviewed,
        "with_query": with_query,
        "skipped": skipped,
        "worsening": worsening,
        "serious_safety": serious_safety,
    }


def get_review_status(subject_id: str) -> str:
    """获取受试者的审阅状态"""
    rec = load_review_log(subject_id)
    return rec["status"] if rec else "待审阅"
