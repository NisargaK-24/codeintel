# CodeIntel — VS Code Extension

**Intelligent Zombie Code Detection and Predictive Commit Risk Analysis**  
*100% Local / Zero LLMs / Zero External Cloud APIs*

---

## Features

1. **Inline Diagnostics & Squiggles**:
   - Fades out unreferenced / suspected zombie code functions.
   - Highlights cyclomatic complexity > 10, deep nesting > 4, unused imports, and hardcoded plaintext credentials directly in the **Problems Tab (`Ctrl+Shift+M`)**.

2. **Interactive CodeLens Annotations**:
   - Displays real-time tags above functions:
     `🧟 Zombie Code (Score: 80/100) — Review Safety`
   - Clicking it provides instant human-readable explanations.

3. **CodeIntel Activity Bar Sidebar**:
   - **🏆 Architecture Health**: Composite health score (0-100), total lines of code, scanned files count.
   - **🧟 Zombie Code Explorer**: Grouped list of candidate functions. Clicking any item jumps straight to the exact line in your editor!
   - **🛡️ Code Quality Explorer**: CQ001–CQ008 defects with severity badges.
   - **⚡ Commit Risk**: Recent commits with local Random Forest defect likelihood and blast radius.

4. **Embedded Webview Dashboard**:
   - Run `CodeIntel: Open Webview Dashboard` from the Command Palette (`Ctrl+Shift+P`) to view the interactive dashboard inside VS Code.

5. **Standalone HTML Report Generation**:
   - Command `CodeIntel: Export Standalone HTML Report` creates an interactive standalone HTML report.

---

## Installation in VS Code

### Quick Install (Local Folder / Symlink)
Copy or symlink the `extensions/vscode` folder into your VS Code extensions directory:

- **Windows**: `%USERPROFILE%\.vscode\extensions\codeintel`
- **Linux / macOS**: `~/.vscode/extensions/codeintel`

```powershell
# Windows PowerShell installation command:
Copy-Item -Recurse -Force "extensions/vscode" "$HOME/.vscode/extensions/codeintel"
```

Restart or reload VS Code (`Ctrl+Shift+P` -> `Developer: Reload Window`), and CodeIntel will activate immediately!

---

## Configuration Settings

In your VS Code `settings.json`:

```json
{
  "codeintel.pythonPath": "python",
  "codeintel.enableCodeLens": true,
  "codeintel.enableZombieDetection": true,
  "codeintel.minZombieScore": 60,
  "codeintel.autoAnalyzeOnSave": true
}
```
