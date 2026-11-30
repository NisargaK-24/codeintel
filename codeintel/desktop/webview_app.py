"""
CodeIntel Modern Desktop Software Application
Native desktop software window powered by Edge WebView2 (pywebview) and FastAPI.
100% Local / Zero Cloud APIs / Zero External LLMs.
"""

import sys
import time
import socket
import threading
from pathlib import Path

from codeintel.web.app import create_app


def find_free_port(start_port: int = 8765) -> int:
    """Find an available TCP port on localhost."""
    for port in range(start_port, start_port + 50):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            continue
    return start_port


def ask_native_folder_dialog(initial_dir: str = "", window=None) -> str:
    """
    Open native Windows directory selection dialog.
    1. If pywebview window is present, use window.create_file_dialog (modal, foreground).
    2. Fallback to PowerShell FolderBrowserDialog (topmost, thread-safe, no COM conflict).
    3. Fallback to Tkinter with topmost window.
    """
    target = str(Path(initial_dir).resolve()) if initial_dir and Path(initial_dir).exists() else str(Path(".").resolve())

    # 1. Try pywebview native window file dialog (attached directly to WebView2 HWND)
    if window is not None:
        try:
            import webview
            res = window.create_file_dialog(
                dialog_type=webview.FileDialog.FOLDER,
                directory=target
            )
            if res and len(res) > 0:
                selected = str(Path(res[0]).resolve())
                if Path(selected).is_dir():
                    return selected
            return ""
        except Exception as e:
            print(f"[Dialog] window.create_file_dialog error: {e}", file=sys.stderr)

    # 2. Try Windows PowerShell / WinForms (TopMost, completely thread-safe)
    if sys.platform == "win32":
        import subprocess
        safe_dir = target.replace("'", "''")
        ps_cmd = f"""
        [System.Reflection.Assembly]::LoadWithPartialName("System.windows.forms") | Out-Null
        $f = New-Object System.Windows.Forms.FolderBrowserDialog
        $f.Description = "Select Codebase Directory to Analyze"
        $f.ShowNewFolderButton = $false
        if (Test-Path '{safe_dir}') {{ $f.SelectedPath = '{safe_dir}' }}
        $top = New-Object System.Windows.Forms.Form
        $top.TopMost = $true
        $top.Opacity = 0.0
        $top.Show()
        $top.BringToFront()
        $res = $f.ShowDialog($top)
        $top.Dispose()
        if ($res -eq [System.Windows.Forms.DialogResult]::OK) {{
            Write-Output $f.SelectedPath
        }}
        """
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                timeout=120
            )
            out = proc.stdout.strip()
            if out and Path(out).is_dir():
                return str(Path(out).resolve())
        except Exception as e:
            print(f"[Dialog] PowerShell dialog error: {e}", file=sys.stderr)

    # 3. Fallback to Tkinter filedialog
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        root.focus_force()
        folder = filedialog.askdirectory(initialdir=target, title="Select Codebase Directory")
        root.destroy()
        if folder and Path(folder).is_dir():
            return str(Path(folder).resolve())
    except Exception as e:
        print(f"[Dialog] Tkinter dialog error: {e}", file=sys.stderr)

    return ""


class DesktopBridgeApi:
    """Python methods callable directly from JavaScript in the desktop window."""

    def __init__(self, target_path: str):
        self.target_path = str(Path(target_path).resolve())
        self._window = None

    def set_window(self, window):
        self._window = window

    def select_folder(self) -> str:
        """Open native Windows directory selection dialog."""
        selected = ask_native_folder_dialog(self.target_path, self._window)
        if selected:
            self.target_path = selected
            return self.target_path
        return ""

    def open_in_vscode(self, file_path: str, line: int = 1) -> bool:
        """Open source file in VS Code at exact line."""
        import webbrowser
        try:
            p = Path(file_path)
            if not p.is_absolute():
                base = Path(self.target_path).resolve()
                p = base / p
            resolved = p.resolve()
            posix_path = resolved.as_posix()
            webbrowser.open(f"vscode://file/{posix_path}:{line}")
            return True
        except Exception as e:
            print(f"[DesktopBridge] open_in_vscode error: {e}", file=sys.stderr)
            return False

    def export_report(self, target_path: str) -> str:
        """Export standalone HTML report."""
        from codeintel.service.orchestrator import AnalysisOrchestrator
        from codeintel.reporting.reporter import ReportGenerator
        try:
            target = Path(target_path).resolve() if target_path else Path(self.target_path)
            orch = AnalysisOrchestrator()
            res = orch.analyze(target)
            dest = target / "codeintel_report.html"
            ReportGenerator.export_html_report(res, dest)
            return str(dest)
        except Exception as e:
            return f"Error: {e}"


def launch_modern_desktop(target_path: str = "."):
    """
    Launch the modern CodeIntel desktop software application window.
    Falls back gracefully to Tkinter if WebView2 is unavailable.
    """
    target = Path(target_path).resolve()
    port = find_free_port()
    host = "127.0.0.1"
    url = f"http://{host}:{port}"

    # 1. Start local FastAPI web server in background daemon thread
    import uvicorn
    app = create_app(str(target))

    def run_api_server():
        config = uvicorn.Config(app, host=host, port=port, log_level="warning")
        server = uvicorn.Server(config)
        server.run()

    server_thread = threading.Thread(target=run_api_server, daemon=True)
    server_thread.start()

    # Give server a moment to bind
    time.sleep(0.4)

    # 2. Try launching via pywebview (Edge WebView2)
    try:
        import webview
        bridge = DesktopBridgeApi(str(target))
        window = webview.create_window(
            title="CodeIntel — Static Code Intelligence & Risk Platform",
            url=url,
            width=1380,
            height=860,
            min_size=(1020, 660),
            background_color="#0b0f19",
            js_api=bridge
        )
        bridge.set_window(window)
        try:
            webview.start(gui="edgechromium", debug=False)
        except Exception:
            webview.start(debug=False)
        return
    except Exception as e:
        print(f"[CodeIntel] pywebview unavailable ({e}), falling back to Tkinter GUI...", file=sys.stderr)

    # 3. Fallback to Tkinter native GUI
    from codeintel.desktop.app import main as run_tkinter_app
    run_tkinter_app(str(target))


if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else "."
    launch_modern_desktop(p)
