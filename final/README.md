# LoginGuard (stage 1)

LoginGuard is a Python 3.12 MCP server built with the official MCP Python SDK. It exposes tools to list the bundled synthetic datasets, summarize successful and failed logins by IP and username, and retrieve timestamped evidence for an IP.

## Run

```powershell
uv sync
uv run python app.py
```

The server uses MCP stdio transport. It reads only the three JSON files in `sample_data`; callers select an allowlisted dataset ID, never a path. Malformed rows are skipped and counted in analysis results.

## Test

```powershell
uv run pytest
```
