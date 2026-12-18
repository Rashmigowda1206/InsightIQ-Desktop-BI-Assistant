# InsightIQ — AI-Powered Business Intelligence Assistant

**Tagline:** *Turn Your Data Into Intelligent Decisions.*

### [Launch InsightIQ Live Web App ->](https://insightiq-bi-assistant.vercel.app)

[![Open Live App](https://img.shields.io/badge/Launch%20Live%20App-InsightIQ%20Web-8B5CF6?style=for-the-badge&logo=vercel&logoColor=white)](https://insightiq-bi-assistant.vercel.app)

InsightIQ is an AI-powered Business Intelligence application built with **Tauri 2 (Rust)**, **React + TypeScript + Tailwind CSS + Apache ECharts**, and a **Python FastAPI + DuckDB + Scikit-learn** analytical engine. It runs both as a **live web application** (`https://insightiq-bi-assistant.vercel.app`) and as a **standalone Windows desktop application** (`InsightIQ.exe` + NSIS installer) with an auto-managed local sidecar.

---

## Screenshots

| Business Overview KPIs | Ask InsightIQ (NL-to-SQL + Chart) |
|---|---|
| ![Business Overview](screenshots/02-overview.png) | ![AI Assistant](screenshots/03-ai-assistant.png) |

| Analytics Studio | ML Time-Series Forecasting |
|---|---|
| ![Analytics Studio](screenshots/04-analytics-studio.png) | ![Forecasting](screenshots/05-forecasting.png) |

| AI Insights & Anomaly Alerts | Welcome & Local Workspace |
|---|---|
| ![AI Insights](screenshots/06-ai-insights.png) | ![Welcome](screenshots/01-welcome.png) |

---

## Architecture Overview

| Layer | Technology | Role |
|---|---|---|
| **Desktop Shell** | Tauri 2 + Rust (`src-tauri`) | Custom frameless window controls, native Windows file/save dialogs, desktop notifications, sidecar lifecycle management, NSIS Windows Installer |
| **Frontend UI** | React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide, Apache ECharts, local Inter/Manrope fonts | 13-module dark SaaS BI workspace (`Overview`, `AI Assistant`, `Data Management`, `Analytics Studio`, `Sales`, `Customers`, `Products`, `Forecasting`, `AI Insights`, `Recommendations`, `Reports`, `Database Connections`, `Settings`) |
| **Analytical Backend** | Python FastAPI + Pydantic + SQLAlchemy (`backend`) | Local REST API bound to `127.0.0.1`, auto-launched on startup and cleanly terminated on exit |
| **Local OLAP Store** | Embedded DuckDB + ZSTD Parquet | Zero-config ingestion of `.csv`, `.xlsx`, `.xls`, and `.parquet` files with automated column detection, profiling, quality scoring, and sandboxed read-only SQL execution |
| **Optional Enterprise Connectors** | PostgreSQL, ClickHouse, Qdrant, Redis | Configurable via `Database Connections` with Fernet-encrypted credentials and remote SQL table ingestion |
| **AI & ML** | Google Gemini / OpenAI / Ollama / Local SQL Engine + Scikit-learn & SciPy | Schema-aware Text-to-SQL, statistical anomaly alerts (`IsolationForest`), and 7/30/90-day forecasts with 95% prediction intervals |
| **Reporting** | ReportLab & OpenPyXL | Executive PDF reports (with embedded vector charts), multi-sheet Excel workbooks (with native charts), and CSV exports |

---

## Security & Privacy Highlights

- **Read-Only SQL Sandbox (`backend/app/core/security.py` & `duckdb_engine.py`)**: All natural-language and user queries are strictly validated (`SELECT`/`WITH` only, no multi-statement `;`, no DDL/DML, no `read_csv`/`read_parquet`/`glob` file-access functions), restricted to the active user's authorized dataset table, and executed inside an isolated `:memory:` DuckDB session with `enable_external_access = false`, `lock_configuration = true`, and an enforced 10-second interrupt timeout.
- **Credential & Password Protection**: User passwords are hashed with `bcrypt` (`12` rounds). Database passwords and LLM API keys are encrypted on disk with `Fernet` (`AES-128-CBC + HMAC-SHA256`) and never returned in plaintext to the frontend.
- **Data Preservation**: All user datasets, Parquet caches, metadata (`insightiq_meta.db`), and generated reports live in `%LOCALAPPDATA%\InsightIQ` (or `AppData\Local\com.insightiq.desktop`), preserving data cleanly across application upgrades.

---

## Development Setup

### 1. Backend
```powershell
cd backend
.venv\Scripts\python.exe main.py --host 127.0.0.1 --port 8765
```

Run automated backend test suite:
```powershell
cd backend
.venv\Scripts\python.exe tests\test_backend.py
```

### 2. Frontend & Tauri Desktop Dev
```powershell
npm install
npm run tauri dev
```

### 3. Build Standalone Sidecar & Windows Installer (`.exe`)
```powershell
.\scripts\build_all.ps1
```
Outputs:
- Standalone executable: `src-tauri\target\x86_64-pc-windows-gnu\release\insightiq.exe`
- Windows Setup Installer: `src-tauri\target\x86_64-pc-windows-gnu\release\bundle\nsis\InsightIQ_1.0.0_x64-setup.exe`

---

## Installation & Uninstallation (Windows 10 / 11)

1. **Install**: Run `InsightIQ_1.0.0_x64-setup.exe`. The NSIS installer registers Start Menu and Desktop shortcuts without requiring external Python or Node.js runtimes.
2. **Launch**: Open **InsightIQ** from the Start Menu or Desktop shortcut. The embedded backend sidecar starts automatically in the background.
3. **Update**: Re-run a newer installer over an existing installation; user datasets and reports in `%LOCALAPPDATA%` remain intact.
4. **Uninstall**: Open **Windows Settings -> Apps -> Installed Apps -> InsightIQ -> Uninstall** (or run `uninstall.exe` from the install folder).

---

## Optional External Databases

InsightIQ runs immediately in **Local Mode** using embedded DuckDB and local Qdrant storage. If you wish to connect external databases:
- **PostgreSQL**: Start PostgreSQL on port `5432` and add credentials in **Database Connections -> Add Connection**.
- **ClickHouse**: Enable HTTP interface on port `8123` and connect via **Database Connections**.
- **Qdrant Server**: Run Qdrant on port `6333` (or keep `embedded` mode).
- **Redis**: Run Redis on port `6379` for optional caching.
