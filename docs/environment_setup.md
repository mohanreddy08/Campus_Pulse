# Python Environment and Dependency Setup (Windows)

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 3 – Python Environment and Dependency Setup  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Python Version Check & Recommendation

### 1.1 Recommended Version
- **Recommended for new setups:** **Python 3.11 or 3.12** (widest pre-built wheel compatibility across data engineering libraries and long-term ecosystem stability).

### 1.2 Verified Local Machine Status
Inspection on this Windows workstation returned:

| Check | Result |
|---|---|
| Global `python` | `C:\Users\mohan\AppData\Local\Programs\Python\Python313\python.exe` (`Python 3.13.12`) |
| `py -0p` | `-V:3.13 *` (Python 3.11 / 3.12 are not installed on this machine) |
| Existing `venv` | `Python 3.13.12` (all required packages already installed & verified) |
| Secondary `PATH` entry | `C:\Users\mohan\AppData\Local\Microsoft\WindowsApps\python.exe` (Windows Store alias) |

> **Important:** The pre-existing `venv` running `Python 3.13.12` passed every package import, `pip check`, and SQLite connectivity test with zero errors. It was **preserved** rather than recreated unnecessarily. On a brand-new Windows machine, prefer installing Python `3.11` or `3.12` (checking **"Add python.exe to PATH"** during setup).

---

## 2. Virtual Environment Setup (Windows PowerShell)

All commands below assume the terminal is opened at the project root (`D:\Campus_Pulse`).

### 2.1 Check Python Installation
```powershell
python --version
py -0p
```

### 2.2 Create the Virtual Environment (`venv`)
Skip this step if `venv/` already exists and works. On a fresh setup:
```powershell
# Using Python 3.12 (recommended if installed)
py -3.12 -m venv venv

# Or using Python 3.11
py -3.11 -m venv venv

# Or using the default installed Python
python -m venv venv
```

### 2.3 Activate the Virtual Environment
```powershell
.\venv\Scripts\Activate.ps1
```
When active, the PowerShell prompt is prefixed with `(venv)`.

To deactivate later:
```powershell
deactivate
```

### 2.4 Upgrade `pip` & Install Dependencies
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

To install only the core direct packages on a clean environment (if building `requirements.txt` from scratch):
```powershell
pip install pandas numpy matplotlib pytest openpyxl reportlab
```

---

## 3. Dependency List

### 3.1 Required Third-Party Libraries (`requirements.txt`)

| Library | Installed Version | Role in Campus Pulse |
|---|---|---|
| `pandas` | `3.1.2` | Tabular ingestion, cleaning, deduplication, transformations, aggregations |
| `numpy` | `2.6.0` | Numerical operations, percentiles (e.g., P90 wait time), vectorized guards |
| `matplotlib` | `3.11.2` | Static PNG chart rendering (`Agg` backend) to `output/charts/` |
| `pytest` | `9.2.0` | Automated unit, DQ, grain-safety, and SQLite integration testing |
| `openpyxl` | `3.1.5` | Optional formatted Excel workbook exports |
| `reportlab` | `5.2.0` | Optional printable PDF report generation |

