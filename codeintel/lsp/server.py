"""
CodeIntel Language Server Implementation (LSP v3.17)
Provides real-time static code intelligence, zombie code detection, quality diagnostics,
CodeLens annotations, and hover symbol metrics to VS Code and any LSP-compatible IDE.
"""

import sys
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse, unquote

from codeintel.service.orchestrator import AnalysisOrchestrator, ComprehensiveAnalysisResult
from codeintel.reporting.explainer import Explainer
from codeintel.lsp.protocol import (
    CodeLens,
    Command,
    Diagnostic,
    DiagnosticSeverity,
    DiagnosticTag,
    Hover,
    JsonRpcMessage,
    MarkupContent,
    Position,
    Range,
)

logger = logging.getLogger("codeintel.lsp")


def uri_to_path(uri: str) -> Path:
    """Convert a file URI to a standard local Path."""
    parsed = urlparse(uri)
    path_str = unquote(parsed.path)
    # Handle Windows drive letters like /C:/path
    if sys.platform == "win32" and path_str.startswith("/") and len(path_str) > 2 and path_str[2] == ":":
        path_str = path_str[1:]
    return Path(path_str).resolve()


def path_to_uri(path: Path | str) -> str:
    """Convert a local Path to a file URI."""
    p = Path(path).resolve()
    return p.as_uri()


