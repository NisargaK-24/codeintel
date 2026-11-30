# CodeIntel

**Intelligent Zombie Code Detection and Predictive Commit Risk Analysis**

CodeIntel is an intelligent static analysis and software repository intelligence platform developed as an MCA final-year project.

> **CRITICAL PROJECT ARCHITECTURE CONSTRAINT**:
> CodeIntel operates **100% locally with ZERO LLMs or external cloud AI APIs**.
> All intelligence is derived strictly from:
> - Abstract Syntax Tree (AST) parsing
> - Dependency and call graph analysis (NetworkX)
> - Multi-factor rule-based heuristics with transparent scoring
> - Local Git history and hunk-level diff inspection
> - Software metrics (McCabe Cyclomatic Complexity, Fan-In/Fan-Out, Nesting Depth)

---

## Architecture Pipeline

```
Repository
   │
   ▼
[ Scanner ] ────────► File Discovery, Git State, Exclusions, SHA-256
   │
   ▼
[ Parser ] ─────────► AST Parsing, Stable Qualified Names, Symbol Table
   │
   ▼
[ Dependency Graph ] ► Multi-relational DiGraph (Calls, Imports, Inheritance)
   │
   ├──► [ Zombie Detector ] ──► Multi-factor suspicion scoring (0-100) & false-positive shields
   │
   ├──► [ Code Quality ] ────► McCabe Complexity, Secrets, Linters, Code Smells
   │
   └──► [ Git Analysis ] ────► Local commit history, diff hunks, churn metrics
              │
              ▼
       [ Change Impact ] ───► Blast radius, direct/indirect dependents, path tracing
```

---

## Standalone Desktop Software Application

CodeIntel runs as a standalone desktop application with a single click or command:

```bash
# Option 1: Double-click launcher (Windows)
CodeIntel.bat

# Option 2: Run native GUI via Python
python desktop_app.py
# or:
python run_app.py

# Option 3: Launch without console window
pythonw CodeIntel.pyw

# Option 4: Launch local web portal
python run_app.py --web

# Option 5: Launch full-screen interactive Terminal User Interface (TUI)
codeintel tui
```

### Interactive Terminal User Interface (TUI)
CodeIntel includes a full-screen, reactive terminal application powered by Textual:
```bash
codeintel tui <path>
```
- **Dual-Pane Layout**: Browse overview metrics, zombie code tables, quality defects, central graph hubs, Git history, and blast radius chains.
- **Inspector Drawer**: Selecting any candidate row displays its full human-readable explanation and remediation guidance.
- **Hotkeys**:
  - `[r]`: Re-analyze workspace.
  - `[e]`: Export interactive HTML report.
  - `[1-6]`: Quick switch between tabs.
  - `[q]`: Quit.

---

## VS Code & IDE Extension Integration

CodeIntel integrates directly into **VS Code**, **Cursor**, **VSCodium**, and any **LSP-compatible editor** (Neovim, JetBrains, Sublime Text).

### 1. VS Code Extension (`extensions/vscode`)
The included extension provides:
- **Inline Diagnostics & Squiggles**: Fades unreferenced zombie code and highlights quality smells directly in the editor and **Problems Tab (`Ctrl+Shift+M`)**.
- **Interactive CodeLens Annotations**: Live tags above functions (`🧟 Zombie Code: 0 callers (Score: 80) — Click for Safety Guide`).
- **Activity Bar Sidebar**: Dedicated CodeIntel icon with trees for Architecture Health, Zombie Functions, Quality Issues, and Commit Risk.
- **Embedded Webview Dashboard**: Run `CodeIntel: Open Webview Dashboard` (`Ctrl+Shift+P`) to view the interactive dashboard inside VS Code.
- **"Open in VS Code" Links**: Jump straight to source code files and lines.

#### One-Click Install to VS Code
```powershell
python package_vscode_extension.py
```
*Reload VS Code (`Ctrl+Shift+P` -> `Developer: Reload Window`) and CodeIntel will activate automatically on Python, TypeScript, and JavaScript projects.*

### 2. Universal Language Server Protocol (LSP) Server
Run the LSP server on stdio for any IDE:
```bash
codeintel lsp
```
Compatible with any LSP v3.17 client (Neovim `nvim-lspconfig`, Helix, Sublime LSP, Emacs lsp-mode).

---

