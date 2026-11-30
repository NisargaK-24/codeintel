r"""
CodeIntel - Standalone Desktop Software Application Entry Point
Native Windows Desktop Application for 100% Local Static Code Intelligence, Zombie Code Detection, and Commit Risk Analysis.

Usage:
    python desktop_app.py                  # Launch modern native software window (Edge WebView2)
    python desktop_app.py C:\myproject     # Launch and analyze target repository
    python desktop_app.py --tk             # Launch classic Tkinter desktop software
    python desktop_app.py --help           # Show usage information
"""
import sys
from pathlib import Path


def main():
    args = sys.argv[1:]

    if "--help" in args or "-h" in args:
        print(__doc__)
        return

    # Extract target directory if supplied
    target_args = [a for a in args if not a.startswith("-")]
    target_path = target_args[0] if target_args else "."

    # Check for explicit Tkinter GUI flag
    if "--tk" in args or "--classic" in args or "--tkinter" in args:
        from codeintel.desktop.app import main as run_tkinter
        run_tkinter(target_path)
        return

    # Modern native desktop software window (pywebview + Edge WebView2)
    from codeintel.desktop.webview_app import launch_modern_desktop
    launch_modern_desktop(target_path)


if __name__ == "__main__":
    main()
