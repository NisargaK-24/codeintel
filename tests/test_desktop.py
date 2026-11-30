"""
Tests for CodeIntel Desktop Software Applications (Tkinter & WebView2 Bridge)
"""
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from codeintel.desktop.webview_app import DesktopBridgeApi, find_free_port, ask_native_folder_dialog


def test_find_free_port():
    port = find_free_port(9800)
    assert 9800 <= port < 9850


def test_ask_native_folder_dialog_mock():
    mock_window = MagicMock()
    mock_window.create_file_dialog.return_value = ["C:\\CODEINTEL"]
    res = ask_native_folder_dialog(".", window=mock_window)
    assert res == str(Path("C:\\CODEINTEL").resolve())


def test_desktop_bridge_api():
    bridge = DesktopBridgeApi(".")
    assert Path(bridge.target_path).exists()

    # Test open_in_vscode
    with patch("webbrowser.open") as mock_open:
        res = bridge.open_in_vscode("codeintel/main.py", 10)
        assert res is True
        mock_open.assert_called_once()
        assert "vscode://file/" in mock_open.call_args[0][0]


def test_tkinter_desktop_app_init():
    import tkinter as tk
    from codeintel.desktop.app import CodeIntelDesktopApp

    try:
        root = tk.Tk()
        root.withdraw()
        app = CodeIntelDesktopApp(root, initial_path=".")
        assert app.current_repo_path.get() != ""
        assert app.is_analyzing is False

        # Test filter methods with empty/dummy state
        app._filter_zombies_tree()
        app._filter_quality_tree()
        app._filter_graph_tree()

        root.destroy()
    except tk.TclError:
        pytest.skip("Tkinter display not available in headless environment")
