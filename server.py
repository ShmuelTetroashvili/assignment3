"""Root entrypoint for running the pr-coordinator MCP server with `uv run server.py`."""

from pr_coordinator.server import main

if __name__ == "__main__":
    main()
