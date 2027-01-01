# MCP Data Ops Copilot

A unified **Data Platform + AIOps MCP (Model Context Protocol)** server built with `mcp` 2.x (`MCPServer`), DuckDB, and Python 3.12 for read-only operational inspection over `stdio`, alongside agent triage/check scripts.

## Repository Layout

```text
mcp-data-ops-copilot/
├── mcp_unified_server.py       # MCP 2.x stdio server with 4 read-only tools & SQL guardrails
├── crew_mcp_triage.py          # Multi-agent triage workflow integration
├── single_agent_mcp_check.py   # Single-agent MCP connectivity/check script
├── tests/
│   └── test_mcp_tools.py       # pytest suite for read-only DuckDB & guardrail checks
└── .gitignore
