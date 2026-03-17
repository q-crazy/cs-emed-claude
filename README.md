# 🧬 CSU-eMed

**慢性自发性荨麻疹（CSU）II 期临床试验数据医学审阅平台**

A medical data review platform for Chronic Spontaneous Urticaria (CSU) Phase II clinical trials, built with Streamlit, Plotly, and Python.

---

## ✨ Features

- **Efficacy Dashboard** — UAS7, UCT, DLQI KPI cards with trend visualization
- **Full Visit Matrix** — Color-coded lab/efficacy matrix across all visits
- **AE/CM/EX Timeline** — Gantt chart for adverse events, medications, and dosing
- **Medical Rule Engine** — 10 offline rules detecting efficacy anomalies, safety signals, and compliance issues
- **One-click Review** — Query / No-query / Skip workflow with automatic progress tracking
- **Review Overview** — Grid chart by dose group, statistics, Excel export
- **Mobile Support** — PWA-ready responsive UI for iPad/phone review
- **Multi-study** — Support for multiple study datasets

## 🚀 Quick Start

```bash
# Clone
git clone https://github.com/<your-username>/cs-emed-claude.git
cd cs-emed-claude

# Install dependencies
pip install -r requirements.txt

# Set up secrets
cp .streamlit/secrets.toml.example .streamlit/secrets.toml

# Generate test data (80 subjects, 4 centers, 4 dose groups)
python generate_test_data.py

# Run
python -m streamlit run app.py
```

Open `http://localhost:8501` and log in with `admin` / `admin123`.

## 📁 Project Structure

```
├── app.py                    # Main entry & routing
├── medical_engine.py         # Medical rule engine (10 rules)
├── desktop_data.py           # Desktop data computation layer
├── mobile_ui.py              # Mobile UI rendering
├── generate_test_data.py     # Simulated test data generator
├── requirements.txt
├── shared/
│   ├── auth.py               # Authentication
│   ├── data_loader.py        # Excel parsing & visit ordering
│   ├── db.py                 # SQLite review log
│   ├── styles.py             # Global CSS
│   └── nav.py                # Top navigation bar
├── .streamlit/
│   ├── config.toml           # Theme & layout
│   └── secrets.toml.example  # Credentials template
├── tests/                    # 65 tests
│   ├── test_data_loader.py   # 24 tests
│   ├── test_medical_engine.py# 20 tests
│   ├── test_desktop_data.py  # 14 tests
│   └── test_db.py            # 7 tests
└── docs/
    ├── USER_GUIDE.md          # User guide (Chinese)
    └── DEV_GUIDE.md           # Developer guide (Chinese)
```

## 🧪 Testing

```bash
pip install pytest
python -m pytest tests/ -v
```

All 65 tests should pass.

## 📖 Documentation

- [User Guide](docs/USER_GUIDE.md) — For medical monitors and data managers
- [Developer Guide](docs/DEV_GUIDE.md) — For developers and maintainers

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Streamlit + Plotly |
| Data | Pandas + NumPy |
| Rule Engine | Pure Python (offline) |
| Storage | SQLite |
| AI (optional) | OpenAI-compatible API |

## 📄 License

MIT
