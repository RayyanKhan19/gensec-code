"""Tests for LoginGuard MCP tools, agent fallback, and input validation."""

import asyncio
from types import SimpleNamespace

import pytest

import app
import server


def test_lists_only_bundled_datasets():
    assert {row["dataset_id"] for row in server.list_sample_datasets()} == set(server.DATASETS)


def test_suspicious_summary_counts_by_ip_and_user():
    result = server.summarize_logins("suspicious_logins")
    assert result["by_ip"]["203.0.113.77"] == {"successful": 1, "failed": 5}
    assert result["by_username"]["admin"] == {"successful": 1, "failed": 4}
    assert result["malformed_records"] == 0


def test_evidence_is_timestamped_and_ordered():
    result = server.get_login_evidence("suspicious_logins", "203.0.113.77")
    assert len(result["evidence"]) == 6
    assert result["evidence"] == sorted(result["evidence"], key=lambda row: row["timestamp"])


def test_malformed_rows_are_skipped_and_counted():
    result = server.summarize_logins("malformed_data")
    assert result["valid_records"] == 1
    assert result["malformed_records"] == 5


@pytest.mark.parametrize("dataset_id", ["../README.md", "unknown", ""])
def test_rejects_unlisted_dataset_ids(dataset_id):
    with pytest.raises(ValueError):
        server.summarize_logins(dataset_id)


def test_rejects_invalid_ip():
    with pytest.raises(ValueError):
        server.get_login_evidence("normal_activity", "999.2.3.4")


@pytest.mark.parametrize(
    ("dataset_id", "expected_risk", "malformed"),
    [("suspicious_logins", "HIGH", 0), ("normal_activity", "LOW", 0), ("malformed_data", "LOW", 5)],
)
def test_offline_agent_uses_stdio_mcp_tools(dataset_id, expected_risk, malformed):
    report, mode = asyncio.run(app.investigate(dataset_id, offline=True))
    assert mode == "offline"
    assert "OFFLINE RULE-BASED FALLBACK" in report
    assert f"Risk: {expected_risk}" in report
    assert f"malformed records skipped: {malformed}" in report


def test_offline_fallback_identifies_suspicious_ip_and_evidence():
    summary = server.summarize_logins("suspicious_logins")
    evidence = server.get_login_evidence("suspicious_logins", "203.0.113.77")
    report = app._offline_report("suspicious_logins", {
        "summarize_logins": summary,
        "evidence:203.0.113.77": evidence,
    })
    assert "203.0.113.77 (5 failed, 1 successful)" in report
    assert "Defensive recommendations:" in report
    assert "2026-11-02T02:15:02Z" in report


def test_missing_gemini_key_selects_labeled_fallback(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    report, mode = asyncio.run(app.investigate("normal_activity"))
    assert mode == "offline"
    assert "OFFLINE RULE-BASED FALLBACK" in report


def test_supported_api_key_environment_variables(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "google-test-secret")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-secret")
    assert app._api_key() == "google-test-secret"
    monkeypatch.delenv("GOOGLE_API_KEY")
    assert app._api_key() == "gemini-test-secret"


def test_model_default_and_environment_override(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert app._model_name() == "gemini-3.5-flash-lite"
    monkeypatch.setenv("GEMINI_MODEL", "custom-gemini-model")
    assert app._model_name() == "custom-gemini-model"


def test_live_and_offline_reports_have_distinct_labels():
    assert app._format_report("Risk: LOW", "gemini").startswith("LIVE GEMINI ANALYSIS")
    assert app._format_report("OFFLINE RULE-BASED FALLBACK", "offline").startswith(
        "OFFLINE RULE-BASED FALLBACK"
    )


def test_mcp_schemas_convert_to_gemini_declarations():
    tools = [
        SimpleNamespace(name="summarize_logins", description="Summarize login counts.", inputSchema={
            "type": "object",
            "properties": {"dataset_id": {"type": "string", "enum": ["normal_activity"]}},
            "required": ["dataset_id"],
        })
    ]
    declarations = app._gemini_tools(tools)
    assert declarations[0].function_declarations[0].name == "summarize_logins"
