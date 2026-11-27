"""Tests for MCP tool registration, safety boundaries, and stdio JSON-RPC handshake."""

from __future__ import annotations

import asyncio
import json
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
    def test_server_name_and_exact_tool_set(self) -> None:
        assert mcp.name == "pr-coordinator"
        tools = asyncio.run(mcp.list_tools())
        names = {tool.name for tool in tools}
        assert names == EXPECTED_TOOLS

        for tool in tools:
            assert tool.description and len(tool.description.strip()) > 20
            # Ensure no send or delete tools are advertised.
            assert "delete" not in tool.name.lower()
            assert "send" not in tool.name.lower()

    def test_stdio_initialize_and_tools_list(self) -> None:
        init_req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "pytest-client", "version": "1.0.0"},
            },
        }
        initialized_notif = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        list_req = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
        payload = "\n".join(json.dumps(m) for m in (init_req, initialized_notif, list_req)) + "\n"

        proc = subprocess.run(
            [sys.executable, "-m", "pr_coordinator"],
            input=payload,
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr

        responses = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        by_id = {msg["id"]: msg for msg in responses if "id" in msg}
        assert 1 in by_id and 2 in by_id
        assert by_id[1]["result"]["serverInfo"]["name"] == "pr-coordinator"
        tool_names = {t["name"] for t in by_id[2]["result"]["tools"]}
        assert tool_names == EXPECTED_TOOLS