class CodeIntelLanguageServer:
    """
    Standard Language Server Protocol (LSP) Server for CodeIntel.
    Communicates via JSON-RPC 2.0 over standard I/O streams.
    """

    def __init__(self, in_stream=sys.stdin.buffer, out_stream=sys.stdout.buffer):
        self.in_stream = in_stream
        self.out_stream = out_stream
        self.orchestrator = AnalysisOrchestrator()
        self.workspace_root: Optional[Path] = None
        self.analysis_cache: Optional[ComprehensiveAnalysisResult] = None
        self.open_documents: Dict[str, str] = {}  # uri -> file content
        self.is_running = True

    def run(self) -> None:
        """Main event loop reading LSP requests and dispatching responses."""
        while self.is_running:
            try:
                msg = JsonRpcMessage.read_message(self.in_stream)
                if msg is None:
                    break
                self._dispatch_message(msg)
            except Exception as e:
                logger.error(f"Error handling LSP message: {e}", exc_info=True)

    def _send(self, payload: Dict[str, Any]) -> None:
        JsonRpcMessage.write_message(payload, self.out_stream)

    def _dispatch_message(self, msg: Dict[str, Any]) -> None:
        method = msg.get("method")
        msg_id = msg.get("id")
        params = msg.get("params", {})

        # Handle Responses / Notifications
        if method == "initialize":
            self._handle_initialize(msg_id, params)
        elif method == "initialized":
            self._handle_initialized(params)
        elif method == "shutdown":
            self._send(JsonRpcMessage.response(msg_id, None))
        elif method == "exit":
            self.is_running = False
        elif method == "textDocument/didOpen":
            self._handle_did_open(params)
        elif method == "textDocument/didSave":
            self._handle_did_save(params)
        elif method == "textDocument/didClose":
            self._handle_did_close(params)
        elif method == "textDocument/codeLens":
            self._handle_code_lens(msg_id, params)
        elif method == "textDocument/hover":
            self._handle_hover(msg_id, params)
        elif method == "workspace/executeCommand":
            self._handle_execute_command(msg_id, params)
        else:
            # Unhandled method with ID needs a null result response
            if msg_id is not None:
                self._send(JsonRpcMessage.response(msg_id, None))

    def _handle_initialize(self, msg_id: Any, params: Dict[str, Any]) -> None:
        root_uri = params.get("rootUri")
        root_path = params.get("rootPath")
        if root_uri:
            self.workspace_root = uri_to_path(root_uri)
        elif root_path:
            self.workspace_root = Path(root_path).resolve()
        else:
            self.workspace_root = Path(".").resolve()

        capabilities = {
            "capabilities": {
                "textDocumentSync": 1,  # Full sync
                "hoverProvider": True,
                "codeLensProvider": {
                    "resolveProvider": False
                },
                "executeCommandProvider": {
                    "commands": [
                        "codeintel.analyzeWorkspace",
                        "codeintel.explainFinding",
                        "codeintel.getHealthScore"
                    ]
                }
            },
            "serverInfo": {
                "name": "codeintel-lsp",
                "version": "0.1.0"
            }
        }
        self._send(JsonRpcMessage.response(msg_id, capabilities))

    def _handle_initialized(self, params: Dict[str, Any]) -> None:
        # Trigger background analysis of workspace once initialized
        if self.workspace_root and self.workspace_root.exists():
            self._refresh_analysis()

    def _refresh_analysis(self) -> None:
        """Run full workspace analysis and update cached repository intelligence."""
        if not self.workspace_root:
            return
        try:
            self.analysis_cache = self.orchestrator.analyze(self.workspace_root)
            # Re-publish diagnostics for all currently open documents
            for uri in list(self.open_documents.keys()):
                self._publish_diagnostics_for_uri(uri)
        except Exception as e:
            logger.error(f"Workspace analysis error: {e}", exc_info=True)

    def _handle_did_open(self, params: Dict[str, Any]) -> None:
        doc = params.get("textDocument", {})
        uri = doc.get("uri")
        text = doc.get("text", "")
        if uri:
            self.open_documents[uri] = text
            if self.analysis_cache is None and self.workspace_root:
                self._refresh_analysis()
            else:
                self._publish_diagnostics_for_uri(uri)

    def _handle_did_save(self, params: Dict[str, Any]) -> None:
        doc = params.get("textDocument", {})
        uri = doc.get("uri")
        if uri:
            self._refresh_analysis()

    def _handle_did_close(self, params: Dict[str, Any]) -> None:
        doc = params.get("textDocument", {})
        uri = doc.get("uri")
        if uri and uri in self.open_documents:
            del self.open_documents[uri]

    def _publish_diagnostics_for_uri(self, uri: str) -> None:
        """Compute and emit diagnostics for a specific file URI."""
        if not self.analysis_cache:
            return

        file_path = uri_to_path(uri)
        try:
            rel_path = file_path.relative_to(self.workspace_root).as_posix()
        except ValueError:
            rel_path = file_path.name

        diagnostics: List[Diagnostic] = []

        # 1. Zombie Code Diagnostics (faded / unnecessary hint)
        for cand in self.analysis_cache.zombies.candidates:
            cand_rel = Path(cand.file).as_posix()
            if cand_rel == rel_path or cand.file == str(file_path):
                line_idx = max(0, (cand.line_number or 1) - 1)
                sev = DiagnosticSeverity.Warning if cand.confidence.value == "HIGH" else DiagnosticSeverity.Hint
                diag = Diagnostic(
                    range=Range(
                        start=Position(line=line_idx, character=0),
                        end=Position(line=line_idx, character=80)
                    ),
                    severity=sev,
                    code="ZOMBIE",
                    source="CodeIntel [Zombie]",
                    message=(
                        f"Potential Zombie Code: Symbol '{cand.symbol}' has 0 callers/references "
                        f"(Suspicion: {cand.score:.1f}/100, Confidence: {cand.confidence.value}). "
                        f"Caution: Verify dynamic usages before removing."
                    ),
                    tags=[DiagnosticTag.Unnecessary],
                    data={"symbol": cand.symbol, "score": cand.score, "confidence": cand.confidence.value}
                )
                diagnostics.append(diag)

        # 2. Quality Diagnostics (CQ001 - CQ008)
        for issue in self.analysis_cache.quality.issues:
            iss_rel = Path(issue.file).as_posix()
            if iss_rel == rel_path or issue.file == str(file_path):
                line_idx = max(0, (issue.line or 1) - 1)
                sev = (
                    DiagnosticSeverity.Error if issue.severity.value == "HIGH"
                    else DiagnosticSeverity.Warning if issue.severity.value == "MEDIUM"
                    else DiagnosticSeverity.Information
                )
                diag = Diagnostic(
                    range=Range(
                        start=Position(line=line_idx, character=0),
                        end=Position(line=line_idx, character=100)
                    ),
                    severity=sev,
                    code=issue.rule_id,
                    source=f"CodeIntel [{issue.rule_id}]",
                    message=f"{issue.message}",
                    data={"rule_id": issue.rule_id, "severity": issue.severity.value}
                )
                diagnostics.append(diag)

        notification = JsonRpcMessage.notification(
            "textDocument/publishDiagnostics",
            {
                "uri": uri,
                "diagnostics": [d.model_dump() for d in diagnostics]
            }
        )
        self._send(notification)

    def _handle_code_lens(self, msg_id: Any, params: Dict[str, Any]) -> None:
        """Provide inline actionable CodeLens annotations above functions."""
        if not self.analysis_cache:
            self._send(JsonRpcMessage.response(msg_id, []))
            return

        uri = params.get("textDocument", {}).get("uri")
        file_path = uri_to_path(uri)
        try:
            rel_path = file_path.relative_to(self.workspace_root).as_posix()
        except ValueError:
            rel_path = file_path.name

        code_lenses: List[CodeLens] = []

        # Find symbols in this file
        for sym in self.analysis_cache.code_index.symbols.values():
            sym_rel = Path(sym.file_path).as_posix()
            if sym_rel == rel_path or sym.file_path == str(file_path):
                line_idx = max(0, (sym.line_number or 1) - 1)
                sym_range = Range(
                    start=Position(line=line_idx, character=0),
                    end=Position(line=line_idx, character=40)
                )

                # Check if symbol is a zombie candidate
                cand = next((c for c in self.analysis_cache.zombies.candidates if c.symbol == sym.qualified_name), None)
                if cand:
                    code_lenses.append(CodeLens(
                        range=sym_range,
                        command=Command(
                            title=f"🧟 Zombie Code (Score: {cand.score:.0f} | {cand.confidence.value}) — Click for Guidance",
                            command="codeintel.explainFinding",
                            arguments=[cand.symbol, "zombie"]
                        )
                    ))

                # Architectural Lens: Fan-In & Complexity
                complexity = getattr(sym, "cyclomatic_complexity", None)
                complexity_str = f" | Complexity: {complexity}" if complexity and complexity > 1 else ""
                kind_str = sym.kind.value if hasattr(sym.kind, "value") else str(sym.kind)
                code_lenses.append(CodeLens(
                    range=sym_range,
                    command=Command(
                        title=f"⚡ Architecture: {kind_str}{complexity_str}",
                        command="codeintel.explainFinding",
                        arguments=[sym.qualified_name, "symbol"]
                    )
                ))

        self._send(JsonRpcMessage.response(msg_id, [cl.model_dump() for cl in code_lenses]))

    def _handle_hover(self, msg_id: Any, params: Dict[str, Any]) -> None:
        """Provide detailed symbol intelligence on mouse hover."""
        if not self.analysis_cache:
            self._send(JsonRpcMessage.response(msg_id, None))
            return

        uri = params.get("textDocument", {}).get("uri")
        position = params.get("position", {})
        line_1_based = position.get("line", 0) + 1
        file_path = uri_to_path(uri)

        try:
            rel_path = file_path.relative_to(self.workspace_root).as_posix()
        except ValueError:
            rel_path = file_path.name

        # Find symbol matching line
        matched_sym = None
        for sym in self.analysis_cache.code_index.symbols.values():
            sym_rel = Path(sym.file_path).as_posix()
            if (sym_rel == rel_path or sym.file_path == str(file_path)) and sym.line_number == line_1_based:
                matched_sym = sym
                break

        if not matched_sym:
            self._send(JsonRpcMessage.response(msg_id, None))
            return

        # Build Hover Markdown
        cand = next((c for c in self.analysis_cache.zombies.candidates if c.symbol == matched_sym.qualified_name), None)
        zombie_badge = (
            f"\n\n> ⚠️ **Potential Zombie Code**: Suspicion {cand.score:.1f}/100 ({cand.confidence.value} Confidence)\n"
            f"> *{cand.reasons[0] if cand.reasons else 'No active callers detected.'}*"
            if cand else "\n\n> ✅ **Active Symbol**: Verified callers and references present."
        )

        complexity = getattr(matched_sym, "cyclomatic_complexity", 1)
        kind_str = matched_sym.kind.value if hasattr(matched_sym.kind, "value") else str(matched_sym.kind)
        loc_str = str(matched_sym.end_line_number - matched_sym.line_number + 1) if matched_sym.end_line_number else "N/A"

        md_content = f"""### **CodeIntel Symbol Intelligence**
**Qualified Name:** `{matched_sym.qualified_name}`  
**Kind:** `{kind_str}` | **Lines of Code:** `{loc_str}`  
**McCabe Cyclomatic Complexity:** `{complexity}` {'(High - refactor suggested)' if complexity and complexity > 10 else '(Healthy)'}  
{zombie_badge}
"""
        hover = Hover(contents=MarkupContent(kind="markdown", value=md_content))
        self._send(JsonRpcMessage.response(msg_id, hover.model_dump()))

    def _handle_execute_command(self, msg_id: Any, params: Dict[str, Any]) -> None:
        """Handle custom workspace commands invoked by VS Code."""
        cmd = params.get("command")
        args = params.get("arguments", [])

        if cmd == "codeintel.analyzeWorkspace":
            self._refresh_analysis()
            res = {
                "health_score": self.analysis_cache.health_score if self.analysis_cache else 100.0,
                "zombies_count": self.analysis_cache.zombies.potential_zombies_count if self.analysis_cache else 0,
                "quality_count": self.analysis_cache.quality.total_issues if self.analysis_cache else 0
            }
            self._send(JsonRpcMessage.response(msg_id, res))

        elif cmd == "codeintel.explainFinding":
            sym_name = args[0] if args else ""
            finding_type = args[1] if len(args) > 1 else "zombie"
            if self.analysis_cache:
                cand = next((c for c in self.analysis_cache.zombies.candidates if c.symbol == sym_name), None)
                if cand:
                    expl = Explainer.explain_zombie(cand)
                    self._send(JsonRpcMessage.response(msg_id, expl.model_dump()))
                    return
            self._send(JsonRpcMessage.response(msg_id, {"title": sym_name, "message": "No finding explanation available"}))

        elif cmd == "codeintel.getHealthScore":
            score = self.analysis_cache.health_score if self.analysis_cache else 100.0
            self._send(JsonRpcMessage.response(msg_id, {"health_score": score}))
        else:
            self._send(JsonRpcMessage.response(msg_id, None))


def run_lsp():
    """Launch the CodeIntel LSP server on standard IO."""
    server = CodeIntelLanguageServer()
    server.run()


if __name__ == "__main__":
    run_lsp()
