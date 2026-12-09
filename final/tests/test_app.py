"""Tests for LoginGuard's dataset tools and input validation."""

import pytest

import app


def test_lists_only_bundled_datasets():
    assert {row["dataset_id"] for row in app.list_sample_datasets()} == set(app.DATASETS)


def test_suspicious_summary_counts_by_ip_and_user():
    result = app.summarize_logins("suspicious_logins")
    assert result["by_ip"]["203.0.113.77"] == {"successful": 1, "failed": 5}
    assert result["by_username"]["admin"] == {"successful": 1, "failed": 4}
    assert result["malformed_records"] == 0


def test_evidence_is_timestamped_and_ordered():
    result = app.get_login_evidence("suspicious_logins", "203.0.113.77")
    assert len(result["evidence"]) == 6
    assert result["evidence"] == sorted(result["evidence"], key=lambda row: row["timestamp"])


def test_malformed_rows_are_skipped_and_counted():
    result = app.summarize_logins("malformed_data")
    assert result["valid_records"] == 1
    assert result["malformed_records"] == 5


@pytest.mark.parametrize("dataset_id", ["../README.md", "unknown", ""])
def test_rejects_unlisted_dataset_ids(dataset_id):
    with pytest.raises(ValueError):
        app.summarize_logins(dataset_id)


def test_rejects_invalid_ip():
    with pytest.raises(ValueError):
        app.get_login_evidence("normal_activity", "999.2.3.4")
