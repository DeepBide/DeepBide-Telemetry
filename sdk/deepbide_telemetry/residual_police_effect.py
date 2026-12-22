"""02.D: exact T17 / T15 residuals only. Not a Core truth policy."""
from __future__ import annotations

from datetime import datetime
import re


_ROUTES = {
    "POLICE_PHASE": (
        "POLICE_LOCATION_KNOWLEDGE", "PreventionSystem.IsPoliceUnawareOfThePlayerExactLocation",
        "POLICE_LOCATION_SOURCE", ("POLICE_LOCATION_UNRESOLVED",)),
    "STATUS_EFFECTS": (
        "PLAYER_BURNING", "gameStatusEffectSystem.HasStatusEffectOfTypeName",
        "BURNING_SOURCE", ("BURNING_UNRESOLVED", "BURNING_IDENTITY", "BURNING_DISAGREEMENT")),
}
_STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z")
_ENTITY = re.compile(r"[1-9][0-9]{0,19}")


def _require(ok):
    if not ok:
        raise ValueError("RESIDUAL_POLICE_EFFECT_INVALID")


def _stamp(value):
    _require(type(value) is str and _STAMP.fullmatch(value))
    return datetime.fromisoformat(value[:-1] + "+00:00")


def validate(kind, witness, emitted_utc):
    """Parent owns 0.4, peer, lifecycle, clock equality, age, status and recovery."""
    _require(type(kind) is str and kind in _ROUTES and type(witness) is dict)
    expected = {"kind", "status", "source", "source_sample_utc", "data"}
    _require(expected <= set(witness) <= expected | {"reason"})
    name, source, absent, unknown = _ROUTES[kind]
    _require(witness["kind"] == name and witness["source"] == source)
    _require(_stamp(witness["source_sample_utc"]) <= _stamp(emitted_utc))
    status, data = witness["status"], witness["data"]
    _require(type(data) is dict and type(status) is str)
    if status != "OBSERVED":
        reason = witness.get("reason")
        _require(data == {} and type(reason) is str)
        _require((status == "UNAVAILABLE" and reason == absent) or
                 (status == "UNKNOWN" and reason in unknown))
        return witness
    _require("reason" not in witness)
    if kind == "POLICE_PHASE":
        _require(set(data) == {"exact_location_unknown"} and type(data["exact_location_unknown"]) is bool)
    else:
        _require(set(data) == {"player_entity_id", "effect_type", "active"})
        _require(data["effect_type"] == "Burning" and type(data["active"]) is bool)
        identity = data["player_entity_id"]
        _require(type(identity) is str and _ENTITY.fullmatch(identity) and int(identity) < 2**64)
    return witness
