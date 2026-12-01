# NAT scan Action

Composite GitHub Action that installs [`nat-engine`](https://pypi.org/project/nat-engine/) from PyPI and runs `nat scan` against an OpenAPI or Swagger spec and a target URL. It writes a JSON report and a SARIF 2.1.0 report.

Use it as `bg-playground/nat-action@v1`. This repository is not listed on the GitHub Marketplace.

The Action installs the engine with `pip install nat-engine`. It does not publish or run a Docker image.

`nat-engine` is a separate Python package with its own license terms. This repository covers only the Action wrapper, which is licensed under MIT.

Questions: [hello@nat-testing.io](mailto:hello@nat-testing.io). Product site: [nat-testing.io](https://nat-testing.io).

## Usage

```yaml
name: NAT scan

on:
  pull_request:
  push:
    branches: [main]

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: bg-playground/nat-action@v1
        with:
          spec: openapi.yaml
          base-url: https://api.example.com
```

The workflow must check out the repository first so the `spec` path can be read.

## Upload SARIF to GitHub Code Scanning

This Action writes a SARIF file. It does not upload it. Add `github/codeql-action/upload-sarif` and the `security-events: write` permission if you want Code Scanning alerts.

```yaml
name: NAT scan

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read
  security-events: write

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - id: nat
        uses: bg-playground/nat-action@v1
        with:
          spec: openapi.yaml
          base-url: https://api.example.com
          fail-on-error: "false"
      - if: always() && steps.nat.outputs.sarif-file != ''
        uses: github/codeql-action/upload-sarif@v3
        with:
          sarif_file: ${{ steps.nat.outputs.sarif-file }}
```

`fail-on-error: "false"` lets the upload step run even when the scan reports test failures. Scan or configuration errors still fail the Action.

## Inputs

| Input | Required | Default | Description |
|---|---|---|---|
| `spec` | yes | | Path to an OpenAPI or Swagger file |
| `base-url` | yes | | Base URL of the API under test |
| `engine-source` | no | `nat-engine` | pip requirement used to install the engine. Pin a version with `nat-engine==1.1.14` |
| `python-version` | no | `3.11` | Python used to install and run the engine |
| `max-tests` | no | `25` | Maximum generated test cases |
| `timeout` | no | `10` | HTTP timeout in seconds |
| `auth-token` | no | | Bearer token for the target API |
| `api-key` | no | | API key for the target API |
| `api-key-header` | no | `X-API-Key` | Header name for `api-key` |
| `fail-on-error` | no | `true` | Fail the step when tests fail |
| `output-dir` | no | runner temp | Report directory |
| `write-sarif` | no | `true` | Write a SARIF 2.1.0 report |

Scan or configuration errors always fail the Action. `fail-on-error` only controls whether test failures (CLI exit 1) fail the step.

## Outputs

`json-file`, `sarif-file`, `total-tests`, `passed`, `failed`, `scan-exit-code`.

The JSON report includes a `suite` summary (`total`, `passed`, `failed`, `errored`). When the report also includes a `results` list, failed and errored tests become SARIF findings. A clean scan, or a report with no `results` list, still writes a valid SARIF file with an empty `results` array.

The current PyPI release, `nat-engine` 1.1.14, writes suite totals in JSON but not a per-test `results` list. In that case the SARIF file is valid but typically has no findings. The Action still fails the job when tests fail if `fail-on-error` is `true`, using the suite totals and the CLI exit code.

## License

MIT. Copyright (C) 2026 John B. Guider. See [LICENSE](LICENSE).
