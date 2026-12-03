import sys
import unittest

from mcp_studio.inspector import MCPInspectionError, inspect_server, validate_tools

SERVER = r'''import json, sys
for line in sys.stdin:
    req=json.loads(line)
    if req.get("method") == "initialize":
        result={"protocolVersion":"2025-11-25","capabilities":{"tools":{}},"serverInfo":{"name":"fixture","version":"1.0"}}
    elif req.get("method") == "tools/list":
        result={"tools":[{"name":"hello","description":"Returns a greeting","inputSchema":{"type":"object","properties":{"name":{"type":"string"}},"required":["name"]}}]}
    else:
        continue
    print(json.dumps({"jsonrpc":"2.0","id":req["id"],"result":result}), flush=True)
'''


class MCPStudioTests(unittest.TestCase):
    def test_handshake_and_tools_list_without_tool_execution(self):
        report = inspect_server([sys.executable, "-c", SERVER], timeout=1)
        self.assertEqual(report["inspection_status"], "passed")
        self.assertEqual(report["tools_count"], 1)
        self.assertFalse(report["tool_execution_performed"])

    def test_rejects_malformed_schema(self):
        with self.assertRaisesRegex(MCPInspectionError, "undeclared fields"):
            validate_tools({"tools": [{"name": "broken", "inputSchema": {"type": "object", "properties": {}, "required": ["x"]}}]})

    def test_times_out_when_server_does_not_reply(self):
        command = [sys.executable, "-c", "import time; time.sleep(5)"]
        with self.assertRaisesRegex(MCPInspectionError, "timeout"):
            inspect_server(command, timeout=0.1)

    def test_rejects_stdout_logs_that_break_protocol_framing(self):
        command = [sys.executable, "-c", "print('debug log', flush=True); import sys; sys.stdin.readline()"]
        with self.assertRaisesRegex(MCPInspectionError, "non-JSON"):
            inspect_server(command, timeout=1)


if __name__ == "__main__":
    unittest.main()
