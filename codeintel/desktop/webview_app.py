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


class DesktopBridgeApi:
    """Python methods callable directly from JavaScript in the desktop window."""

    def __init__(self, target_path: str):
        self.target_path = str(Path(target_path).resolve())
        self._window = None

    def set_window(self, window):
        self._window = window

    def select_folder(self) -> str:
        """Open native Windows directory selection dialog."""
        try:
            import tkinter as tk
            from tkinter import filedialog
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            folder = filedialog.askdirectory(
                initialdir=self.target_path,
                title="Select Codebase Folder to Analyze"
            )
            root.destroy()
            if folder:
                self.target_path = str(Path(folder).resolve())
                return self.target_path
        except Exception as e:
            print(f"[DesktopBridge] Folder select error: {e}", file=sys.stderr)
        return ""

    def open_in_vscode(self, file_path: str, line: int = 1) -> bool:
        """Open source file in VS Code at exact line."""
        import webbrowser
        target = Path(file_path).resolve()
        webbrowser.open(f"vscode://file/{target}:{line}")
        return True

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
