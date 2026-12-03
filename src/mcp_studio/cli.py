"""Command-line entry point for MCP Studio."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .inspector import MCPInspectionError, inspect_server


def main() -> None:
    parser = argparse.ArgumentParser(prog="mcp-studio", description="Read-only inspection of a user-specified local MCP stdio server.")
    sub = parser.add_subparsers(dest="action", required=True)
    inspect = sub.add_parser("inspect", help="negotiate metadata and list tool schemas; calls no tools")
    inspect.add_argument("--timeout", type=float, default=5.0)
    inspect.add_argument("--output", help="write report JSON to a file")
    inspect.add_argument("--inherit-env", action="store_true", help="pass the full parent environment to the child")
    inspect.add_argument("--yes", action="store_true", help="confirm execution of the local command you supplied")
    inspect.add_argument("command", nargs=argparse.REMAINDER, help="program and args after --")
    args = parser.parse_args()
    command = args.command[1:] if args.command and args.command[0] == "--" else args.command
    if not args.yes:
        parser.error("launching a local server executes its command; inspect it first, then pass --yes to confirm")
    if not command:
        parser.error("provide a command after --, for example: mcp-studio inspect --yes -- python server.py")
    try:
        report = inspect_server(command, args.timeout, args.inherit_env)
    except (MCPInspectionError, OSError, ValueError) as exc:
        print(f"mcp-studio: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)


if __name__ == "__main__":
    main()
