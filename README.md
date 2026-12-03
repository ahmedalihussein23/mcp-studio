# MCP Studio

MCP Studio is a local, read-only command-line inspector for Model Context Protocol servers using stdio and the `2025-11-25` initialize handshake. It starts a command you supply, negotiates protocol metadata, requests `tools/list`, checks basic input-schema structure, and writes a JSON report. It never calls a tool.

## Problem

Developers need to inspect what a local MCP server advertises before connecting it to an agent. A metadata-only preflight can reveal malformed tool lists and protocol framing issues without running tools or sending application data.

## Install

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install .
```

## Quick start

Review the command and dependencies before running, then explicitly confirm execution with `--yes`:

```bash
mcp-studio inspect --yes -- python path/to/server.py
mcp-studio inspect --timeout 10 --output report.json --yes -- node server.js
mcp-studio inspect --yes -- python examples/fixture_server.py
```

The command launches the executable and arguments after `--`; it does not invoke a shell. Stderr is discarded so MCP stdout stays parseable. By default, the child receives a small environment allowlist. `--inherit-env` passes all parent environment variables, which can expose credentials to the child.

## What is inspected

- JSON-RPC 2.0 `initialize` handshake pinned to `2025-11-25`.
- Server identity and declared capabilities.
- `tools/list` response shape.
- Unique tool names and basic object input schemas.
- Timeouts, malformed stdout, early process exit, and JSON-RPC errors.

No advertised tool is executed. MCP Studio itself sends no prompt, user documents, or API credential.

## Compatibility

| Target | Status |
|---|---|
| Local stdio MCP servers using protocol `2025-11-25` | Implemented and tested with a local fixture server |
| Newer `server/discover` protocol era | Not implemented |
| Streamable HTTP / SSE | Not implemented |
| Full JSON Schema validation | Not implemented; structural checks only |
| MCP Inspector | Different scope: this is a small metadata preflight, not a full protocol workbench or UI replacement |

## Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

Tests launch local Python fixture processes. They make no network calls and do not execute advertised tools.

## Security boundaries

Launching an MCP server executes local code. Review the command, source, and dependencies first; do not run an untrusted executable. This tool avoids shell interpretation and does not call tools, but it is not a sandbox. `--inherit-env` expands the child process's access to secrets. Timeouts are bounded and an unresponsive process is terminated and then killed if needed.

## Sources

- [MCP stdio transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports#stdio)
- [MCP lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)
- [Current SDK protocol-version differences](https://ts.sdk.modelcontextprotocol.io/v2/protocol-versions)

The current SDK documentation describes a newer 2026 protocol era using `server/discover`; this MVP reports that era as unsupported instead of claiming compatibility.

## License

MIT. See [LICENSE](LICENSE).