> **About other entries in [requirements.txt](file:///D:/Campus_Pulse/requirements.txt):** All remaining 15 pinned packages (`contourpy`, `cycler`, `et_xmlfile`, `fonttools`, `iniconfig`, `kiwisolver`, `packaging`, `pillow`, `pluggy`, `Pygments`, `pyparsing`, `python-dateutil`, `tzdata`, `colorama`, `charset-normalizer`) are **automatic transitive dependencies** of the six packages above. No unnecessary third-party libraries are installed (`pip list --not-required` confirms only the direct top-level tools).

### 3.2 Python Built-In Standard Library Modules (No Install Needed)

| Module | Intended Usage in Campus Pulse |
|---|---|
| `sqlite3` | Local relational warehouse, parameterized SQL, FK/CHECK constraints (`SQLite 3.50.4`) |
| `csv` | Low-level/raw CSV inspection and safe fallback reading/writing |
| `json` | Reading `menu.json` and serializing rejected row payloads (`raw_payload`) |
| `datetime` | ISO date/time parsing, timestamps, and `run_id` generation |
| `pathlib` | Cross-platform, relative project path handling (`src/config.py`) |
| `logging` | Structured console and file logging to `output/logs/` |
| `re` | Format/pattern validation checks (IDs, date/time strings) |
| `unittest` | Optional compatibility helpers alongside `pytest` (`unittest.mock`) |

---

## 4. VS Code Configuration

Workspace settings were created in `.vscode/settings.json` using **workspace-relative** variables (no hardcoded machine/user paths):

```json
{
    "python.defaultInterpreterPath": "${workspaceFolder}\\venv\\Scripts\\python.exe",
    "python.terminal.activateEnvironment": true,
    "python.terminal.activateEnvInCurrentTerminal": true,
    "python.analysis.autoImportCompletions": true,
    "python.testing.pytestEnabled": true,
    "python.testing.unittestEnabled": false,
    "python.testing.pytestArgs": [
        "tests"
    ],
    "files.encoding": "utf8",
    "files.eol": "\n",
    "editor.rulers": [
        100
    ],
    "files.exclude": {
        "**/__pycache__": true,
        "**/.pytest_cache": true
    }
}
```

### Selecting the Interpreter Manually in VS Code
1. Press `Ctrl+Shift+P`.
2. Run **Python: Select Interpreter**.
3. Choose `./venv/Scripts/python.exe`.

> **Note:** `.vscode/` is listed in [.gitignore](file:///D:/Campus_Pulse/.gitignore) so personal editor preferences stay local.

---

## 5. Centralized Path Configuration (`pathlib`)

To avoid hardcoded drive letters or user-specific paths across modules, [src/config.py](file:///D:/Campus_Pulse/src/config.py) resolves `PROJECT_ROOT` dynamically:

```python
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
```

All pipeline modules import path constants from `src.config` (`RAW_DATA_DIR`, `PROCESSED_DATA_DIR`, `REJECTED_DATA_DIR`, `DATABASE_PATH`, `CHARTS_DIR`, `REPORTS_DIR`, `LOGS_DIR`, etc.) rather than building absolute strings.

---

## 6. Verification Commands & Expected Outputs

### 6.1 Check Dependency Consistency (`pip check`)
```powershell
.\venv\Scripts\python.exe -m pip check
```
Expected output:
```text
No broken requirements found.
```

### 6.2 Verify Package Imports, Built-In Modules, SQLite & `src.config`
```powershell
$env:PYTHONDONTWRITEBYTECODE="1"
.\venv\Scripts\python.exe -c "
import sys, pathlib
sys.path.insert(0, str(pathlib.Path.cwd()))
import pandas, numpy, matplotlib, pytest, openpyxl, reportlab
for m in (pandas, numpy, matplotlib, pytest, openpyxl, reportlab):
    print(f'{m.__name__}: {m.__version__}')
import sqlite3, csv, json, datetime, logging, re, unittest
print('stdlib: OK | SQLite:', sqlite3.sqlite_version)
conn = sqlite3.connect(':memory:')
conn.execute('PRAGMA foreign_keys = ON;')
fk = conn.execute('PRAGMA foreign_keys;').fetchone()[0]
conn.execute('CREATE TABLE health_check (id INTEGER PRIMARY KEY, label TEXT NOT NULL);')
conn.execute('INSERT INTO health_check VALUES (?, ?);', (1, 'campus_pulse_ok'))
print(f'PRAGMA foreign_keys={fk}, row={conn.execute(\"SELECT * FROM health_check\").fetchone()}')
conn.close()
from src import config
print('PROJECT_ROOT:', config.PROJECT_ROOT)
print('RAW_DATA_DIR exists:', config.RAW_DATA_DIR.exists())
"
```

Verified terminal output from this workstation:
```text
pandas: 3.1.2
numpy: 2.6.0
matplotlib: 3.11.2
pytest: 9.2.0
openpyxl: 3.1.5
reportlab: 5.2.0
stdlib: OK | SQLite: 3.50.4
PRAGMA foreign_keys=1, row=(1, 'campus_pulse_ok')
PROJECT_ROOT: D:\Campus_Pulse
RAW_DATA_DIR exists: True
```

> **Note:** SQLite verification uses an **in-memory** database (`:memory:`) so no dataset processing or persistent `.db` file creation occurs during Phase 3.

---

## 7. Troubleshooting Common Windows Issues

| Issue / Error Message | Cause | Fix (PowerShell) |
|---|---|---|
| `Activate.ps1 cannot be loaded because running scripts is disabled on this system` | PowerShell execution policy blocks unsigned local scripts. | Run once for the current user: `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` (or temporarily per session: `Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process`), then re-run `.\venv\Scripts\Activate.ps1`. |
| `Python was not found; run without arguments to install from the Microsoft Store` | `WindowsApps\python.exe` stub precedes real Python in `PATH`. | Use `py -3.12` / `py -3.13` directly, or turn off **App execution aliases** for `python.exe`/`python3.exe` in Windows Settings → Apps → Advanced app settings. |
| `pip : The term 'pip' is not recognized` | `venv` is not activated or Python `Scripts\` is missing from `PATH`. | Activate `venv` first, or invoke `.\venv\Scripts\python.exe -m pip install -r requirements.txt`. |
| VS Code shows `Import "pandas" could not be resolved` | VS Code is pointing to global Python instead of `venv`. | Press `Ctrl+Shift+P` → **Python: Select Interpreter** → select `./venv/Scripts/python.exe`, then reload terminal. |
| `ModuleNotFoundError: No module named 'src'` | Running a script inside `src/` or `scripts/` directly without project root on `sys.path`. | Run from project root using `python -m src.main` or `pytest`, or configure `sys.path` inside CLI wrappers (`scripts/run_pipeline.py`). |
| `SQLite` foreign key violation does not trigger | SQLite disables foreign-key checks per connection by default. | Always execute `conn.execute("PRAGMA foreign_keys = ON;")` inside the shared connection helper in `src/database.py`. |
| Matplotlib GUI/Tk error (`TclError` or hanging window) | Default interactive backend unavailable in headless/batch runs. | Use `matplotlib.use("Agg")` before importing `pyplot` when saving PNG files in `src/visuals.py`. |
| Spaces in project path cause command failure | Unquoted paths with spaces in PowerShell/CMD. | Always wrap paths in double quotes (e.g., `"D:\Campus_Pulse\venv\Scripts\python.exe"`). |
| Slow or failing wheel build for `numpy`/`pandas` on older/newer Python | Installing a brand-new Python version before wheels are published. | Use **Python 3.11 or 3.12** where pre-built Windows binary wheels are widely available. |

---

## 8. Related Documents

- [folder_structure.md](file:///D:/Campus_Pulse/docs/folder_structure.md) — Canonical project directory layout and module responsibilities.
- [project_requirements.md](file:///D:/Campus_Pulse/docs/project_requirements.md) — Non-functional portability requirements and DQ rules.
- [requirements.txt](file:///D:/Campus_Pulse/requirements.txt) — Pinned Python package versions.
