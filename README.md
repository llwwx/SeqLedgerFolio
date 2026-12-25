# SeqLedgerFolio

**Reconcile per-stream sequence numbers without discarding conflicting retransmissions.**

![Actual fixture results](assets/demo.svg)

[中文说明](README.zh-CN.md) · [Input examples](examples/) · [Tests](tests/) · [License](LICENSE)

## Why

Index each (stream,sequence). Identical canonical payloads are benign retransmissions; divergent payloads are conflicts. Compress missing sequence intervals against declared expected inclusive range and separately count arrival-order regressions.

## Quick start

Python 3.11+, no runtime dependencies, GPU, API keys, or network calls.

```bash
python -m pip install .
seqledgerfolio examples/clean.json
seqledgerfolio examples/flagged.json --json
```

Or run without installing: `python seqledgerfolio.py examples/clean.json`.

## Input contract

ranges: mapping stream -> [first,last] nonnegative ints; events {stream,seq,payload JSON}; optional reject_reordering bool. Missing ranges are inclusive; no expansion of huge sequence gaps. See [clean](examples/clean.json) and [flagged](examples/flagged.json).
The analysis API returns a JSON-serializable report with `schema_version`, `ok`, `summary`, and `details`.

```python
import json
from pathlib import Path
from seqledgerfolio import analyze

path = Path("examples/clean.json")
result = analyze(json.loads(path.read_text(encoding="utf-8")), path.parent)
print(result["summary"])
```

## Real outputs (synthetic inputs)

### Clean fixture

```text
unique_events: 3
retransmissions: 1
conflicts: 0
missing_events: 0
reordered: 1
out_of_range: 0
exit: 0
```
### Flagged fixture

```text
unique_events: 2
retransmissions: 0
conflicts: 1
missing_events: 1
reordered: 0
out_of_range: 0
exit: 1
```


Exit codes: **0** means policy passed, **1** means valid input flagged a policy failure, **2** means invalid input.
Use `--json` for automation; reports are also committed in `examples/`.

## Limits

Not a distributed consistency proof. Benign repetitions include metadata-identical payloads only; sequence origin and complete expected range supplied by caller.

## Development

```bash
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```

The workflow tests Linux, Windows, and macOS after installing a built wheel. See [CONTRIBUTING](CONTRIBUTING.md).
No remote services or physical devices are required. Licensed 0BSD.
