r"""
CodeIntel - Standalone Software UI Launcher
Runs the complete CodeIntel standalone desktop application or web dashboard.

Usage:
    python desktop_app.py              # Launch native standalone desktop application
    python run_app.py                  # Launch native standalone desktop application
    python run_app.py --web            # Launch local web portal server
    python run_app.py C:\carcblog-main # Analyze specific repository
"""
import sys
from pathlib import Path


def main():
    args = sys.argv[1:]

    # Help
    if args and args[0] in ("-h", "--help"):
        print(__doc__)
        return

    # Check if user specifically requested web server mode
    if "--web" in args or "-w" in args:
        import socket
        import time
        import webbrowser
        import threading
        import uvicorn
        from rich.console import Console
        from rich.panel import Panel
        from codeintel.web.app import create_app

        console = Console()
        filtered_args = [a for a in args if a not in ("--web", "-w")]
        repo_path = filtered_args[0] if filtered_args else "."
        target = Path(repo_path).resolve()
        port = 8000
        host = "127.0.0.1"

        app = create_app(str(target))
        url = f"http://{host}:{port}"

        console.print(Panel(
            f"[bold cyan]CodeIntel Web Intelligence Portal[/bold cyan]\n\n"
            f"• [bold]Target Directory:[/bold] [green]{target}[/green]\n"
            f"• [bold]Local URL:[/bold] [bold underline cyan]{url}[/bold underline cyan]\n\n"
            f"[dim]Press Ctrl+C to stop.[/dim]",
            title="[bold green]CodeIntel Online[/bold green]",
            border_style="green"
        ))

        def open_browser():
            time.sleep(1.2)
            webbrowser.open_new_tab(url)

        threading.Thread(target=open_browser, daemon=True).start()
        uvicorn.run(app, host=host, port=port, log_level="warning")
        return

    # Default: Launch Standalone Native Desktop Software GUI
    from desktop_app import main as run_desktop_app
    run_desktop_app()


if __name__ == "__main__":
    main()
