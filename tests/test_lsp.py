import io
import json
from pathlib import Path

from codeintel.lsp.protocol import JsonRpcMessage
from codeintel.lsp.server import CodeIntelLanguageServer, path_to_uri


def test_lsp_server_lifecycle_and_features():
    target = Path("tests/fixtures/sample_repo").resolve()

    in_buffer = io.BytesIO()
    out_buffer = io.BytesIO()

    # 1. Prepare initialize request
    init_req = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "rootUri": path_to_uri(target),
            "capabilities": {}
        }
    }
    JsonRpcMessage.write_message(init_req, in_buffer)

    # 2. Prepare initialized notification
    JsonRpcMessage.write_message({
        "jsonrpc": "2.0",
        "method": "initialized",
        "params": {}
    }, in_buffer)

    # 3. Prepare didOpen notification
    sample_file = target / "orders" / "processor.py"
    sample_uri = path_to_uri(sample_file)
    JsonRpcMessage.write_message({
        "jsonrpc": "2.0",
        "method": "textDocument/didOpen",
        "params": {
            "textDocument": {
                "uri": sample_uri,
                "languageId": "python",
                "version": 1,
                "text": sample_file.read_text(encoding="utf-8")
            }
        }
    }, in_buffer)

    # 4. Prepare codeLens request
    JsonRpcMessage.write_message({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "textDocument/codeLens",
        "params": {
            "textDocument": {"uri": sample_uri}
        }
    }, in_buffer)

    # 5. Prepare hover request
    JsonRpcMessage.write_message({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "textDocument/hover",
        "params": {
            "textDocument": {"uri": sample_uri},
            "position": {"line": 10, "character": 4}
        }
    }, in_buffer)

    # 6. Prepare executeCommand
    JsonRpcMessage.write_message({
        "jsonrpc": "2.0",
        "id": 4,
        "method": "workspace/executeCommand",
        "params": {
            "command": "codeintel.getHealthScore",
            "arguments": []
        }
    }, in_buffer)

    # 7. Shutdown and exit
    JsonRpcMessage.write_message({
        "jsonrpc": "2.0",
        "id": 5,
        "method": "shutdown",
        "params": {}
    }, in_buffer)
    JsonRpcMessage.write_message({
        "jsonrpc": "2.0",
        "method": "exit",
        "params": {}
    }, in_buffer)

    # Rewind input buffer
    in_buffer.seek(0)

    server = CodeIntelLanguageServer(in_stream=in_buffer, out_stream=out_buffer)
    server.run()

    # Read output messages
    out_buffer.seek(0)
    messages = []
    while True:
        msg = JsonRpcMessage.read_message(out_buffer)
        if not msg:
            break
        messages.append(msg)

    assert len(messages) >= 3

    # Check initialize response
    init_resp = next(m for m in messages if m.get("id") == 1)
    assert "capabilities" in init_resp["result"]
    assert init_resp["result"]["capabilities"]["hoverProvider"] is True
    assert "codeLensProvider" in init_resp["result"]["capabilities"]

    # Check diagnostics notification
    diag_notif = next((m for m in messages if m.get("method") == "textDocument/publishDiagnostics"), None)
    assert diag_notif is not None
    assert diag_notif["params"]["uri"] == sample_uri
    assert isinstance(diag_notif["params"]["diagnostics"], list)

    # Check codeLens response
    lens_resp = next(m for m in messages if m.get("id") == 2)
    assert isinstance(lens_resp["result"], list)

    # Check executeCommand response
    cmd_resp = next(m for m in messages if m.get("id") == 4)
    assert "health_score" in cmd_resp["result"]
