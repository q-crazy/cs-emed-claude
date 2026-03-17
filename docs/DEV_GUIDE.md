# CSU-eMed 开发指南

> **慢性荨麻疹（CSU）II 期临床试验数据审阅平台 — 开发者手册**
>
> 版本 1.0 · 2026-03

---

## 目录

1. [架构总览](#1-架构总览)
2. [项目结构](#2-项目结构)
3. [环境搭建](#3-环境搭建)
4. [核心模块详解](#4-核心模块详解)
5. [数据流与状态管理](#5-数据流与状态管理)
6. [医学规则引擎](#6-医学规则引擎)
7. [前端样式与组件](#7-前端样式与组件)
8. [数据库设计](#8-数据库设计)
9. [测试](#9-测试)
10. [配置管理](#10-配置管理)
11. [扩展指南](#11-扩展指南)
12. [部署](#12-部署)
13. [编码规范](#13-编码规范)
14. [故障排除](#14-故障排除)

---

## 1. 架构总览

```
┌─────────────────────────────────────────────────────────┐
│                    浏览器（Chrome / Safari / PWA）        │
└────────────────────────┬────────────────────────────────┘
                         │ HTTP / WebSocket
┌────────────────────────▼────────────────────────────────┐
│              Streamlit Runtime (app.py)                  │
│                                                         │
│  ┌─────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │ auth.py │  │ data_loader  │  │ medical_engine.py │  │
│  │ (登录)  │  │  (Excel解析) │  │  (规则引擎)       │  │
│  └─────────┘  └──────┬───────┘  └─────────┬─────────┘  │
│                      │                    │             │
│  ┌─────────┐  ┌──────▼───────┐  ┌────────▼──────────┐  │
│  │  nav.py │  │desktop_data  │  │  mobile_ui.py     │  │
│  │ (导航)  │  │ (计算层)     │  │  (移动端渲染)     │  │
│  └─────────┘  └──────────────┘  └───────────────────┘  │
│                                                         │
│  ┌───────────┐  ┌────────────┐  ┌───────────────────┐  │
│  │ styles.py │  │   db.py    │  │ OpenAI API (可选) │  │
│  │ (全局CSS) │  │  (SQLite)  │  │                   │  │
│  └───────────┘  └──────┬─────┘  └───────────────────┘  │
│                        │                                │
│                 ┌──────▼──────┐                         │
│                 │review_log.db│                         │
│                 │  (SQLite)   │                         │
│                 └─────────────┘                         │
└─────────────────────────────────────────────────────────┘
```

### 技术栈

| 层级       | 技术                   | 说明                             |
| ---------- | ---------------------- | -------------------------------- |
| 前端       | Streamlit + Plotly     | 声明式 UI + 交互式图表           |
| 样式       | 自定义 CSS（HTML注入） | 深色侧边栏 + 矩阵色标 + PWA meta |
| 数据处理   | Pandas + NumPy         | Excel 解析、数据聚合             |
| 规则引擎   | 纯 Python              | 10 条离线医学规则                |
| 持久化     | SQLite                 | 审阅记录日志                     |
| AI（可选） | OpenAI API             | AI 辅助分析（可配置）            |

---

## 2. 项目结构

```
csu-emed/
├── app.py                    # 主入口、路由、页面渲染
├── medical_engine.py         # 医学规则引擎（10条规则）
├── desktop_data.py           # 桌面端数据计算层
├── mobile_ui.py              # 移动端 UI 渲染
├── generate_test_data.py     # 模拟测试数据生成器
├── requirements.txt          # Python 依赖
│
├── shared/                   # 共享模块
│   ├── __init__.py
│   ├── auth.py               # 鉴权（登录、角色、会话）
│   ├── data_loader.py        # Excel 数据解析、访视排序、受试者工具
│   ├── db.py                 # SQLite 审阅记录 CRUD
│   ├── styles.py             # 全局 CSS 注入
│   └── nav.py                # 顶栏导航组件
│
├── .streamlit/               # Streamlit 配置
│   ├── config.toml           # 主题、布局、服务器配置
│   └── secrets.toml          # 账号密码、AI API Key
│
├── data/                     # 数据目录（运行时）
│   └── CSU-2025-001/
│       └── test_data.xlsx
│
├── tests/                    # 测试套件
│   ├── __init__.py
│   ├── test_data_loader.py   # 数据加载器测试（24 项）
│   ├── test_medical_engine.py# 医学引擎测试（20 项）
│   ├── test_desktop_data.py  # 桌面数据计算测试（14 项）
│   └── test_db.py            # 数据库测试（7 项）
│
└── docs/                     # 文档
    ├── USER_GUIDE.md          # 用户指南
    └── DEV_GUIDE.md           # 开发指南（本文件）
```

---

## 3. 环境搭建

### 3.1 先决条件

- Python ≥ 3.10
- pip（Python 包管理器）
- Git（版本控制）

### 3.2 快速开始

```bash
# 克隆 / 进入项目
cd csu-emed

# 创建虚拟环境（推荐）
python -m venv .venv

# 激活虚拟环境
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 安装测试依赖
pip install pytest

# 生成测试数据
python generate_test_data.py

# 运行测试（65项全部应通过）
python -m pytest tests/ -v

# 启动开发服务器
python -m streamlit run app.py
```

### 3.3 开发模式

在 `shared/auth.py` 中将 `DEV_MODE` 设为 `True` 可跳过登录：

```python
DEV_MODE = True  # 开发模式跳过登录，自动以 admin 身份登录
```

### 3.4 依赖说明

```
streamlit>=1.32.0       # Web 应用框架
pandas>=2.1.0           # 数据处理
numpy>=1.24.0           # 数值计算
plotly>=5.18.0          # 交互式图表
openpyxl>=3.1.0         # Excel 读取（.xlsx）
openai>=1.12.0          # AI 辅助（可选）
xlsxwriter>=3.1.0       # Excel 导出
python-dateutil>=2.8.0  # 日期解析
```

---

## 4. 核心模块详解

### 4.1 `app.py` — 主入口

**职责**：页面配置、路由调度、UI 渲染

```
app.py
├── 页面配置（st.set_page_config）
├── PWA meta 注入
├── 全局初始化（CSS、登录）
├── 数据加载（_init_study_data）
├── 侧边栏渲染（受试者卡片、疗效快照、引擎提示）
├── 路由分发
│   ├── 移动端 → render_mobile()
│   ├── 总览页 → _render_overview()
│   └── 审阅页 → _render_desktop()
├── _render_desktop()
│   ├── 疗效仪表板（KPI 卡片 + UAS7 趋势图）
│   ├── AE/CM/EX 甘特图
│   ├── 全访视矩阵
│   ├── 趋势图
│   └── 审阅判定区
└── _render_overview()
    ├── KPI 统计
    ├── 方格图
    └── 导出功能
```

**关键设计**：

- 使用 `st.session_state` 管理所有状态（当前受试者索引、活跃页面、数据缓存）
- 使用 `@st.cache_data` 缓存数据加载（TTL 3600秒）
- 审阅判定后自动 `st.rerun()` 并推进到下一个受试者

### 4.2 `shared/data_loader.py` — 数据解析层

**职责**：Excel 解析、访视/指标排序、受试者工具函数

**核心常量**：

```python
# 访视排序
STRICT_ORDER = ["筛选期", "基线/随机化", "D15(W2)", ..., "随访 F/U D197(W28)"]

# 指标排序优先级（按类别分组）
_METRIC_GROUP_ORDER = {
    "UAS7": 100,        # 疗效
    "ALT": 500,         # 肝功
    "肌酐": 600,        # 肾功
    ...
}

# 指标→类别映射
CATEGORY_MAP = {"UAS7": "efficacy", "ALT": "liver", ...}
```

**关键函数**：

| 函数                                  | 用途                                               |
| ------------------------------------- | -------------------------------------------------- |
| `load_study_data(file_path)`          | 解析 Excel 所有 Sheet，返回 `Dict[str, DataFrame]` |
| `get_visit_num(visit_name)`           | 返回访视排序序号                                   |
| `get_strict_rank(metric)`             | 返回指标排序序号                                   |
| `get_display_name(visit)`             | 访视长名→短名                                      |
| `get_subject_list(df_ds)`             | 获取已随机化的受试者列表                           |
| `get_subject_dm(df_dm, subj)`         | 获取受试者人口学信息                               |
| `get_subject_dose_group(df_ds, subj)` | 获取受试者剂量组                                   |
| `get_baseline_value(df, subj, ...)`   | 获取基线值                                         |
| `list_studies(data_dir)`              | 列出 data/ 下所有研究                              |
| `get_study_file(study, data_dir)`     | 获取研究的 xlsx 路径                               |

### 4.3 `medical_engine.py` — 规则引擎

**职责**：离线医学规则检测

**数据结构**：

```python
@dataclass
class DataBundle:
    """数据包 — 缓存所有 DataFrame 和预处理索引"""
    df_lb, df_ae, df_cm, df_uas, df_pro, df_ex, df_ds, df_dm, df_vs
    _baseline_cache: Dict    # (subj, item) → baseline_value
    _ref_range: Dict          # item → (lo, hi)

@dataclass
class QueryItem:
    """单条质疑项"""
    test_item: str       # 检查项/量表名
    visit: str           # 涉及访视
    severity: str        # CRITICAL / HIGH / MEDIUM / LOW
    detail: str          # 详细中文说明
    category: str        # efficacy / safety / compliance / data_quality
```

**规则注册表**：

```python
def get_patient_queries(subject_id, bundle) -> List[QueryItem]:
    checkers = [
        _check_uas7_response,          # 规则1
        _check_uas7_pro_consistency,    # 规则2
        _check_scoring_pattern,         # 规则3
        _check_immune_lab,              # 规则4
        _check_liver_injury,            # 规则5
        _check_allergy_injection,       # 规则6
        _check_infection,               # 规则7
        _check_lab_trend,               # 规则8
        _check_rescue_medication,       # 规则9
        _check_dosing_compliance,       # 规则10
    ]
    # 逐条执行 → 去重 → 按 severity 排序
```

**添加新规则**：参见 [11.1 添加新的医学规则](#111-添加新的医学规则)。

### 4.4 `desktop_data.py` — 桌面端计算层

**职责**：从 DataFrame 计算 UI 所需的聚合数据

| 函数                       | 输入                                     | 输出                                                              |
| -------------------------- | ---------------------------------------- | ----------------------------------------------------------------- |
| `build_metric_summaries()` | subject_id, df_lb, df_uas, df_pro, df_vs | `List[Dict]` — 每个指标的摘要（基线、最新、变化、趋势、超标次数） |
| `build_plot_df()`          | metric_name, subject_id, dfs...          | `(DataFrame, ref_lo, ref_hi, color)` — 趋势图数据                 |
| `build_gantt_rows()`       | subject_id, df_ae, df_cm, df_ex          | `List[Dict]` — 甘特图行                                           |
| `build_uas7_trend_data()`  | subject_id, df_uas, df_ae, df_cm         | `Dict` — UAS7 趋势大图数据                                        |

### 4.5 `mobile_ui.py` — 移动端渲染

**职责**：适配手机/平板的简化审阅界面

接收 `ctx: Dict` 上下文（包含 subject_id、summaries、queries、gantt_rows 等），渲染：

1. 渐变色顶部卡片
2. UAS7 大数字速览
3. 可折叠区域（趋势图、实验室、AE、CM、引擎提示）
4. 底部审阅按钮
5. 底部导航

### 4.6 `shared/auth.py` — 鉴权

**实现方式**：基于 `st.session_state` 的简单会话鉴权

```python
_ROLE_MAP = {
    "admin": "admin",
    "md1": "reviewer",
    "md2": "reviewer",
    "dm1": "data_manager",
}
```

密码从 `.streamlit/secrets.toml` 的 `[passwords]` 部分读取。

### 4.7 `shared/db.py` — SQLite 持久化

**表结构**：

```sql
CREATE TABLE review_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id      TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT '待审阅',
    notes           TEXT DEFAULT '',
    reviewer        TEXT DEFAULT '',
    timestamp       DATETIME DEFAULT CURRENT_TIMESTAMP,
    uas7_trend      TEXT DEFAULT '',
    efficacy_comment TEXT DEFAULT '',
    safety_flag     TEXT DEFAULT '正常'
);
```

**设计要点**：

- 使用 **懒初始化**：表在首次连接时按需创建，避免模块导入时副作用
- `_table_ensured` 字典追踪哪些 DB 路径已初始化
- `set_db_dir()` 时清除对应路径的缓存标记
- 每个受试者只保留最新一条记录（`save_review_log` 先删后插）

### 4.8 `shared/styles.py` — 全局 CSS

注入到 Streamlit 的自定义样式，包括：

- 深色渐变侧边栏
- 矩阵表格样式（冻结表头/首列、交替色、hover 效果）
- 单元格色标（`.hl-hi`, `.hl-lo`, `.uas-green` 等）
- KPI 卡片、方格图、玻璃卡片
- 响应式断点（768px 移动端/桌面端切换）

### 4.9 `shared/nav.py` — 导航

- `inject_topbar()` — 粘性顶栏（受试者ID、状态、剂量组、进度）
- `render_nav_buttons()` — 上一个/下一个、页面切换按钮

---

## 5. 数据流与状态管理

### 5.1 数据加载流程

```
用户上传 .xlsx  ──→  保存到 data/<study>/
                         │
                         ▼
load_study_data()  ──→  解析所有 Sheet
                         │
                         ▼  添加 _visit_rank 列并排序
st.session_state["study_data"]  ──→  Dict[str, DataFrame]
                         │
                         ▼
load_data()  ──→  构建 DataBundle + build_index()
                         │
                         ▼  预计算基线缓存 / 参考范围缓存
st.session_state["bundle"]  ──→  DataBundle
```

### 5.2 会话状态键

| Key             | 类型         | 说明                              |
| --------------- | ------------ | --------------------------------- |
| `user`          | `str`        | 当前登录用户名                    |
| `role`          | `str`        | 当前用户角色                      |
| `study_data`    | `Dict`       | 当前研究的所有 Sheet 数据         |
| `bundle`        | `DataBundle` | 医学引擎数据包                    |
| `file_path`     | `str`        | 当前 Excel 文件路径               |
| `subjects`      | `List[str]`  | 受试者代码列表                    |
| `curr_idx`      | `int`        | 当前受试者索引                    |
| `current_study` | `str`        | 当前研究名称                      |
| `active_page`   | `str`        | 活跃页面（`review` / `overview`） |
| `force_mobile`  | `bool`       | 强制移动端模式                    |

### 5.3 缓存策略

- **`@st.cache_data`**：用于 `_load_cached(file_path)`，TTL 3600秒
- **`DataBundle._baseline_cache`**：一次性预计算所有受试者的基线值
- **`DataBundle._ref_range`**：一次性预计算所有指标的参考范围
- **`_table_ensured`**：SQLite 表创建状态追踪

---

## 6. 医学规则引擎

### 6.1 规则设计原则

1. **离线优先**：所有规则纯 Python 实现，不依赖网络
2. **专病适配**：规则针对 CSU II 期试验的临床逻辑定制
3. **容错执行**：每条规则独立 try/catch，单条失败不影响其他
4. **去重排序**：基于 (test_item, visit, detail[:50]) 去重，按 severity 排序

### 6.2 规则详细说明

#### 规则 1：UAS7 应答异常 (`_check_uas7_response`)

| 场景           | 条件                                 | 严重度 |
| -------------- | ------------------------------------ | ------ |
| 安慰剂超级应答 | 安慰剂组 W4 时 UAS7 较基线下降 ≥75%  | HIGH   |
| 活性药无应答   | 活性药组 W12 时 UAS7 较基线变化 <10% | MEDIUM |
| 完全应答后反弹 | UAS7 曾达到 0 后反弹至 >6            | HIGH   |

#### 规则 5：肝损伤检测 (`_check_liver_injury`)

```
ALT/AST > 5×ULN → CRITICAL（需立即停药）
ALT/AST > 3×ULN + TBil > 2×ULN → CRITICAL（Hy's Law）
ALT/AST > 3×ULN（单独）→ HIGH（密切监测）
连续两次 ALT/AST 超出 ULN → MEDIUM（关注趋势）
```

### 6.3 规则执行流程

```python
get_patient_queries(subject_id, bundle)
    │
    ├── _check_uas7_response()      → List[QueryItem]
    ├── _check_uas7_pro_consistency() → List[QueryItem]
    ├── _check_scoring_pattern()     → List[QueryItem]
    ├── _check_immune_lab()          → List[QueryItem]
    ├── _check_liver_injury()        → List[QueryItem]
    ├── _check_allergy_injection()   → List[QueryItem]
    ├── _check_infection()           → List[QueryItem]
    ├── _check_lab_trend()           → List[QueryItem]
    ├── _check_rescue_medication()   → List[QueryItem]
    └── _check_dosing_compliance()   → List[QueryItem]
    │
    ▼
    合并 → 去重 → 按 severity_rank 排序 → 返回
```

---

## 7. 前端样式与组件

### 7.1 CSS 类名参考

| 类名            | 用途         | 效果                        |
| --------------- | ------------ | --------------------------- |
| `.hl-hi`        | 高于参考上限 | 红色半透明背景              |
| `.hl-lo`        | 低于参考下限 | 蓝色半透明背景              |
| `.hl-base`      | 基线访视     | 紫色半透明背景              |
| `.uas-green`    | UAS7 ≤ 6     | 绿色背景                    |
| `.uas-yellow`   | UAS7 ≤ 16    | 黄色背景                    |
| `.uas-red`      | UAS7 > 16    | 红色背景                    |
| `.uct-good`     | UCT ≥ 12     | 绿色背景                    |
| `.uct-bad`      | UCT < 12     | 红色背景                    |
| `.kpi-card`     | KPI 卡片     | 白色圆角卡片 + 阴影         |
| `.compact-card` | 侧边栏卡片   | 半透明暗色卡片              |
| `.glass-card`   | 玻璃卡片     | 模糊背景效果                |
| `.grid-cell`    | 方格图单元   | 32x32 圆角方块 + hover 放大 |
| `.matrix-table` | 矩阵表格     | 冻结表头/首列               |
| `.topbar`       | 固定顶栏     | 粘性定位 + 阴影             |
| `.cell-delta`   | 基线变化值   | 小字体红/蓝色               |

### 7.2 响应式断点

```css
@media (min-width: 768px) {
  .mobile-only {
    display: none;
  }
}
@media (max-width: 767px) {
  .pc-only {
    display: none;
  }
}
```

### 7.3 主题配色

在 `.streamlit/config.toml` 中定义：

| 变量                       | 色值      | 用途                 |
| -------------------------- | --------- | -------------------- |
| `primaryColor`             | `#6366f1` | 主色调（Indigo-500） |
| `backgroundColor`          | `#f8fafc` | 主区域背景           |
| `secondaryBackgroundColor` | `#1e293b` | 侧边栏背景           |
| `textColor`                | `#0f172a` | 主文本色             |

---

## 8. 数据库设计

### 8.1 表结构

```sql
-- 审阅日志表
CREATE TABLE review_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id      TEXT NOT NULL,        -- 受试者代码
    status          TEXT NOT NULL          -- 待审阅/有质疑/无质疑/跳过
                    DEFAULT '待审阅',
    notes           TEXT DEFAULT '',       -- 审阅备注
    reviewer        TEXT DEFAULT '',       -- 审阅者用户名
    timestamp       DATETIME              -- 操作时间
                    DEFAULT CURRENT_TIMESTAMP,
    uas7_trend      TEXT DEFAULT '',       -- 疗效趋势判断
    efficacy_comment TEXT DEFAULT '',      -- 疗效评论
    safety_flag     TEXT DEFAULT '正常'    -- 安全性标记
);
```

### 8.2 CRUD 操作

| 函数                        | 操作             | 说明                           |
| --------------------------- | ---------------- | ------------------------------ |
| `save_review_log()`         | DELETE + INSERT  | 每个受试者只保留最新一条       |
| `load_review_log(subj)`     | SELECT...LIMIT 1 | 获取单个受试者的最新记录       |
| `get_all_review_progress()` | SELECT \*        | 获取所有记录，支持按审阅者筛选 |
| `get_review_stats()`        | 聚合 COUNT       | 统计各状态的受试者数           |
| `get_review_status(subj)`   | 封装 load        | 简化获取状态字符串             |

### 8.3 连接管理

```python
def _get_conn():
    conn = sqlite3.connect(_db_path(), timeout=10)
    conn.row_factory = sqlite3.Row       # 返回 dict-like Row
    _lazy_ensure_table(conn)              # 懒初始化表
    return conn
```

> ⚠️ 每次操作后调用 `conn.close()`，避免 Windows 文件锁问题。

---

## 9. 测试

### 9.1 测试概览

| 测试文件                 | 测试数量 | 覆盖模块                                   |
| ------------------------ | -------- | ------------------------------------------ |
| `test_data_loader.py`    | 24       | 访视排序、指标排序、Sheet 解析、受试者工具 |
| `test_medical_engine.py` | 20       | 所有 10 条规则、集成测试                   |
| `test_desktop_data.py`   | 14       | 指标摘要、趋势图数据、甘特图、UAS7 趋势    |
| `test_db.py`             | 7        | 审阅记录 CRUD、统计、筛选                  |
| **合计**                 | **65**   |                                            |

### 9.2 运行测试

```bash
# 运行全部测试
python -m pytest tests/ -v

# 运行单个文件
python -m pytest tests/test_medical_engine.py -v

# 运行指定测试
python -m pytest tests/test_medical_engine.py::TestSafetyRules::test_hys_law -v

# 带覆盖率（需安装 pytest-cov）
pip install pytest-cov
python -m pytest tests/ --cov=. --cov-report=term-missing
```

### 9.3 测试数据

测试依赖 `generate_test_data.py` 生成的模拟数据：

- 80 例受试者（4 个中心 × 4 个剂量组 × 5 人/组）
- 包含特殊场景受试者：
  - `C01-001`, `C02-021`：安慰剂超级应答者
  - `C04-061`：高剂量无应答者
  - `C03-041`：中剂量反弹者
  - `C01-002`, `C02-022`：嗜酸性粒细胞升高
  - `C03-043`：ALT > 3×ULN
  - `C04-064`：Hy's Law 触发
  - 随机受试者：注射部位反应、急救用药、漏给药等

### 9.4 编写新测试

测试文件模板：

```python
"""tests/test_new_feature.py"""
import os, sys, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from shared.data_loader import load_study_data

TEST_FILE = os.path.join(os.path.dirname(__file__),
                         "..", "data", "CSU-2025-001", "test_data.xlsx")

@pytest.fixture(scope="module")
def study_data():
    return load_study_data(TEST_FILE)

class TestNewFeature:
    def test_something(self, study_data):
        assert study_data.get("DM") is not None
```

---

## 10. 配置管理

### 10.1 `.streamlit/config.toml`

```toml
[server]
headless = true          # 不自动打开浏览器
runOnSave = false        # 不在文件保存时重新运行

[browser]
gatherUsageStats = false # 关闭统计

[theme]
primaryColor = "#6366f1"
backgroundColor = "#f8fafc"
secondaryBackgroundColor = "#1e293b"
textColor = "#0f172a"

[client]
showSidebarNavigation = false   # 隐藏自动生成的侧边栏导航
toolbarMode = "minimal"         # 最小化工具栏

[runner]
magicEnabled = false            # 关闭 Streamlit magic（自动 st.write）
```

### 10.2 `.streamlit/secrets.toml`

```toml
[passwords]
admin = "admin123"
md1 = "md1pass"
md2 = "md2pass"
dm1 = "dm1pass"

[roles]
admin = "admin"
md1 = "reviewer"
md2 = "reviewer"
dm1 = "data_manager"

[ai]
api_key = "sk-your-api-key-here"
base_url = "https://api.siliconflow.cn/v1"
model = "deepseek-ai/DeepSeek-V2.5"
```

> ⚠️ **安全提示**：`secrets.toml` 不应提交到版本控制。在 `.gitignore` 中添加：
>
> ```
> .streamlit/secrets.toml
> ```

---

## 11. 扩展指南

### 11.1 添加新的医学规则

1. 在 `medical_engine.py` 中定义新的检查函数：

```python
def _check_new_rule(subj: str, bundle: DataBundle) -> List[QueryItem]:
    """规则 N: 你的规则描述"""
    queries: List[QueryItem] = []
    # 获取受试者数据
    lb = _get_subj_data(bundle.df_lb, subj)
    if lb.empty:
        return queries

    # 规则逻辑
    for _, row in lb.iterrows():
        item = row.get("检查项", "")
        val = _safe_float(row.get("结果"))
        if val is not None and val > some_threshold:
            queries.append(QueryItem(
                test_item=item,
                visit=row.get("访视名称", ""),
                severity="HIGH",
                detail=f"中文描述: {item} = {val}，超过阈值 {some_threshold}",
                category="safety"
            ))
    return queries
```

2. 注册到 `get_patient_queries()` 的 `checkers` 列表：

```python
checkers = [
    # ... 现有规则 ...
    _check_new_rule,       # 新增
]
```

3. 添加对应测试：

```python
# tests/test_medical_engine.py
def test_new_rule(self):
    queries = get_patient_queries("SPECIFIC-SUBJECT", self.bundle)
    matching = [q for q in queries if q.test_item == "Your Item"]
    assert len(matching) > 0
```

### 11.2 添加新的 Excel Sheet

1. 在 `data_loader.py` 的 `load_study_data()` 中添加新 Sheet：

```python
data = {
    # ... 现有 Sheet ...
    "NEW_SHEET": _safe_read(xls, "NEW_SHEET"),
}
```

2. 在 `medical_engine.py` 的 `DataBundle` 中添加字段：

```python
@dataclass
class DataBundle:
    # ... 现有字段 ...
    df_new: Optional[pd.DataFrame] = None
```

3. 在 `load_data()` 中赋值：

```python
bundle = DataBundle(
    # ... 现有赋值 ...
    df_new=data.get("NEW_SHEET"),
)
```

### 11.3 添加新的可视化

1. 在 `desktop_data.py` 中添加数据计算函数
2. 在 `app.py` 的 `_render_desktop()` 中调用并渲染

```python
# desktop_data.py
def build_new_chart_data(subject_id, df_new):
    """计算新图表数据"""
    # ... 返回适合 Plotly 的数据结构 ...

# app.py (_render_desktop 中)
st.markdown("### 📊 新图表")
chart_data = build_new_chart_data(subject_id, data.get("NEW_SHEET"))
if chart_data:
    fig = go.Figure(...)
    st.plotly_chart(fig, use_container_width=True)
```

### 11.4 添加新的用户角色

1. 在 `.streamlit/secrets.toml` 中添加用户：

```toml
[passwords]
new_user = "password123"

[roles]
new_user = "new_role"
```

2. 在 `shared/auth.py` 中注册角色映射：

```python
_ROLE_MAP = {
    # ... 现有角色 ...
    "new_user": "new_role",
}
```

3. 在 `app.py` 中根据角色控制功能访问：

```python
if current_role() in ("admin", "reviewer"):
    # 显示审阅按钮
```

### 11.5 国际化（i18n）

当前所有 UI 文本硬编码为中文。如需多语言支持：

1. 创建 `shared/i18n.py`，定义语言包字典
2. 用 `st.session_state["lang"]` 管理当前语言
3. 替换硬编码字符串为 `t("key")` 函数调用

---

## 12. 部署

### 12.1 本地开发

```bash
python -m streamlit run app.py --server.port 8501
```

### 12.2 局域网内共享

```bash
python -m streamlit run app.py \
    --server.port 8501 \
    --server.address 0.0.0.0 \
    --server.headless true
```

其他设备通过 `http://<服务器IP>:8501` 访问。

### 12.3 Docker 部署

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8501
HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health
ENTRYPOINT ["python", "-m", "streamlit", "run", "app.py", \
            "--server.port=8501", "--server.address=0.0.0.0"]
```

```bash
docker build -t csu-emed .
docker run -d -p 8501:8501 -v ./data:/app/data csu-emed
```

### 12.4 Streamlit Cloud

1. 将代码推送到 GitHub 仓库
2. 在 [share.streamlit.io](https://share.streamlit.io) 创建应用
3. 在 Streamlit Cloud 设置中添加 Secrets（对应 `secrets.toml` 内容）

### 12.5 生产环境注意事项

| 事项         | 建议                                                   |
| ------------ | ------------------------------------------------------ |
| **密码管理** | 使用强密码，不提交 `secrets.toml` 到 Git               |
| **数据备份** | 定期备份 `data/` 目录和 `review_log.db`                |
| **HTTPS**    | 使用反向代理（Nginx/Caddy）配置 HTTPS                  |
| **认证**     | 生产环境考虑接入 LDAP/SSO                              |
| **并发**     | SQLite 不适合高并发，如需多用户同时写入考虑 PostgreSQL |
| **日志**     | 配置 Streamlit 日志级别和输出                          |

---

## 13. 编码规范

### 13.1 通用规范

- **语言**：Python 3.10+，type hints 覆盖所有公共函数
- **注释**：模块头部使用中文 docstring 说明功能
- **命名**：
  - 文件名：`snake_case.py`
  - 类名：`PascalCase`（如 `DataBundle`, `QueryItem`）
  - 函数/变量：`snake_case`
  - 私有函数：`_leading_underscore`
  - 常量：`UPPER_SNAKE_CASE`

### 13.2 Streamlit 规范

- 所有 `st.session_state` 操作使用 `.get()` 并提供默认值
- `st.rerun()` 仅在状态变更后调用
- 长计算使用 `@st.cache_data` 缓存
- HTML 注入使用 `st.markdown(..., unsafe_allow_html=True)`

### 13.3 数据处理规范

- 所有数值转换使用 `_safe_float()`，避免 ValueError
- DataFrame 操作前检查 `is None` 和 `empty`
- 访视排序统一使用 `get_visit_num()`
- 指标排序统一使用 `get_strict_rank()`

### 13.4 Git 忽略项

```gitignore
# Streamlit
.streamlit/secrets.toml

# Python
__pycache__/
*.pyc
.venv/

# Data (optional — depends on policy)
data/
review_log.db

# IDE
.vscode/
.idea/

# pytest
.pytest_cache/
```

---

## 14. 故障排除

### 14.1 常见开发问题

| 问题                              | 原因                           | 解决方案                           |
| --------------------------------- | ------------------------------ | ---------------------------------- |
| `ModuleNotFoundError: streamlit`  | 依赖未安装                     | `pip install -r requirements.txt`  |
| `OperationalError: no such table` | DB 路径切换后未创建表          | 确认使用了 `_lazy_ensure_table`    |
| `PermissionError` on Windows      | SQLite 文件锁                  | 确认所有连接都已 `close()`         |
| 矩阵表格列名不对齐                | 访视名称不在 `STRICT_ORDER` 中 | 检查 Excel 数据中的访视名称拼写    |
| 引擎提示为空                      | 测试数据中该受试者无异常       | 尝试 C01-002、C03-043 等特殊受试者 |
| `st.rerun()` 无限循环             | 状态变更逻辑错误               | 检查 rerun 前的条件判断            |

### 14.2 测试失败排查

```bash
# 查看详细错误
python -m pytest tests/test_db.py -v --tb=long

# 只运行失败的测试
python -m pytest tests/ --lf

# 打印调试信息
python -m pytest tests/ -v -s
```

### 14.3 性能优化

| 瓶颈         | 优化手段                                          |
| ------------ | ------------------------------------------------- |
| Excel 加载慢 | `@st.cache_data` 已缓存，首次加载后不再重复       |
| 规则引擎慢   | `build_index()` 预计算基线/参考范围，避免重复扫描 |
| 矩阵渲染慢   | HTML 字符串拼接一次性注入，避免多次 `st.markdown` |
| 图表渲染慢   | Plotly 图表使用 `use_container_width=True` 自适应 |

---

> 📧 如有问题或建议，请联系平台管理员。
