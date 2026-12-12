# LoginGuard

LoginGuard is a Python 3.12 security agent. The official MCP Python SDK serves three read-only tools from `server.py`; `app.py` starts an MCP stdio client, gives Gemini access to those tools, loads `SKILL.md`, and reports risk with supporting evidence and recommended actions. The MCP server reads only the three allowlisted JSON files in `sample_data`.

## Setup

```powershell
uv sync
$env:GEMINI_API_KEY = "your-Gemini-API-key"
```

Never put an API key in source files. `GEMINI_MODEL` optionally selects a model; the default is `gemini-2.5-flash`.

## Demonstrations

Run each command from the `final` directory. Gemini is used when available; use `--offline` for a deterministic rule-based run. If the API key is missing or Gemini fails, the application clearly labels and uses the offline fallback.

```powershell
uv run python app.py --dataset suspicious_logins
uv run python app.py --dataset normal_activity
uv run python app.py --dataset malformed_data
uv run python app.py --dataset suspicious_logins --offline
```

## Test

```powershell
uv run pytest
```

The MCP server can also be run directly with `uv run python server.py`; it speaks stdio and is intended to be launched by an MCP host/client.
