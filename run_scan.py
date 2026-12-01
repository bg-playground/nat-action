#!/usr/bin/env python3
# Copyright (C) 2026 John B. Guider
# SPDX-License-Identifier: MIT

"""Run ``nat scan``, write JSON and SARIF reports, and set Action outputs.

Exit codes match the NAT CLI where possible:
  0  scan ran and (if fail-on-error is true) no test failures
  1  one or more test failures, and fail-on-error is true
  2  the scan itself failed (no usable report, or CLI exit 2)
  3  configuration error (missing inputs or CLI exit 3)
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Allow importing to_sarif.py from the same directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from to_sarif import convert_file  # noqa: E402


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _write_output(name: str, value: str) -> None:
    output_file = _env("GITHUB_OUTPUT")
    if not output_file:
        print(f"output {name}={value}")
        return
    with open(output_file, "a", encoding="utf-8") as fh:
        if "\n" in value:
            fh.write(f"{name}<<EOF_NAT_OUTPUT\n{value}\nEOF_NAT_OUTPUT\n")
        else:
            fh.write(f"{name}={value}\n")


def _default_output_dir() -> Path:
    raw = _env("NAT_OUTPUT_DIR")
    if raw:
        return Path(raw)
    runner_temp = _env("RUNNER_TEMP")
    if runner_temp:
        return Path(runner_temp) / "nat-output"
    return Path.cwd() / "nat-output"


def main() -> int:
    spec = _env("NAT_SPEC")
    base_url = _env("NAT_BASE_URL")
    if not spec or not base_url:
        print("spec and base-url are required", file=sys.stderr)
        return 3
    if not Path(spec).is_file():
        print(f"OpenAPI spec not found: {spec}", file=sys.stderr)
        return 3

    nat = shutil.which("nat")
    if not nat:
        print("nat CLI not found on PATH. Install nat-engine first.", file=sys.stderr)
        return 3

    output_dir = _default_output_dir()
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "nat-report.json"
    sarif_path = output_dir / "nat-report.sarif"

    cmd = [
        nat,
        "scan",
        "--spec",
        spec,
        "--base-url",
        base_url,
        "--output",
        "json",
        "--output-file",
        str(json_path),
    ]
    max_tests = _env("NAT_MAX_TESTS")
    if max_tests:
        cmd.extend(["--max-tests", max_tests])
    timeout = _env("NAT_TIMEOUT")
    if timeout:
        cmd.extend(["--timeout", timeout])
    auth_token = _env("NAT_AUTH_TOKEN")
    if auth_token:
        cmd.extend(["--auth-token", auth_token])
    api_key = _env("NAT_API_KEY")
    if api_key:
        cmd.extend(["--api-key", api_key])
        header = _env("NAT_API_KEY_HEADER") or "X-API-Key"
        cmd.extend(["--api-key-header", header])

    # Do not print secret values. Show the command with redacted auth flags.
    printable = list(cmd)
    for flag in ("--auth-token", "--api-key"):
        if flag in printable:
            i = printable.index(flag)
            if i + 1 < len(printable):
                printable[i + 1] = "***"
    print("Running:", " ".join(printable), flush=True)

    completed = subprocess.run(cmd, check=False)
    scan_exit = completed.returncode

    if not json_path.is_file() or json_path.stat().st_size == 0:
        print(
            f"NAT scan did not write a JSON report (exit {scan_exit}).",
            file=sys.stderr,
        )
        return 2 if scan_exit in (0, 1) else scan_exit

    write_sarif = _env("NAT_WRITE_SARIF", "true").lower() in {"1", "true", "yes"}
    if write_sarif:
        try:
            convert_file(json_path, sarif_path, engine_version=_env("NAT_ENGINE_VERSION"))
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Failed to write SARIF report: {exc}", file=sys.stderr)
            return 2

    try:
        report = json.loads(json_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"NAT JSON report is not valid JSON: {exc}", file=sys.stderr)
        return 2

    suite = report.get("suite") if isinstance(report, dict) else {}
    if not isinstance(suite, dict):
        suite = {}
    total = int(suite.get("total") or 0)
    passed = int(suite.get("passed") or 0)
    failed = int(suite.get("failed") or 0) + int(suite.get("errored") or 0)

    _write_output("json-file", str(json_path))
    _write_output("sarif-file", str(sarif_path) if write_sarif and sarif_path.is_file() else "")
    _write_output("total-tests", str(total))
    _write_output("passed", str(passed))
    _write_output("failed", str(failed))
    _write_output("scan-exit-code", str(scan_exit))

    print(
        f"NAT scan complete: total={total} passed={passed} failed={failed} "
        f"cli_exit={scan_exit} json={json_path}"
        + (f" sarif={sarif_path}" if write_sarif and sarif_path.is_file() else "")
    )

    fail_on_error = _env("NAT_FAIL_ON_ERROR", "true").lower() in {"1", "true", "yes"}
    if scan_exit in (2, 3) or scan_exit not in (0, 1):
        return scan_exit if scan_exit else 2
    if fail_on_error and (scan_exit == 1 or failed > 0):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
