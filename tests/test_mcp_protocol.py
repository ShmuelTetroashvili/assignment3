"""Tests for MCP tool/prompt registration, safety boundaries, and stdio JSON-RPC."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys

from pr_coordinator.server import mcp

EXPECTED_TOOLS = {
    "search_emails",
    "read_email",
    "find_press_inquiries",
    "create_draft",
    "list_events",
    "find_free_slots",
    "create_event",
}


class TestMcpRegistration:
    def test_server_name_tools_and_prompt(self) -> None:
        assert mcp.name == "pr-coordinator"
        tools = asyncio.run(mcp.list_tools())
        names = {tool.name for tool in tools}
        assert names == EXPECTED_TOOLS
        for tool in tools:
            assert tool.description and len(tool.description.strip()) > 20
            assert "delete" not in tool.name.lower()
            assert "send" not in tool.name.lower()

        prompts = asyncio.run(mcp.list_prompts())
        assert {prompt.name for prompt in prompts} == {"pr_inbox_triage"}

        resources = asyncio.run(mcp.list_resources())
        assert {str(res.uri) for res in resources} == {"pr://guidelines"}

        prompt_result = asyncio.run(mcp.get_prompt("pr_inbox_triage", {"days_back": 7}))
        assert "pr://guidelines" in prompt_result.messages[0].content.text

    def test_stdio_handshake_tools_prompts_resources_and_error_call(self) -> None:
        env = {**os.environ, "GOOGLE_PRIVATE_DIR": ""}
        proc = subprocess.Popen(
            [sys.executable, "-m", "pr_coordinator"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        assert proc.stdin is not None and proc.stdout is not None

        def _send(msg: dict) -> None:
            proc.stdin.write(json.dumps(msg) + "\n")
            proc.stdin.flush()

        def _read_by_id(target_id: int) -> dict:
            for _ in range(10):
                line = proc.stdout.readline()
                assert line, "Server closed stdout unexpectedly."
                parsed = json.loads(line)
                if parsed.get("id") == target_id:
                    return parsed
            raise AssertionError(f"Did not receive response for id={target_id}")

        try:
            _send(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "pytest-client", "version": "1.0.0"},
                    },
                }
            )
            init_resp = _read_by_id(1)
            assert init_resp["result"]["serverInfo"]["name"] == "pr-coordinator"

            _send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            _send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
            assert {t["name"] for t in _read_by_id(2)["result"]["tools"]} == EXPECTED_TOOLS

            _send({"jsonrpc": "2.0", "id": 3, "method": "prompts/list", "params": {}})
            assert {p["name"] for p in _read_by_id(3)["result"]["prompts"]} == {"pr_inbox_triage"}

            _send({"jsonrpc": "2.0", "id": 4, "method": "resources/list", "params": {}})
            assert {r["uri"] for r in _read_by_id(4)["result"]["resources"]} == {"pr://guidelines"}

            _send({"jsonrpc": "2.0", "id": 5, "method": "resources/read", "params": {"uri": "pr://guidelines"}})
            contents = _read_by_id(5)["result"]["contents"]
            assert contents and contents[0]["uri"] == "pr://guidelines"
            assert "Embargo" in contents[0]["text"]

            _send(
                {
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "tools/call",
                    "params": {
                        "name": "create_draft",
                        "arguments": {"to": "bad-email", "subject": "Hi", "body": "Body"},
                    },
                }
            )
            call_resp = _read_by_id(6)
            assert call_resp["result"]["isError"] is True
        finally:
            proc.stdin.close()
            proc.wait(timeout=10)
        assert proc.returncode == 0
