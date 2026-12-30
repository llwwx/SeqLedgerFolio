<div align="center">

<img src="assets/banner.svg" alt="SeqLedgerFolio · Reconcile per-stream sequence numbers without discarding conflicting retransmissions." width="100%">

**Find where each event stream can resume after gaps or conflicting retries.**

<img src="assets/badges.svg" alt="Python 3.11+, no dependencies, v0.1.0, Ruff 0.17.8, 0BSD" height="22">

**English** · [简体中文](README.zh-CN.md) · [Actions](https://github.com/llwwx/SeqLedgerFolio/actions/workflows/ci.yml)

[Quick start](#quick-start) · [Integration](#integration) · [Input and output](#input-and-output) · [CLI reference](#cli-reference) · [Development](#development)

</div>

**One-minute check** · Python 3.11+ · Run from the checkout · Standard library only

Stream `s` has two different payloads for sequence 1. Stream `t` has 0 and 2 but lacks 1. Both should resume at 1, for different reasons.

```bash
python seqledgerfolio.py examples/resume.json --json
```

[Input](examples/resume.json) → [Full report](examples/resume.report.json) · `REVIEW` · exit `1`.

Reported `summary`

```json
{
  "unique_events": 4,
  "retransmissions": 0,
  "conflicts": 1,
  "missing_events": 2,
  "reordered": 0,
  "out_of_range": 0,
  "contiguous_events": 1
}
```

## Reading a checkpoint

Set `checkpoints: true` and inspect `details.checkpoints`. Starting from each declared first sequence, `contiguous_through` gives the last consecutive sequence with a single consistent payload. It is null when the first item is unresolved. `resume_at` and `reason` are null for a complete stream. The earliest conflict or gap wins, regardless of arrival order.

`contiguous_events` sums the prefix lengths across streams. Matching retransmissions do not inflate this number. Out-of-range events and the independent reordering policy can still trigger review. No events are acknowledged or replayed.

## Why SeqLedgerFolio?

- Retransmission hides a conflict.
- A sequence number is missing.
- Late arrival looks like data loss.

<img src="assets/concept.svg" alt="Compare clean and flagged examples · missing_events" width="100%">

## Quick start

Run the script directly from the checkout with **Python 3.11+**. The runtime uses only the standard library.

```bash
python seqledgerfolio.py examples/clean.json
python -m pip install .
seqledgerfolio examples/clean.json --json
```

The next command intentionally exits with code 1. Inspect the report to see why the example needs review.

```bash
seqledgerfolio examples/flagged.json
```

<img src="assets/demo.svg" alt="SeqLedgerFolio terminal output for both fixtures, exit codes 0 and 1" width="100%">

## How it works

Index each (stream,sequence). Identical canonical payloads are benign retransmissions; divergent payloads are conflicts. Compress missing sequence intervals against declared expected inclusive range and separately count arrival-order regressions.

## Integration

### A single change that triggers review

Modify the passing example in memory. The original file stays intact.

```python
import json
from pathlib import Path
from seqledgerfolio import analyze

path = Path("examples/clean.json")
payload = json.loads(path.read_text(encoding="utf-8"))
assert analyze(payload, path.parent)["ok"]
payload["events"][1]["payload"]["x"] = 2
report = analyze(payload, path.parent)
assert not report["ok"]
print(report["summary"])
```

Expected summary

```json
{
  "unique_events": 3,
  "retransmissions": 0,
  "conflicts": 1,
  "missing_events": 0,
  "reordered": 1,
  "out_of_range": 0
}
```

### CI check

After installation, use a passing fixture for the job and save the JSON for inspection. Replace the path with your input to enforce the same check.

```bash
seqledgerfolio examples/clean.json --json > report.json
```

## Input and output

ranges: mapping stream -> [first,last] nonnegative ints; events {stream,seq,payload JSON}; optional reject_reordering bool. Missing ranges are inclusive; no expansion of huge sequence gaps.

The table describes [clean.json](examples/clean.json) and [flagged.json](examples/flagged.json). Counts in parentheses give collection sizes. A dash marks an omitted field.

| Input field | clean | flagged |
| --- | --- | --- |
| `ranges` | object (1) | object (1) |
| `events` | array (4) | array (3) |

The report contains `schema_version`, a boolean `ok`, measures in `summary` and supporting evidence in `details`.

| Summary field | clean | flagged |
| --- | --- | --- |
| `unique_events` | `3` | `2` |
| `retransmissions` | `1` | `0` |
| `conflicts` | `0` | `1` |
| `missing_events` | `0` | `1` |
| `reordered` | `1` | `0` |
| `out_of_range` | `0` | `0` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## CLI reference

```text
seqledgerfolio [-h] [--version] [--json] input
```

Use `--json` for structured output, `--version` for the installed version and `-h` for help.

| Exit | Meaning |
| ---: | --- |
| 0 | The input passed the configured check. |
| 1 | A valid input needs review. Inspect `details`. |
| 2 | Usage or input error. Read stderr before retrying. |

## Scope and limits

Not a distributed consistency proof. Benign repetitions include metadata-identical payloads only; sequence origin and complete expected range supplied by caller.

## Development

The [workflow](.github/workflows/ci.yml) checks Python 3.11 and 3.12 on Linux, Windows and macOS. In a fresh environment, run these commands from the repository root in Bash.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[Tests](tests/) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## License

[Zero-Clause BSD (0BSD)](LICENSE)
