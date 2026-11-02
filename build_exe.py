"""
Build script to package CodeIntel into a standalone Windows .exe using PyInstaller.

Usage:
    python build_exe.py
"""
import os
import sys
import subprocess
from pathlib import Path


def main():
    root = Path(__file__).parent.resolve()
    print("=" * 60)
    print("CodeIntel Standalone Executable Builder (PyInstaller)")
    print("=" * 60)

    try:
        import PyInstaller
        print(f"PyInstaller version: {PyInstaller.__version__}")
    except ImportError:
        print("PyInstaller not found. Installing PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    spec_file = root / "CodeIntel.spec"
    if not spec_file.exists():
        print(f"Error: {spec_file} not found.")
        return 1

    print(f"Running PyInstaller with spec: {spec_file}...")
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", str(spec_file)]
    subprocess.check_call(cmd)

    dist_exe = root / "dist" / "CodeIntel" / "CodeIntel.exe"
    dist_single = root / "dist" / "CodeIntel.exe"

    if dist_single.exists():
        print(f"\n[SUCCESS] Standalone executable created at: {dist_single}")
    elif dist_exe.exists():
        print(f"\n[SUCCESS] Standalone application folder created at: {dist_exe}")
    else:
        print("\n[SUCCESS] PyInstaller build finished. Check 'dist/' folder.")

    return 0


if __name__ == "__main__":
    sys.exit(main())

