#!/usr/bin/env python3
# Copyright (C) 2026 John B. Guider
# SPDX-License-Identifier: MIT

"""Validate that a NAT scan produced usable JSON and SARIF reports."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from to_sarif import validate_sarif  # noqa: E402


def main() -> int:
    json_file = Path(os.environ.get("JSON_FILE") or (sys.argv[1] if len(sys.argv) > 1 else ""))
    sarif_file = Path(os.environ.get("SARIF_FILE") or (sys.argv[2] if len(sys.argv) > 2 else ""))
    if not json_file.is_file() or json_file.stat().st_size == 0:
        print(f"JSON report missing or empty: {json_file}", file=sys.stderr)
        return 2
    if not sarif_file.is_file() or sarif_file.stat().st_size == 0:
        print(f"SARIF report missing or empty: {sarif_file}", file=sys.stderr)
        return 2

    report = json.loads(json_file.read_text(encoding="utf-8"))
    if not isinstance(report, dict):
        print("JSON report is not an object", file=sys.stderr)
        return 2
    suite = report.get("suite") or {}
    if not isinstance(suite, dict):
        print("JSON report is missing a suite object", file=sys.stderr)
        return 2
    total = int(suite.get("total") or 0)
    if total < 1:
        print(f"scan produced no tests: {suite}", file=sys.stderr)
        return 2
    if "results" in report:
        if not isinstance(report["results"], list):
            print("JSON report results must be a list when present", file=sys.stderr)
            return 2
        if len(report["results"]) != total:
            print(
                f"results length {len(report['results'])} != suite.total {total}",
                file=sys.stderr,
            )
            return 2
        results_note = f"{len(report['results'])} result rows"
    else:
        # nat-engine 1.1.14 JSON output includes suite totals only.
        results_note = "no per-test results list"

    document = json.loads(sarif_file.read_text(encoding="utf-8"))
    validate_sarif(document)
    findings = len(document["runs"][0]["results"])
    print(f"Validated JSON ({total} tests, {results_note}) and SARIF ({findings} findings)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
