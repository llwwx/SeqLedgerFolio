"""Reconcile per-stream sequence numbers without discarding conflicting retransmissions."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

__version__ = "0.1.0"


def num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("expected finite number")
    return float(value)


def integer(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise ValueError(f"expected integer between {lo} and {hi}")
    return value


def rows(data, key):
    value = data[key]
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"{key} must be a list of objects")
    return value


def report(ok, summary, details):
    return {"schema_version": 1, "ok": bool(ok), "summary": summary, "details": details}


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _finite_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"number out of range: {value}")
    return parsed


def _constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


PROJECT = "SeqLedgerFolio"
TAGLINE = "Reconcile per-stream sequence numbers without discarding conflicting retransmissions."


def _checkpoints(ranges, gaps, conflicts):
    """Locate the first unresolved sequence without expanding sparse ranges."""
    blocked = {}
    for entry in gaps:
        blocked.setdefault(entry["stream"], (entry["first"], "missing"))
    for entry in conflicts:
        key = entry["stream"]
        seq = entry["seq"]
        if key not in blocked or seq < blocked[key][0]:
            blocked[key] = (seq, "conflict")
    positions = []
    covered = 0
    for stream, (first, last) in sorted(ranges.items()):
        seq, reason = blocked.get(stream, (None, None))
        end = last if seq is None else seq - 1
        covered += end - first + 1
        positions.append(
            {
                "stream": stream,
                "contiguous_through": end if end >= first else None,
                "resume_at": seq,
                "reason": reason,
            }
        )
    return positions, covered


def analyze(data, base_dir):
    ranges = data["ranges"]
    checkpoints = data.get("checkpoints", False)
    if not isinstance(checkpoints, bool):
        raise ValueError("checkpoints must be boolean")
    strict = data.get("reject_reordering", False)
    if not isinstance(ranges, dict) or not ranges or not isinstance(strict, bool):
        raise ValueError("invalid policy")
    for k, r in ranges.items():
        if not isinstance(k, str) or not k or not isinstance(r, list) or len(r) != 2:
            raise ValueError("invalid stream range")
        a = integer(r[0], 0, 10**12)
        integer(r[1], a, 10**12)
    grouped = {k: {} for k in ranges}
    high = {}
    reorders = []
    same = 0
    conflict = []
    outside = []
    for i, e in enumerate(rows(data, "events")):
        k = e["stream"]
        s = integer(e["seq"], 0, 10**12)
        if not isinstance(k, str) or k not in ranges:
            raise ValueError("unknown stream")
        d = hashlib.sha256(
            json.dumps(
                e["payload"],
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            ).encode()
        ).hexdigest()
        if not ranges[k][0] <= s <= ranges[k][1]:
            outside.append({"stream": k, "seq": s, "arrival": i})
            continue
        g = grouped[k]
        if s in g:
            if d == g[s]:
                same += 1
            else:
                conflict.append(
                    {"stream": k, "seq": s, "arrival": i, "first_digest": g[s], "other_digest": d}
                )
            continue
        if s < high.get(k, -1):
            reorders.append({"stream": k, "seq": s, "arrival": i})
        high[k] = max(high.get(k, -1), s)
        g[s] = d
    gaps = []
    missing = 0
    for k, (a, b) in sorted(ranges.items()):
        cursor = a
        for s in sorted(grouped[k]):
            if s > cursor:
                gaps.append({"stream": k, "first": cursor, "last": s - 1})
                missing += s - cursor
            cursor = s + 1
        if cursor <= b:
            gaps.append({"stream": k, "first": cursor, "last": b})
            missing += b - cursor + 1
    result = report(
        not (missing or conflict or outside or (strict and reorders)),
        {
            "unique_events": sum(map(len, grouped.values())),
            "retransmissions": same,
            "conflicts": len(conflict),
            "missing_events": missing,
            "reordered": len(reorders),
            "out_of_range": len(outside),
        },
        {"gaps": gaps, "conflicts": conflict, "out_of_range": outside, "reordered": reorders},
    )
    if checkpoints:
        positions, covered = _checkpoints(ranges, gaps, conflict)
        result["details"]["checkpoints"] = positions
        result["summary"]["contiguous_events"] = covered
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=TAGLINE)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON input")
    parser.add_argument("--json", action="store_true", help="machine-readable JSON")
    ns = parser.parse_args(argv)
    try:
        data = json.loads(
            ns.input.read_text(encoding="utf-8"),
            object_pairs_hook=_object,
            parse_constant=_constant,
            parse_float=_finite_float,
        )
        if not isinstance(data, dict):
            raise ValueError("input must be JSON object")
        result = analyze(data, ns.input.parent)
        rendered = json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2)
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError, RecursionError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2
    if ns.json:
        print(rendered)
    else:
        print(f"{PROJECT}  |  {'PASS' if result['ok'] else 'REVIEW'}")
        for key, val in result["summary"].items():
            print(f"  {key:<26} {val}")
        print("  use --json for diagnostic details")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
