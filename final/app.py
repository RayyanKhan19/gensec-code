"""LoginGuard MCP server for analyzing bundled synthetic login logs.

The server only reads the JSON files listed in ``DATASETS`` under
``sample_data``. Tool callers cannot supply filesystem paths.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP


DATA_DIR = Path(__file__).resolve().parent / "sample_data"
DATASETS = {
    "normal_activity": {"file": "normal_activity.json", "description": "Routine successful and occasional failed logins."},
    "suspicious_logins": {"file": "suspicious_logins.json", "description": "Repeated failures from one IP followed by a success."},
    "malformed_data": {"file": "malformed_data.json", "description": "Mixed valid and malformed records for error handling."},
}
_IPV4 = re.compile(r"^(?:[0-9]{1,3}\.){3}[0-9]{1,3}$")
mcp = FastMCP("LoginGuard")


def _validate_dataset_id(dataset_id: str) -> str:
    """Validate and return an allowlisted dataset identifier."""
    if not isinstance(dataset_id, str) or dataset_id not in DATASETS:
        raise ValueError(f"Unknown dataset_id; choose one of: {', '.join(DATASETS)}")
    return dataset_id


def _load_records(dataset_id: str) -> list[Any]:
    """Load one bundled JSON dataset, translating file and JSON errors."""
    dataset_id = _validate_dataset_id(dataset_id)
    path = DATA_DIR / DATASETS[dataset_id]["file"]
    try:
        with path.open(encoding="utf-8") as source:
            payload = json.load(source)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not read dataset '{dataset_id}': {exc}") from exc
    if not isinstance(payload, list):
        raise RuntimeError(f"Dataset '{dataset_id}' must contain a JSON array")
    return payload


def _valid_record(record: Any) -> bool:
    """Return whether a record has the required login fields and types."""
    if not isinstance(record, dict):
        return False
    timestamp, ip, username, success = (record.get(k) for k in ("timestamp", "ip", "username", "success"))
    if not isinstance(timestamp, str) or not isinstance(ip, str) or not isinstance(username, str):
        return False
    if not username.strip() or not isinstance(success, bool) or not _IPV4.fullmatch(ip):
        return False
    try:
        datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return False
    return all(0 <= int(part) <= 255 for part in ip.split("."))


def _valid_records(dataset_id: str) -> tuple[list[dict[str, Any]], int]:
    """Return well-formed records and the number of skipped malformed rows."""
    rows = _load_records(dataset_id)
    good = [row for row in rows if _valid_record(row)]
    return good, len(rows) - len(good)


@mcp.tool()
def list_sample_datasets() -> list[dict[str, str]]:
    """List the synthetic login datasets available to LoginGuard."""
    return [
        {"dataset_id": dataset_id, "description": metadata["description"]}
        for dataset_id, metadata in DATASETS.items()
    ]


@mcp.tool()
def summarize_logins(dataset_id: str) -> dict[str, Any]:
    """Count successful and failed logins grouped by IP address and username.

    Malformed rows are excluded and reported in ``malformed_records``.
    """
    records, malformed = _valid_records(dataset_id)
    by_ip: dict[str, dict[str, int]] = {}
    by_username: dict[str, dict[str, int]] = {}
    for row in records:
        outcome = "successful" if row["success"] else "failed"
        for groups, key in ((by_ip, row["ip"]), (by_username, row["username"])):
            counts = groups.setdefault(key, {"successful": 0, "failed": 0})
            counts[outcome] += 1
    return {
        "dataset_id": dataset_id,
        "valid_records": len(records),
        "malformed_records": malformed,
        "by_ip": by_ip,
        "by_username": by_username,
    }


@mcp.tool()
def get_login_evidence(dataset_id: str, ip_address: str) -> dict[str, Any]:
    """Return timestamped valid login records for a selected IPv4 address."""
    if not isinstance(ip_address, str) or not _IPV4.fullmatch(ip_address) or not all(
        0 <= int(part) <= 255 for part in ip_address.split(".")
    ):
        raise ValueError("ip_address must be a valid IPv4 address")
    records, malformed = _valid_records(dataset_id)
    evidence = sorted(
        (row for row in records if row["ip"] == ip_address),
        key=lambda row: row["timestamp"],
    )
    return {
        "dataset_id": dataset_id,
        "ip_address": ip_address,
        "evidence": evidence,
        "malformed_records": malformed,
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
