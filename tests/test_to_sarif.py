# Copyright (C) 2026 John B. Guider
# SPDX-License-Identifier: MIT

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ACTION_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ACTION_DIR))

from to_sarif import convert_file, to_sarif, validate_sarif  # noqa: E402


def _report(**overrides):
    data = {
        "suite": {
            "name": "NAT scan: fixture",
            "total": 3,
            "passed": 2,
            "failed": 1,
            "errored": 0,
            "pass_rate": 0.6667,
        },
        "spec": "fixture/openapi.yaml",
        "base_url": "http://127.0.0.1:18765",
        "results": [
            {
                "test_case_id": "t-pass",
                "target": "GET /health",
                "passed": True,
                "status": "passed",
                "error": None,
                "execution_time_ms": 12.0,
                "expected_behavior": "200",
            },
            {
                "test_case_id": "t-fail",
                "target": "POST /items",
                "passed": False,
                "status": "failed",
                "error": "expected 201, got 400",
                "execution_time_ms": 20.0,
                "expected_behavior": "201 created",
            },
            {
                "test_case_id": "t-pass-2",
                "target": "GET /items",
                "passed": True,
                "status": "passed",
            },
        ],
    }
    data.update(overrides)
    return data


def test_to_sarif_includes_only_failures():
    document = to_sarif(_report())
    validate_sarif(document)
    results = document["runs"][0]["results"]
    assert len(results) == 1
    assert results[0]["ruleId"] == "nat-scan-failure"
    assert results[0]["level"] == "error"
    assert "POST /items" in results[0]["message"]["text"]
    assert results[0]["locations"][0]["logicalLocations"][0]["fullyQualifiedName"] == "POST /items"


def test_to_sarif_includes_errors():
    report = _report(
        suite={"total": 1, "passed": 0, "failed": 0, "errored": 1, "pass_rate": 0.0},
        results=[
            {
                "test_case_id": "t-err",
                "target": "GET /items/1",
                "passed": False,
                "status": "error",
                "error": "connection reset",
            }
        ],
    )
    document = to_sarif(report)
    results = document["runs"][0]["results"]
    assert len(results) == 1
    assert results[0]["ruleId"] == "nat-scan-error"


def test_clean_scan_writes_empty_results():
    document = to_sarif(
        _report(
            suite={"total": 2, "passed": 2, "failed": 0, "errored": 0, "pass_rate": 1.0},
            results=[
                {"target": "GET /health", "passed": True, "status": "passed"},
                {"target": "GET /items", "passed": True, "status": "passed"},
            ],
        )
    )
    validate_sarif(document)
    assert document["runs"][0]["results"] == []


def test_report_without_results_is_still_valid_sarif():
    document = to_sarif(
        {
            "suite": {"total": 4, "passed": 4, "failed": 0, "errored": 0},
            "spec": "spec.yaml",
            "base_url": "http://example.test",
        }
    )
    validate_sarif(document)
    assert document["runs"][0]["results"] == []
    assert document["runs"][0]["invocations"][0]["properties"]["suite"]["total"] == 4


def test_suite_only_report_matches_nat_engine_1_1_14():
    """PyPI nat-engine 1.1.14 JSON output has suite totals and no results list."""
    document = to_sarif(
        {
            "suite": {
                "name": "NAT scan: fixture/openapi.yaml",
                "total": 8,
                "passed": 8,
                "failed": 0,
                "errored": 0,
                "pass_rate": 1.0,
                "defect_detection_rate": 0.0,
                "avg_execution_time_ms": 11.58,
            },
            "spec": "fixture/openapi.yaml",
            "base_url": "http://127.0.0.1:18765",
            "llm_cases_generated": 0,
        }
    )
    validate_sarif(document)
    assert document["runs"][0]["results"] == []
    assert document["runs"][0]["invocations"][0]["properties"]["suite"]["total"] == 8


def test_convert_file(tmp_path: Path):
    src = tmp_path / "nat-report.json"
    dest = tmp_path / "out" / "nat-report.sarif"
    src.write_text(json.dumps(_report()), encoding="utf-8")
    document = convert_file(src, dest, engine_version="1.1.14")
    written = json.loads(dest.read_text(encoding="utf-8"))
    assert written == document
    assert written["runs"][0]["tool"]["driver"]["version"] == "1.1.14"
    assert written["version"] == "2.1.0"


def test_validate_rejects_empty_document():
    with pytest.raises(ValueError):
        validate_sarif({"version": "2.1.0"})
