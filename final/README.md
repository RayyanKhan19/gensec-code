# LoginGuard

LoginGuard is a Python 3.12 security agent. The official MCP Python SDK serves three read-only tools from `server.py`; `app.py` starts an MCP stdio client, gives Gemini access to those tools, loads `SKILL.md`, and reports risk with supporting evidence and recommended actions. The MCP server reads only the three allowlisted JSON files in `sample_data`.

## Setup

```powershell
uv sync
$env:GOOGLE_API_KEY = "your-Gemini-API-key"
```

Set either `GOOGLE_API_KEY` or `GEMINI_API_KEY`; if both are set, `GOOGLE_API_KEY` takes precedence. Never put a key in source files. `GEMINI_MODEL` optionally overrides the default model, `gemini-3.5-flash-lite`.

## Demonstrations

Run each command from the `final` directory. Successful model output is labeled `LIVE GEMINI ANALYSIS`. Use `--offline` for a deterministic rule-based run, labeled `OFFLINE RULE-BASED FALLBACK`. If neither API key is configured or a Gemini request fails, the application uses the labeled offline fallback; error details are withheld to protect credentials.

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
