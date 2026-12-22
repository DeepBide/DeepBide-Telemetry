"""Native 0.3: two scoped Batch01 witnesses, not inferred Core state."""
from __future__ import annotations

from datetime import datetime
import math
import re


_ROUTES = {
    "PROXIMITY": ("VISIBLE_TARGET_SET", "TargetingSystem.GetTargetParts.Visible"),
    "TRACKED_ROOT_STATE": ("TRACKED_JOURNAL_ENTRY_STATE", "gameJournalManager.GetTrackedEntry"),
}
_STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{3})?Z")
_WORD = re.compile(r"[A-Za-z0-9_.]{1,160}")
_ID = re.compile(r"[1-9][0-9]{0,19}")


def _require(ok):
    if not ok:
        raise ValueError("LEGACY_WITNESS_INVALID")


def _stamp(value):
    _require(type(value) is str and _STAMP.fullmatch(value))
    return datetime.fromisoformat(value[:-1] + "+00:00")


def _integer(value, lo, hi):
    return type(value) is int and lo <= value <= hi


def _visible(data, partial):
    _require(set(data) == {"tested_set", "max_distance_m", "raw_target_part_count", "truncated", "entities"})
    _require(data["tested_set"] == "visible" and _integer(data["max_distance_m"], 20, 20))
    n = data["raw_target_part_count"]
    _require(_integer(n, 0, 512) and data["truncated"] is partial)
    rows = data["entities"]
    # Empty CET tables may serialize as {} instead of []. No other mapping is accepted.
    if rows == {}:
        rows = []
    _require(type(rows) is list and len(rows) <= 32)
    seen, total, last = set(), 0, ""
    required = {"entity_id", "target_part_count"}
    for row in rows:
        _require(type(row) is dict and required <= set(row) <= required | {"class_name", "record_id", "distance_m"})
        identity = row["entity_id"]
        _require(type(identity) is str and _ID.fullmatch(identity) and int(identity) <= 2**64 - 1)
        _require(identity not in seen and identity > last)
        seen.add(identity)
        last = identity
        count = row["target_part_count"]
        _require(_integer(count, 1, 512))
        total += count
        for key in ("class_name", "record_id"):
            if key in row:
                _require(type(row[key]) is str and _WORD.fullmatch(row[key]))
        if "distance_m" in row:
            distance = row["distance_m"]
            _require(type(distance) in (float, int) and 0 <= distance <= 2000 and math.isfinite(distance))
    _require(total < n if partial else total == n)


def validate_legacy_witness(kind, witness, emitted_utc):
    """Call only for outer handoff 0.3. No inference of freshness or continuity.

    The caller owns session/sequence, emission <= ingress, versions, per-row
    lower bounds and recovery. TRACKED_ROOT_STATE shares the original bound;
    PROXIMITY has its own earlier/different Complete/10m sample.
    """
    _require(type(kind) is str and kind in _ROUTES and type(witness) is dict)
    expected = {"kind", "status", "source", "source_sample_utc", "data"}
    _require(expected <= set(witness) <= expected | {"reason"})
    _require((witness["kind"], witness["source"]) == _ROUTES[kind])
    source = witness["source_sample_utc"]
    _require(_stamp(source) <= _stamp(emitted_utc) and len(source) == 24)
    status, data = witness["status"], witness["data"]
    _require(type(data) is dict and type(status) is str)
    if status in ("UNAVAILABLE", "UNKNOWN"):
        reason = witness.get("reason")
        if kind == "PROXIMITY" and status == "UNKNOWN" and reason == "VISIBLE_PARTIAL":
            _visible(data, True)
        else:
            codes = ("VISIBLE_SOURCE", "VISIBLE_BUDGET") if kind == "PROXIMITY" else ("TRACKED_SOURCE", "TRACKED_PARTIAL")
            _require(data == {} and reason == codes[status == "UNKNOWN"])
        return witness
    _require("reason" not in witness)
    if kind == "PROXIMITY":
        _require(status == "OBSERVED")
        _visible(data, False)
    elif status == "ABSENT":
        _require(set(data) == {"present"} and data["present"] is False)
    else:
        required = {"present", "entry_hash", "native_state"}
        _require(status == "OBSERVED" and required <= set(data) <= required | {"parent_hash"})
        _require(data["present"] is True and _integer(data["entry_hash"], 1, 2**32-1))
        _require(_integer(data["native_state"], -(2**31), 2**31-1))
        if "parent_hash" in data:
            _require(_integer(data["parent_hash"], 1, 2**32-1) and data["parent_hash"] != data["entry_hash"])
    return witness
