# DeepSeek + Local Benchmark Report

## Git

- branch: `mvp/deepseek-benchmark`
- starting commit: `fdfdbbf docs: record local mvp validation results`
- working tree: clean
- new commits:
  - `1467574 feat: add deepseek model provider`
  - `9919600 feat: add local ctf benchmark suite`
  - `c6acb4a feat: add benchmark budgets and metrics`

## DeepSeek

- model: `deepseek-v4-flash` (default), `deepseek-v4-pro` also accepted
- base URL: `https://api.deepseek.com` (default)
- live smoke: SKIPPED - `DEEPSEEK_API_KEY` is not present
- live benchmark: not run (same reason)

No API key was written to source, fixtures, tests, traces, docs, or Git.

## Benchmark Cases

The suite contains 8 self-contained, offline cases:

| id | category | difficulty | live status |
|----|----------|------------|-------------|
| crypto-xor-01 | crypto | easy | not run |
| crypto-rsa-small-01 | crypto | easy | not run |
| web-parameter-01 | web | easy | not run |
| web-cookie-01 | web | easy | not run |
| misc-archive-01 | misc | easy | not run |
| misc-encoding-01 | misc | easy | not run |
| general-log-parser-01 | general | easy | not run |
| general-data-transform-01 | general | easy | not run |

Live status is `not run` because the live smoke precondition
(`DEEPSEEK_API_KEY`) was not met. The benchmark infrastructure itself was
validated offline with `StubProvider`.

## Metrics

Live metrics are unavailable because the live benchmark did not run.

Offline validation result for `crypto-xor-01` using `StubProvider`:

- model calls: 2
- tool calls: 1
- input/output/total tokens: 0 (stub)
- status: `solved`
- submission attempts: 1
- success: true

Token metrics and optional cost calculation are implemented and tested;
`estimated_cost` is `null` unless the optional price environment variables are
set.

## Failures

- Live benchmark: not attempted, so no challenge-level failures were recorded.
- Offline tests: 0 failed.

## Technical Debt

- Web challenge services run in-process and bind to `127.0.0.1` instead of a
  dedicated Docker network. This keeps the first version simple, but Docker
  sandbox networking for web cases should be revisited later.
- `DockerMvpSandbox` web reachability through `host.docker.internal` was not
  exercised because live runs were skipped.
- The DeepSeek provider uses a strict JSON action protocol rather than native
  tool calling; the model must follow the JSON contract.
- pwntools remains omitted from the lightweight sandbox image.
- Temperature is fixed to `0` for reproducibility; no user override is exposed
  yet.
