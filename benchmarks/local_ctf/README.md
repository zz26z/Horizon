# Local CTF Benchmark

Self-contained, offline CTF cases for validating the single-solver pipeline.
Every case has a deterministic answer in `private/expected_flag.txt`, which the
solver must never see.

## Layout

```text
cases/<id>/
  challenge.json
  public/          # solver-visible artifacts
  private/         # evaluator-only answer
```

## Run

```bash
UV_NO_CACHE=1 uv run python -m benchmarks.local_ctf.runner --case crypto-xor-01
UV_NO_CACHE=1 uv run python -m benchmarks.local_ctf.runner --category crypto
```

Live runs require `DEEPSEEK_API_KEY` and are never triggered by the default
`pytest` run. The explicit live smoke test is:

```bash
UV_NO_CACHE=1 uv run python -m benchmarks.local_ctf.deepseek_smoke
```
