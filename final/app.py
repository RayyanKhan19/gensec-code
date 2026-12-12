"""LoginGuard Gemini agent and command-line entry point."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent
SKILL_PATH = ROOT / "SKILL.md"
MODEL_DEFAULT = "gemini-3.5-flash-lite"
TOOL_NAMES = {"list_sample_datasets", "summarize_logins", "get_login_evidence"}


def _api_key() -> str | None:
    """Read credentials from the supported environment variables only."""
    return os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")


def _model_name() -> str:
    """Return the configured Gemini model or the tested default."""
    return os.getenv("GEMINI_MODEL", "").strip() or MODEL_DEFAULT


def _format_report(report: str, mode: str) -> str:
    """Clearly label live Gemini output separately from offline analysis."""
    if mode == "gemini":
        return f"LIVE GEMINI ANALYSIS\n{report}"
    return report


def _tool_payload(result: Any) -> Any:
    """Convert an MCP result to JSON-compatible data for Gemini and reports."""
    data = getattr(result, "structuredContent", None)
    if data is None:
        data = getattr(result, "structured_content", None)
    if data is not None:
        return data
    texts = [item.text for item in getattr(result, "content", []) if getattr(item, "text", None)]
    if len(texts) == 1:
        try:
            return json.loads(texts[0])
        except json.JSONDecodeError:
            return {"text": texts[0]}
    return {"content": texts}


def _gemini_tools(mcp_tools: list[Any]) -> list[Any]:
    """Translate discovered MCP JSON schemas into Gemini function declarations."""
    from google.genai import types

    def normalize_schema(schema: Any) -> Any:
        if isinstance(schema, list):
            return [normalize_schema(item) for item in schema]
        if not isinstance(schema, dict):
            return schema
        converted = {key: normalize_schema(value) for key, value in schema.items()}
        if isinstance(converted.get("type"), str):
            converted["type"] = converted["type"].upper()
        return converted

    declarations = []
    for tool in mcp_tools:
        if tool.name not in TOOL_NAMES:
            continue
        schema = normalize_schema(getattr(tool, "inputSchema", {}) or {})
        schema.setdefault("type", "OBJECT")
        declarations.append(
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description or tool.name,
                parameters=types.Schema.model_validate(schema),
            )
        )
    if not declarations:
        raise RuntimeError("The MCP server did not expose any LoginGuard tools")
    return [types.Tool(function_declarations=declarations)]


def _offline_report(dataset_id: str, tool_results: dict[str, Any]) -> str:
    """Assess the dataset with transparent thresholds and include MCP evidence."""
    summary = tool_results.get("summarize_logins", {})
    by_ip = summary.get("by_ip", {})
    suspicious_ips: list[tuple[str, int, int]] = []
    high_risk_ips: set[str] = set()
    for ip, counts in by_ip.items():
        failed, successful = counts.get("failed", 0), counts.get("successful", 0)
        if failed >= 3:
            suspicious_ips.append((ip, failed, successful))
            failures_seen = 0
            for event in tool_results.get(f"evidence:{ip}", {}).get("evidence", []):
                if event.get("success") is False:
                    failures_seen += 1
                elif event.get("success") is True and failures_seen >= 3:
                    high_risk_ips.add(ip)
                    break

    suspicious_ips.sort(key=lambda item: (-item[1], item[0]))
    risk = "HIGH" if high_risk_ips else (
        "MEDIUM" if suspicious_ips else "LOW"
    )
    evidence_by_ip = {
        ip: tool_results.get(f"evidence:{ip}", {}).get("evidence", [])
        for ip, _, _ in suspicious_ips
    }
    recommendations = {
        "HIGH": [
            "Review the successful session and confirm it belongs to the account owner.",
            "Revoke suspicious sessions, reset the affected credentials, and require MFA.",
            "Temporarily rate-limit or block the source IP while checking for related activity.",
        ],
        "MEDIUM": [
            "Monitor the source IP and affected accounts for additional failures or successful logins.",
            "Apply rate limiting and verify MFA is enabled for affected accounts.",
        ],
        "LOW": ["No response is indicated by these sample records; continue routine monitoring."],
    }[risk]

    return "\n".join(
        [
            "OFFLINE RULE-BASED FALLBACK (Gemini unavailable or --offline was selected)",
            f"Dataset: {dataset_id}",
            f"Risk: {risk}",
            "Rule: HIGH when an IP has at least 3 failed logins followed by a success; "
            "otherwise MEDIUM for at least 3 failures; otherwise LOW.",
            f"Valid records: {summary.get('valid_records', 0)}; malformed records skipped: "
            f"{summary.get('malformed_records', 0)}.",
            "Suspicious source IPs: "
            + (", ".join(f"{ip} ({failed} failed, {success} successful)" for ip, failed, success in suspicious_ips)
               if suspicious_ips else "none detected"),
            "Supporting timestamped evidence:\n"
            + (json.dumps(evidence_by_ip, indent=2) if evidence_by_ip else "No suspicious-IP evidence."),
            "Defensive recommendations:\n" + "\n".join(f"- {item}" for item in recommendations),
        ]
    )


async def investigate(dataset_id: str, offline: bool = False) -> tuple[str, str]:
    """Use Gemini with MCP-dispatched tools, or explicitly labeled local rules."""
    skill = SKILL_PATH.read_text(encoding="utf-8")
    params = StdioServerParameters(
        command=sys.executable,
        args=["-u", str(ROOT / "server.py")],
        cwd=str(ROOT),
    )

    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            discovered = await session.list_tools()
            mcp_tools = [tool for tool in discovered.tools if tool.name in TOOL_NAMES]
            if {tool.name for tool in mcp_tools} != TOOL_NAMES:
                raise RuntimeError("The MCP server is missing one or more required LoginGuard tools")

            results: dict[str, Any] = {}

            async def call_mcp_tool(name: str, arguments: dict[str, Any]) -> Any:
                if name not in TOOL_NAMES:
                    raise ValueError(f"Tool is not allowed: {name}")
                response = await session.call_tool(name, arguments)
                if getattr(response, "isError", False):
                    raise RuntimeError(f"MCP tool {name} failed: {_tool_payload(response)}")
                payload = _tool_payload(response)
                results[f"evidence:{arguments.get('ip_address', '')}" if name == "get_login_evidence" else name] = payload
                return payload

            api_key = _api_key()
            if offline or not api_key:
                await call_mcp_tool("list_sample_datasets", {})
                await call_mcp_tool("summarize_logins", {"dataset_id": dataset_id})
                counts = results["summarize_logins"].get("by_ip", {})
                targets = [ip for ip, row in counts.items() if row.get("failed", 0) >= 3]
                for ip in targets:
                    await call_mcp_tool("get_login_evidence", {"dataset_id": dataset_id, "ip_address": ip})
                return _offline_report(dataset_id, results), "offline"

            try:
                from google import genai
                from google.genai import types

                client = genai.Client(api_key=api_key)
                history: list[Any] = [types.Content(role="user", parts=[types.Part.from_text(
                    text=f"Investigate dataset '{dataset_id}'. Use the MCP tools to discover and inspect "
                    "the dataset and retrieve timestamped evidence for suspicious IPs. Follow the supplied "
                    "LoginGuard skill. Finish with risk exactly LOW, MEDIUM, or HIGH, evidence, and "
                    "defensive recommendations. Do not infer facts absent from tool results."
                )])]
                config = types.GenerateContentConfig(
                    system_instruction=skill,
                    tools=_gemini_tools(mcp_tools),
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                )
                for _ in range(8):
                    response = client.models.generate_content(
                        model=_model_name(), contents=history, config=config
                    )
                    candidate = response.candidates[0].content if response.candidates else None
                    if candidate is None:
                        raise RuntimeError("Gemini returned no response candidate")
                    history.append(candidate)
                    function_calls = [part.function_call for part in candidate.parts if getattr(part, "function_call", None)]
                    if not function_calls:
                        if "summarize_logins" not in results:
                            raise RuntimeError("Gemini finished without analyzing the dataset through MCP")
                        answer = response.text or "Gemini returned no report text."
                        return answer, "gemini"
                    function_responses = []
                    for function_call in function_calls:
                        name = function_call.name
                        arguments = dict(function_call.args or {})
                        try:
                            payload = await call_mcp_tool(name, arguments)
                            function_responses.append(types.Part.from_function_response(name=name, response={"result": payload}))
                        except Exception as exc:
                            function_responses.append(types.Part.from_function_response(name=name, response={"error": str(exc)}))
                    history.append(types.Content(role="user", parts=function_responses))
                raise RuntimeError("Gemini exceeded the 8-round tool-call limit")
            except Exception as exc:
                await call_mcp_tool("list_sample_datasets", {})
                await call_mcp_tool("summarize_logins", {"dataset_id": dataset_id})
                counts = results["summarize_logins"].get("by_ip", {})
                targets = [ip for ip, row in counts.items() if row.get("failed", 0) >= 3]
                for ip in targets:
                    await call_mcp_tool("get_login_evidence", {"dataset_id": dataset_id, "ip_address": ip})
                report = _offline_report(dataset_id, results)
                return (
                    f"{report}\nFallback reason: Gemini request failed ({type(exc).__name__}); "
                    "error details withheld to protect credentials.",
                    "offline",
                )


def main() -> None:
    """Parse CLI options and print an investigation report."""
    parser = argparse.ArgumentParser(description="Investigate LoginGuard sample login activity")
    parser.add_argument("--dataset", choices=("normal_activity", "suspicious_logins", "malformed_data"),
                        default="suspicious_logins")
    parser.add_argument("--offline", action="store_true", help="Use the labeled local rule-based fallback")
    args = parser.parse_args()
    report, mode = asyncio.run(investigate(args.dataset, offline=args.offline))
    print(_format_report(report, mode))


if __name__ == "__main__":
    main()