### Standalone Software Features
1. **Browse Folder Dialog & Manual Path Input**: Select any directory on any drive (e.g. `C:\Users\...\MyProject`, `D:\repo`) without opening terminal windows or navigating directories.
2. **One-Click Unified Pipeline**: Executes all 8 analysis stages dynamically from the "Analyze Codebase" button with a real-time progress bar and stage status.
3. **8 Interactive Tabs**:
   - 📊 **Architecture Overview**: Health score (0-100), repository stats, executive insights, limitations & warnings.
   - 🧟 **Zombie Code Detection**: Interactive table of candidate dead functions/methods with suspicion scores and confidence badges.
   - 🛡️ **Code Quality (CQ001-CQ008)**: Cyclomatic complexity, deep nesting, unused imports, secrets, etc.
   - 🕸️ **Dependency Graph**: Multi-relational call graph metrics, fan-in/fan-out hubs, and circular dependency loops.
   - 📜 **Git History**: Local commits, authors, diff churn (+/- lines), and commit messages.
   - 💥 **Change Impact**: Blast radius analysis mapping commit changes to AST symbols and tracing ripple paths.
   - ⚡ **Commit Risk (ML)**: Defect likelihood prediction using local Random Forest and heuristic blending.
   - 🌐 **Languages & Files**: Discovered languages, AST parser readiness, and line counts.
4. **Rich Human-Readable Explanations**: Selecting any item in the tables displays a detailed inspector panel answering:
   - **What was detected**
   - **Where detected** (file and exact line)
   - **Why detected** (scoring rules, zero in-degree callers, complexity threshold)
   - **Evidence breakdown** (individual heuristic weights and AST points)
   - **What it means** (architectural risk, dead weight, cognitive load)
   - **Recommended action** (actionable advice; cautionary guidance that suspected code is not automatically safe to delete).
5. **Standalone Report Export**: Export complete self-contained HTML reports (`Export HTML Report` button), JSON representations, or Markdown summaries.
6. **Windows .exe Packaging**: Package into a portable Windows executable using `python build_exe.py`.

---

## Installation

Ensure Python 3.10+ is installed.

```bash
# Clone the repository and enter the directory
cd CODEINTEL

# Install in editable mode
python -m pip install -e .
```

---

## CLI Usage

CodeIntel provides a modular Typer CLI interface:

```bash
# General help and version
codeintel --help
codeintel --version

# 1. Repository Scanner
codeintel scan <path>
codeintel scan <path> --json --verbose

# 2. Complete Code Analysis & Integration Overview
codeintel analyze <path>
codeintel analyze <path> --json

# 3. Dependency Graph Inspection
codeintel graph <path>
codeintel graph <path> --symbol "payment.service.PaymentService.calculate_payment"

# 4. Potential Zombie Code Detection
codeintel zombie <path>
codeintel zombie <path> --min-score 60 --json

# 5. Static Code Quality & Coding Standards
codeintel quality <path>
codeintel quality <path> --severity HIGH --json

# 6. Local Git Repository History & Commit Diff
codeintel git <path>
codeintel git <path> --commit <hash>

# 7. Change Impact Analysis
codeintel impact <path> --commit <hash>
```

---

## Features (Part 1 Foundation)

1. **Repository Scanner**
   - Recursive scanning respecting `.gitignore` and exclusion patterns
   - SHA-256 hashing, line counting, language detection, binary detection
   - Git repository detection and active branch identification
   - Zero code execution guarantee

2. **AST Code Parser**
   - Python AST extraction of modules, classes, functions, methods, imports, and calls
   - Hierarchical stable qualified symbol names (e.g. `module.Class.method`)
   - McCabe Cyclomatic Complexity computation
   - Error-tolerant: malformed files never crash analysis

3. **Dependency & Call Graph**
   - Directed multi-relational graph backed by NetworkX
   - Computes fan-in, fan-out, direct callers/callees, transitive ancestors/descendants
   - Cycle detection and call path resolution

4. **Potential Zombie Code Detection**
   - Multi-factor suspicion scoring (0-100)
   - False-positive shields: framework decorators (`@app.route`, `@pytest.fixture`), magic methods, entry points, `__all__` exports, test references
   - Transparent score reasoning and confidence classification (`LOW`, `MEDIUM`, `HIGH`)

5. **Code Quality Analyzer**
   - Unused imports detection
   - Function length and parameter limits
   - McCabe cyclomatic complexity (> 10)
   - Deep nesting detection (> 4 levels)
   - PEP-8 naming conventions
   - Public API docstring coverage
   - Hardcoded secret / API-key / credential pattern detection
   - Excessive class complexity

6. **Local Git Analysis**
   - Pure local Git parsing (supporting Git CLI and pure Python fallback)
   - Commit log, author details, timestamp, file churn (added/deleted lines)
   - Hunk-level line diff mapping

7. **Basic Change Impact Analysis**
   - Maps git diff line ranges to AST symbols
   - Identifies directly affected components (depth 1)
   - Traces indirect transitive blast radius
   - Computes impact radius and dependency paths explaining WHY components are affected
