"""Strict review of 0.4 V stats and active-only quest census. No Core admission."""
from __future__ import annotations

from datetime import datetime
import re


_ROUTES = {
    "PROGRESSION": ("V_STATS", "gameStatsSystem.GetStatValue"),
    "TAROT_COLLECTION": ("ACTIVE_QUEST_CENSUS", "gameJournalManager.GetQuests"),
}
_STATS = {"Armor": 33, "ArmorMultBonus": 35, "MeleeResistance": 992, "CarryCapacity": 400}
_STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z")
_ENTITY = re.compile(r"[1-9][0-9]{0,19}")


def _require(ok):
    if not ok:
        raise ValueError("STATS_QUEST_WITNESS_INVALID")


def _stamp(value):
    _require(type(value) is str and _STAMP.fullmatch(value))
    return datetime.fromisoformat(value[:-1] + "+00:00")


def _v_stats(data, status, reason):
    if status == "UNAVAILABLE":
        _require(reason in ("V_SUBJECT", "V_STATS_SOURCE") and data == {})
        return
    if status == "UNKNOWN" and reason == "V_STATS_IDENTITY":
        _require(data == {})
        return
    _require(set(data) == {"subject", "entity_id", "stats"} and data["subject"] == "V")
    identity, stats = data["entity_id"], data["stats"]
    _require(type(identity) is str and _ENTITY.fullmatch(identity) and int(identity) <= 2**64 - 1)
    _require(type(stats) is dict and set(stats) == set(_STATS))
    complete = True
    for name, expected in _STATS.items():
        field = stats[name]
        _require(type(field) is dict)
        if field == {"availability": "UNKNOWN"}:
            complete = False
            continue
        _require(set(field) == {"availability", "stat_type", "value"} and field["availability"] == "OBSERVED")
        _require(type(field["stat_type"]) is int and field["stat_type"] == expected)
        value = field["value"]
        _require(type(value) in (float, int) and -10_000_000 <= value <= 10_000_000)
    if complete:
        _require(status == "OBSERVED")
    else:
        _require(status == "UNKNOWN" and reason == "V_STATS_PARTIAL")


def _quests(data, status, reason):
    if status == "UNAVAILABLE":
        _require(reason in ("QUEST_SOURCE", "QUEST_FILTER") and data == {})
        return
    if status == "UNKNOWN":
        _require(reason in ("QUEST_BUDGET", "QUEST_PARTIAL") and data == {})
        return
    _require(status == "OBSERVED" and set(data) == {"scope", "source_count", "read_count", "entries", "complete"})
    _require(data["scope"] == "ACTIVE_ONLY" and data["complete"] is True)
    count, seen, rows = data["source_count"], data["read_count"], data["entries"]
    _require(type(count) is int and type(seen) is int and 0 <= count == seen <= 256)
    if rows == {}:  # CET may serialize the empty array as an empty object only.
        rows = []
    _require(type(rows) is list and len(rows) == count)
    last = 0
    for row in rows:
        _require(type(row) is dict and set(row) == {"entry_hash", "state_raw"})
        identity, state = row["entry_hash"], row["state_raw"]
        _require(type(identity) is int and last < identity <= 2**32 - 1)
        _require(type(state) is int and state == 2)
        last = identity


def validate(kind, witness, emitted_utc):
    """Caller checks 0.4, peer, loss, lifecycle + equality to the row pre-read UTC."""
    _require(type(kind) is str and kind in _ROUTES and type(witness) is dict)
    expected = {"kind", "status", "source", "source_sample_utc", "data"}
    _require(expected <= set(witness) <= expected | {"reason"})
    _require((witness["kind"], witness["source"]) == _ROUTES[kind])
    _require(_stamp(witness["source_sample_utc"]) <= _stamp(emitted_utc))
    status, data = witness["status"], witness["data"]
    _require(type(data) is dict and type(status) is str)
    _require(("reason" in witness) == (status != "OBSERVED"))
    reason = witness.get("reason")
    if kind == "PROGRESSION":
        _v_stats(data, status, reason)
    else:
        _quests(data, status, reason)
    return witness
