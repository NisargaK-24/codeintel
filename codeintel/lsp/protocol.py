"""
Language Server Protocol (LSP) Specification Types and JSON-RPC Framer
Implements standard LSP v3.17 primitives for CodeIntel.
"""

import json
import sys
from enum import IntEnum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DiagnosticSeverity(IntEnum):
    Error = 1
    Warning = 2
    Information = 3
    Hint = 4


class DiagnosticTag(IntEnum):
    Unnecessary = 1
    Deprecated = 2


class Position(BaseModel):
    line: int
    character: int


class Range(BaseModel):
    start: Position
    end: Position


class Diagnostic(BaseModel):
    range: Range
    severity: DiagnosticSeverity = DiagnosticSeverity.Information
    code: Optional[str] = None
    source: str = "CodeIntel"
    message: str
    tags: Optional[List[DiagnosticTag]] = None
    data: Optional[Dict[str, Any]] = None


class Command(BaseModel):
    title: str
    command: str
    arguments: Optional[List[Any]] = None


class CodeLens(BaseModel):
    range: Range
    command: Optional[Command] = None
    data: Optional[Dict[str, Any]] = None


class MarkupContent(BaseModel):
    kind: str = "markdown"
    value: str


class Hover(BaseModel):
    contents: MarkupContent
    range: Optional[Range] = None


class JsonRpcMessage:
    """Helper for reading and writing JSON-RPC 2.0 framed messages over standard IO."""

    @staticmethod
    def read_message(stream=sys.stdin.buffer) -> Optional[Dict[str, Any]]:
        """Read a single Content-Length prefixed message from stream."""
        content_length = None
        while True:
            line = stream.readline()
            if not line:
                return None
            line_str = line.decode("latin1").strip()
            if not line_str:
                break  # Blank line separates headers from body
            if line_str.lower().startswith("content-length:"):
                parts = line_str.split(":", 1)
                content_length = int(parts[1].strip())

        if content_length is None or content_length <= 0:
            return None

        body_bytes = stream.read(content_length)
        if len(body_bytes) != content_length:
            return None

        return json.loads(body_bytes.decode("utf-8"))

    @staticmethod
    def write_message(payload: Dict[str, Any], stream=sys.stdout.buffer) -> None:
        """Write a JSON-RPC payload formatted with standard Content-Length headers."""
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        header = f"Content-Length: {len(data)}\r\n\r\n".encode("latin1")
        stream.write(header + data)
        stream.flush()

    @staticmethod
    def response(request_id: Any, result: Any) -> Dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": result
        }

    @staticmethod
    def notification(method: str, params: Any) -> Dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "method": method,
            "params": params
        }

    @staticmethod
    def error(request_id: Any, code: int, message: str) -> Dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {
                "code": code,
                "message": message
            }
        }
