#!/usr/bin/env python3
# Copyright (C) 2026 John B. Guider
# SPDX-License-Identifier: MIT

"""Convert a NAT scan JSON report into a SARIF 2.1.0 document.

The converter accepts the JSON produced by ``nat scan --output json`` (a
``suite`` object, optional ``results`` list, ``spec``, and ``base_url``).
Failed and errored results become SARIF results when a ``results`` list is
present. A report with no failures, or a suite-only report with no
``results`` list, still yields a valid SARIF run with an empty ``results``
array.

This module is imported by the Action and is also runnable as a CLI::

    python to_sarif.py --input nat-report.json --output nat-report.sarif
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SARIF_SCHEMA = (
    "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/"
    "master/Schemata/sarif-schema-2.1.0.json"
)
TOOL_NAME = "NAT"
TOOL_INFORMATION_URI = "https://nat-testing.io"
RULE_FAILURE = "nat-scan-failure"
RULE_ERROR = "nat-scan-error"


def _status_of(item: dict[str, Any]) -> str:
    status = str(item.get("status") or "").lower()
    if status:
        return status
    if item.get("error"):
        return "error"
    if item.get("passed") is True:
        return "passed"
    if item.get("passed") is False:
        return "failed"
    return "unknown"


def _findings(report: dict[str, Any]) -> list[dict[str, Any]]:
    results = report.get("results")
    if isinstance(results, list):
        return [item for item in results if isinstance(item, dict)]
    return []


def to_sarif(report: dict[str, Any], *, engine_version: str = "") -> dict[str, Any]:
    """Return a SARIF 2.1.0 document for *report*."""
    suite = report.get("suite") if isinstance(report.get("suite"), dict) else {}
    spec = str(report.get("spec") or "")
    base_url = str(report.get("base_url") or "")
    artifact_uri = spec or "nat-scan"

    sarif_results: list[dict[str, Any]] = []
    for item in _findings(report):
        status = _status_of(item)
        if status not in {"failed", "error", "errored"}:
            continue
        rule_id = RULE_ERROR if status in {"error", "errored"} else RULE_FAILURE
        level = "error"
        target = str(item.get("target") or "unknown-target")
        expected = str(item.get("expected_behavior") or "")
        error = str(item.get("error") or "")
        message_lines = [f"NAT {status} on {target}."]
        if expected:
            message_lines.append(f"Expected: {expected}")
        if error:
            message_lines.append(f"Error: {error}")
        sarif_results.append(
            {
                "ruleId": rule_id,
                "level": level,
                "message": {"text": "\n".join(message_lines)},
                "locations": [
                    {
                        "logicalLocations": [{"fullyQualifiedName": target}],
                        "physicalLocation": {
                            "artifactLocation": {"uri": artifact_uri},
                            "region": {"startLine": 1},
                        },
                    }
                ],
                "properties": {
                    "test_case_id": item.get("test_case_id"),
                    "status": status,
                    "execution_time_ms": item.get("execution_time_ms"),
                },
            }
        )

    driver: dict[str, Any] = {
        "name": TOOL_NAME,
        "informationUri": TOOL_INFORMATION_URI,
        "rules": [
            {
                "id": RULE_FAILURE,
                "shortDescription": {"text": "NAT scan test failure"},
                "fullDescription": {
                    "text": "A generated NAT test did not match the expected API behaviour."
                },
                "defaultConfiguration": {"level": "error"},
            },
            {
                "id": RULE_ERROR,
                "shortDescription": {"text": "NAT scan test error"},
                "fullDescription": {
                    "text": "A generated NAT test errored while contacting the target API."
                },
                "defaultConfiguration": {"level": "error"},
            },
        ],
    }
    if engine_version:
        driver["version"] = engine_version
    elif report.get("engine_version"):
        driver["version"] = str(report["engine_version"])

    invocation: dict[str, Any] = {
        "executionSuccessful": True,
        "properties": {
            "spec": spec,
            "base_url": base_url,
            "suite": suite,
        },
    }

    return {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {"driver": driver},
                "invocations": [invocation],
                "results": sarif_results,
            }
        ],
    }


def validate_sarif(document: dict[str, Any]) -> None:
    """Raise ValueError if *document* is not a usable SARIF 2.1.0 object."""
    if document.get("version") != "2.1.0":
        raise ValueError("SARIF version must be 2.1.0")
    if "$schema" not in document:
        raise ValueError("SARIF document is missing $schema")
    runs = document.get("runs")
    if not isinstance(runs, list) or not runs:
        raise ValueError("SARIF document must contain at least one run")
    run = runs[0]
    if not isinstance(run.get("tool"), dict) or not isinstance(
        run["tool"].get("driver"), dict
    ):
        raise ValueError("SARIF run is missing tool.driver")
    if not isinstance(run.get("results"), list):
        raise ValueError("SARIF run.results must be a list")


def convert_file(input_path: Path, output_path: Path, *, engine_version: str = "") -> dict[str, Any]:
    report = json.loads(input_path.read_text(encoding="utf-8"))
    if not isinstance(report, dict):
        raise ValueError("NAT report must be a JSON object")
    document = to_sarif(report, engine_version=engine_version)
    validate_sarif(document)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert a NAT JSON report to SARIF 2.1.0")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--engine-version", default="")
    args = parser.parse_args(argv)
    try:
        document = convert_file(args.input, args.output, engine_version=args.engine_version)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Failed to convert NAT report to SARIF: {exc}", file=sys.stderr)
        return 2
    n = len(document["runs"][0]["results"])
    print(f"Wrote {args.output} ({n} SARIF result(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
