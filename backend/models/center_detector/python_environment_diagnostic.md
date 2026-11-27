# Cyclone SHAKTI — Python Interpreter Regression Diagnostic Report

**Diagnostic Date:** September 25, 2026  
**Status:** Inspection Only (Zero Code or Configuration Modifications Applied)  
**System:** Antigravity IDE / Python Language Server / SHAKTI Backend  

---

## 1. Summary Comparison Table

| Property | Terminal / Runtime | Antigravity IDE / Language Server | Status |
|---|---|---|:---:|
| **Selected Path** | `C:\Users\HP\AppData\Local\Programs\Python\Python314\python.exe` | `C:\Users\HP\anaconda3\python.exe` (Fallback on Reload) | ⚠️ **MISMATCH** |
| **Python Version** | `3.14.2 (64-bit)` | `3.14.6 (Anaconda)` | ⚠️ **MISMATCH** |
| **`pydantic-settings`** | Installed (`v2.15.0`) | Installed | ✅ OK |
| **`redis`** | Installed (`v8.1.0`) | **NOT INSTALLED** (`ModuleNotFoundError`) | ❌ Fails under Anaconda |
| **`openai`** | Installed (`v3.9.0`) | **NOT INSTALLED** (`ModuleNotFoundError`) | ❌ Fails under Anaconda |
| **`torch` / `torchvision`** | Installed (`v2.14.0+cpu`) | Not used for live runtime | ✅ OK under Python314 |
| **`fastapi`** | Installed (`v0.141.1`) | Installed | ✅ OK |
| **`pip check`** | `No broken requirements found.` | N/A | ✅ Clean |
| **`compileall`** | **PASSED** (Exit Code 0) | N/A | ✅ Clean |

---

## 2. Workspace Python Settings Audit

Inspected `.vscode/settings.json`:
```json
{
    "git.ignoreLimitWarning": true,
    "python.defaultInterpreterPath": "C:\\Users\\HP\\AppData\\Local\\Programs\\Python\\Python314\\python.exe"
}
```

### Missing Settings Identified:
1. **`python.analysis.extraPaths`:** Not configured. The monorepo has an `app/` folder at workspace root (Next.js frontend) and `backend/app/` for the FastAPI backend. Without `"python.analysis.extraPaths": ["backend"]`, Pylance/Pyright attempts to resolve `from app.core.database import ...` against the frontend `app/` directory.
2. **`python.analysis.pythonPath`:** Not configured. Pyright in some VS Code / IDE reload cycles does not inherit `python.defaultInterpreterPath` unless explicitly declared under `python.analysis.pythonPath` or `pyrightconfig.json`.

---

## 3. Environment Directories & `pyvenv.cfg` Status

| Directory Path | Exists? | `pyvenv.cfg` Target | Status |
|---|:---:|---|---|
| `backend\venv` | ❌ No | N/A | Cleanly backed up |
| `backend\venv_broken_backup` | ✅ Yes | `home = C:\Python314`<br>`command = C:\Python314\python.exe -m venv C:\Users\pdhar\Videos\...` | Preserved backup (broken foreign user `pdhar` path) |
| `venv` | ❌ No | N/A | Cleanly backed up |
| `venv_broken_backup` | ✅ Yes | `home = C:\Python314`<br>`command = C:\Python314\python.exe -m venv C:\Users\pdhar\Downloads\...` | Preserved backup (broken foreign user `pdhar` path) |

*Both broken virtual environments remain safely quarantined in their `_backup` locations. Neither is active or deleted.*

---

## 4. Exact Current Errors & Root Cause Analysis

### Error Classification:
**Primary:** `A. IDE interpreter selection regression`  
**Secondary:** `E. Pylance/Pyright indexing problem (missing extraPaths for monorepo)`

### Root Cause Details:
1. **Interpreter Fallback on IDE Reload:**
   Because the workspace storage for the current directory (`...Cyclone.ai SIH Project-20260923T100149Z-1-001...`) does not have a hard-pinned language server binding, the IDE's Pyright/Pylance engine auto-discovers global interpreters and binds to Anaconda (`C:\Users\HP\anaconda3\python.exe`). Anaconda does not contain `redis` and `openai`, producing recurring `reportMissingImports` warnings for those third-party packages.
2. **Monorepo Directory Collision (`app/` vs `backend/app/`):**
   Internal project imports (such as `from app.core.database import ...` or `from app.schemas.ml import ...`) fail resolution in the IDE when `backend` is not added to Pyright's search path (`extraPaths`), because Pyright defaults to resolving `app.*` inside the root Next.js `app/` directory.

---

## 5. Safest Corrective Action (For Subsequent Phase — Not Yet Applied)

When authorized, the minimal non-code configuration fix consists of updating `.vscode/settings.json` and adding a lightweight `pyrightconfig.json`:

```json
// .vscode/settings.json
{
    "git.ignoreLimitWarning": true,
    "python.defaultInterpreterPath": "C:\\Users\\HP\\AppData\\Local\\Programs\\Python\\Python314\\python.exe",
    "python.analysis.pythonPath": "C:\\Users\\HP\\AppData\\Local\\Programs\\Python\\Python314\\python.exe",
    "python.analysis.extraPaths": ["backend"]
}
```

```json
// pyrightconfig.json (at workspace root)
{
    "pythonPath": "C:\\Users\\HP\\AppData\\Local\\Programs\\Python\\Python314\\python.exe",
    "extraPaths": ["backend"]
}
```

---

## 6. Phase 4.8A Recommendation

* **Recommendation:** **PAUSE Phase 4.8A** until the IDE configuration pinning is confirmed by the user.
* **Application Integrity:** The runtime backend, PyTorch ML models, orchestration pipeline, and test suites are 100% verified and functional under Python 3.14.2 (`C:\Users\HP\AppData\Local\Programs\Python\Python314\python.exe`).