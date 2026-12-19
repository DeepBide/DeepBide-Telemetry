"""Native 0.4: exact-device snapshots & animation events, not gameplay facts.

The enclosing 0.4 handoff validates versions, clock basis, carrier, session,
identity/order and replay. No event time is promoted to current state.
"""
from datetime import datetime
import re


_ROUTES = {
    "SCANNED_TARGET": ("CAMERA_ID_STATE_READBACK", "gameuiScannerGameController.OnScannedObjectChanged"),
    "DEVICE_READBACK": ("CAMERA_ID_STATE_READBACK", "ScriptableDeviceAction.CompleteAction"),
    "SHARD_STATE": ("SHARD_ANIMATION_EVENT", "ShardCaseContainer.OnShardCaseAnimationEnded"),
}
_UTC = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z")
_ENTITY = re.compile(r"[1-9][0-9]{0,19}")
_RECORD = re.compile(r"[A-Za-z0-9_.]{1,180}")
_REF = re.compile(r"TDBID:[A-F0-9]{8}:[A-F0-9]{2}")


def _require(ok):
    if not ok:
        raise ValueError("CAMERA_SHARD_WITNESS_INVALID")


def _stamp(value):
    _require(type(value) is str and _UTC.fullmatch(value))
    return datetime.fromisoformat(value[:-1] + "+00:00")


def _id(value):
    _require(type(value) is str and _ENTITY.fullmatch(value) and int(value) < 2**64)


def _record(record):
    _require(type(record) is dict and record and set(record) <= {"record_id", "record_ref"})
    if "record_id" in record:
        name = record["record_id"]
        _require(type(name) is str and _RECORD.fullmatch(name))
    if "record_ref" in record:
        ref = record["record_ref"]
        _require(type(ref) is str and _REF.fullmatch(ref) and not ref.endswith(":00"))


def _camera(kind, data, row):
    body = row["data"]
    required = {"entity_id", "consequence"}
    if kind == "DEVICE_READBACK":
        required.add("completion_sequence")
        seq = data.get("completion_sequence")
        _require(type(seq) is int and 0 < seq < 2**53 and seq == body.get("completion_sequence"))
        _require(row.get("availability") == "OBSERVED" and body.get("consequence") == "UNKNOWN")
    elif row.get("availability") != "OBSERVED":
        _require(row.get("availability") == "UNKNOWN" and row.get("reason") in (
            "CLASSIFICATION_UNRESOLVED", "RECORD_UNRESOLVED", "DEVICE_STATE_UNRESOLVED"))
    _require(required <= set(data) <= required | {"camera_state"})
    _id(data["entity_id"])
    _require(data["entity_id"] == body.get("entity_id"))
    device = body.get("is_device")
    _require(type(device) is dict and device.get("availability") == "OBSERVED" and device.get("value") is True)
    # Bind to typed native fields, never imply that GetCameraState == IsON.
    state = body.get("device_state")
    _require(type(state) is dict)
    for name in ("raw", "on", "off", "disabled"):
        field = state.get(name)
        _require(type(field) is dict)
        if field == {"availability": "UNAVAILABLE"}:
            continue
        _require(set(field) == {"availability", "value"} and field["availability"] == "OBSERVED")
        value = field["value"]
        if name == "raw":
            _require(type(value) is int and -(2**31) <= value < 2**31)
        else:
            _require(type(value) is bool)
    if "camera_state" not in data:
        return "CAMERA_ENUM_UNRESOLVED"
    value = data["camera_state"]
    _require(type(value) is int and -1 <= value <= 1)
    return None


def _shard(data, body):
    _require(set(data) <= {"entity_id", "activator_id", "player_id", "player_executor",
                           "item_id", "item_record", "read_requested", "consequence"})
    for key in ("entity_id", "activator_id", "player_id", "item_id"):
        if key in data:
            _id(data[key])
    container_id = body.get("entity_id")
    _require(data.get("entity_id") == (None if container_id == "0" else container_id))
    _require(body.get("consequence") == "UNKNOWN")
    if "read_requested" in data:
        _require(type(data["read_requested"]) is bool)
    if "activator_id" in data and "player_id" in data:
        _require(data.get("player_executor") is (data["activator_id"] == data["player_id"]))
    else:
        _require("player_executor" not in data)
    if "item_record" in data:
        _record(data["item_record"])
    if "record" in body:
        _record(body["record"])
    item, container = data.get("item_record", {}), body.get("record", {})
    shared = set(item) & set(container)
    if any(item[k] != container[k] for k in shared):
        return "SHARD_RECORD_CONFLICT"
    if data.get("player_executor") is False:
        return "SHARD_NONPLAYER"
    if not (shared and "entity_id" in data and "item_id" in data
            and data.get("player_executor") is True and "read_requested" in data):
        return "SHARD_EVENT_PARTIAL"
    return None


def validate(kind, witness, emitted_utc, row):
    """Validate an attached sidecar against its already validated carrier."""
    _require(type(kind) is str and kind in _ROUTES and type(witness) is dict)
    callback = kind == "SHARD_STATE"
    stamp = "callback_observed_utc" if callback else "source_sample_utc"
    required = {"kind", "status", "source", stamp, "data"}
    _require(required <= set(witness) <= required | {"reason"})
    _require((witness["kind"], witness["source"]) == _ROUTES[kind])
    _require(_stamp(witness[stamp]) <= _stamp(emitted_utc))
    _require(type(row) is dict and row.get("kind") == kind and row.get("source") == witness["source"])
    _require(type(row.get("data")) is dict)
    data = witness["data"]
    _require(type(data) is dict and data.get("consequence") == "UNKNOWN")
    reason = _shard(data, row["data"]) if callback else _camera(kind, data, row)
    if reason is None:
        _require(witness["status"] == "OBSERVED" and "reason" not in witness)
    else:
        _require(witness["status"] == "UNKNOWN" and witness.get("reason") == reason)
    return witness
