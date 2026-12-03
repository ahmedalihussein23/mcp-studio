"""Read-only MCP stdio metadata inspection for the 2025 protocol era."""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from typing import Any, Sequence

PROTOCOL_VERSION = "2025-11-25"


class MCPInspectionError(RuntimeError):
    """Raised when the server cannot complete a valid metadata handshake."""


def validate_tools(result: Any) -> list[dict[str, Any]]:
    if not isinstance(result, dict) or not isinstance(result.get("tools"), list):
        raise MCPInspectionError("tools/list result must contain a tools array")
    seen: set[str] = set()
    tools: list[dict[str, Any]] = []
    for item in result["tools"]:
        if not isinstance(item, dict):
            raise MCPInspectionError("each tool description must be an object")
        name, schema = item.get("name"), item.get("inputSchema")
        if not isinstance(name, str) or not name.strip():
            raise MCPInspectionError("tool name must be a non-empty string")
        if name in seen:
            raise MCPInspectionError(f"duplicate tool name: {name}")
        seen.add(name)
        if not isinstance(schema, dict) or schema.get("type") != "object":
            raise MCPInspectionError(f"tool {name!r} inputSchema must be a JSON Schema object")
        properties, required = schema.get("properties", {}), schema.get("required", [])
        if not isinstance(properties, dict) or not isinstance(required, list) or not all(isinstance(x, str) for x in required):
            raise MCPInspectionError(f"tool {name!r} has malformed properties or required fields")
        extra = set(required) - set(properties)
        if extra:
            raise MCPInspectionError(f"tool {name!r} requires undeclared fields: {sorted(extra)}")
        tools.append({"name": name, "description": item.get("description", ""), "inputSchema": schema})
    return tools


class _StdioSession:
    def __init__(self, command: Sequence[str], timeout: float, inherit_env: bool) -> None:
        if not command or any(not isinstance(part, str) or not part for part in command):
            raise ValueError("command must contain a program and non-empty string arguments")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        env = os.environ.copy() if inherit_env else {
            key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL") if key in os.environ
        }
        self.process = subprocess.Popen(
            list(command), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", bufsize=1, shell=False, env=env,
        )
        self.timeout = timeout
        self.lines: queue.Queue[str | None] = queue.Queue()
        assert self.process.stdout is not None
        self.reader_thread = threading.Thread(target=self._read, daemon=True)
        self.reader_thread.start()

    def _read(self) -> None:
        assert self.process.stdout is not None
        try:
            for line in self.process.stdout:
                self.lines.put(line)
        finally:
            self.lines.put(None)

    def request(self, request_id: int, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        assert self.process.stdin is not None
        request: dict[str, Any] = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            request["params"] = params
        self.process.stdin.write(json.dumps(request, separators=(",", ":")) + "\n")
        self.process.stdin.flush()
        deadline = time.monotonic() + self.timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise MCPInspectionError(f"timeout waiting for response to {method}")
            try:
                line = self.lines.get(timeout=remaining)
            except queue.Empty as exc:
                raise MCPInspectionError(f"timeout waiting for response to {method}") from exc
            if line is None:
                raise MCPInspectionError(f"server exited before replying to {method} (exit code {self.process.poll()})")
            try:
                response = json.loads(line)
            except json.JSONDecodeError as exc:
                raise MCPInspectionError("server wrote non-JSON data to stdout; stdio is reserved for MCP messages") from exc
            if not isinstance(response, dict) or response.get("jsonrpc") != "2.0":
                raise MCPInspectionError("server emitted an invalid JSON-RPC 2.0 message")
            if response.get("id") != request_id:
                if "id" not in response:
                    continue
                raise MCPInspectionError(f"response id mismatch for {method}")
            if "error" in response:
                raise MCPInspectionError(f"server returned a JSON-RPC error for {method}: {response['error']}")
            if not isinstance(response.get("result"), dict):
                raise MCPInspectionError(f"server response to {method} has no object result")
            return response["result"]

    def notify(self, method: str) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method}, separators=(",", ":")) + "\n")
        self.process.stdin.flush()

    def close(self) -> None:
        if self.process.stdin:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                self.process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=1)
        self.reader_thread.join(timeout=0.5)
        if self.process.stdout:
            self.process.stdout.close()


def inspect_server(command: Sequence[str], timeout: float = 5.0, inherit_env: bool = False) -> dict[str, Any]:
    """Launch the supplied process, inspect metadata only, and clean it up."""
    session = _StdioSession(command, timeout, inherit_env)
    try:
        init = session.request(1, "initialize", {
            "protocolVersion": PROTOCOL_VERSION, "capabilities": {},
            "clientInfo": {"name": "mcp-studio", "version": "0.1.0"},
        })
        version, server_info = init.get("protocolVersion"), init.get("serverInfo")
        if version != PROTOCOL_VERSION:
            raise MCPInspectionError(f"server negotiated unsupported protocol version {version!r}; this MVP pins {PROTOCOL_VERSION}")
        if not isinstance(server_info, dict) or not isinstance(server_info.get("name"), str):
            raise MCPInspectionError("initialize result is missing serverInfo.name")
        capabilities = init.get("capabilities", {})
        if not isinstance(capabilities, dict):
            raise MCPInspectionError("initialize result capabilities must be an object")
        session.notify("notifications/initialized")
        tools = validate_tools(session.request(2, "tools/list", {}))
        return {
            "inspection_status": "passed", "protocol_version": version,
            "server_info": server_info, "capabilities": capabilities,
            "tools_count": len(tools), "tools": tools,
            "tool_execution_performed": False,
            "limitations": ["Legacy initialize handshake only; modern 2026 server/discover negotiation is not implemented.", "Schemas are structurally inspected; tool behavior is not tested."],
        }
    finally:
        session.close()
