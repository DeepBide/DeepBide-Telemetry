"""Minimal independent CP2077 2.5 TCP consumer example; Python 3.11+.

No game API, dependencies, persistent data, recommendations or peer attestation.
Run locally only, with an explicitly reviewed compatible producer.
"""
from __future__ import annotations

import argparse
from collections import Counter, deque
from datetime import datetime
import json
import math
import re
import socket
import time
import uuid
try:
    from .expanded_contract import CandidateReplay, validate_candidate, SOURCES, validate_progression_stats
    from .legacy_witness import validate_legacy_witness
except ImportError:  # standalone examples/receiver.py script entrypoint
    from expanded_contract import CandidateReplay, validate_candidate, SOURCES, validate_progression_stats
    from legacy_witness import validate_legacy_witness

MAX_FRAME = 1024 * 1024
MAX_ENTRIES = 1024
MAX_NUMBER = 2**53 - 1
KINDS = frozenset({
    "MENU_STATE", "PLAYER_POSITION", "COMBAT_STATE", "PLAYER_LIFE_STATE",
    "ACTIVE_QUEST", "ACTIVE_OBJECTIVE", "JOURNAL_UNAVAILABLE",
    "CURRENT_WEAPON", "VEHICLE_STATE", "CURRENT_DISTRICT", "TARGETED_ENTITY",
    "INVENTORY_SNAPSHOT", "INVENTORY_DELTA", "INVENTORY_UNCHANGED", "INVENTORY_UNAVAILABLE", "WORLD_TIME",
    "NCPD_PARALLEL_NATIVE_STATE", "NATIVE_CANDIDATE_HANDOFF",
})


INVENTORY_KINDS = frozenset({"INVENTORY_SNAPSHOT", "INVENTORY_DELTA", "INVENTORY_UNCHANGED", "INVENTORY_UNAVAILABLE"})
INVENTORY_TTL = 30.0
CHAIN_CAP = 2147483647
NCPD_KIND = "NCPD_PARALLEL_NATIVE_STATE"
NATIVE_KIND = "NATIVE_CANDIDATE_HANDOFF"
NATIVE_FRESH_SECONDS = 6.0
# Exact source methods called synchronously under the producer's UTC pre-read marker.
NATIVE_DIRECT = frozenset({"EQUIPMENT_AREA","STATUS_EFFECTS","POLICE_PHASE",
                            "PROGRESSION","TAROT_COLLECTION","RELIC_PROGRESS","PROXIMITY"})
NATIVE_NEW_DIRECT = frozenset({"EQUIPMENT_ITEM","TRACKED_ROOT_STATE","ROOT_JOURNAL_READBACK",
                               "MANUAL_MAPPIN","VEHICLE_NATIVE"})
NATIVE_STASH = frozenset({"STASH_SNAPSHOT","STASH_SNAPSHOT_CHUNK"})
# ObserveAfter callbacks are event receipts, NOT current game state or event-start UTC.
NATIVE_CALLBACK = frozenset({
    "SCANNED_TARGET","SCANNER_STATE","SCANNED_TYPE","QUICKHACK_OPTIONS","QUICKHACK_SELECTED",
    "QUICKHACK_REQUEST","DEVICE_COMPLETION","DIALOGUE_ATTEMPT","INTERACTION_CONTEXT",
    "INTERACTION_WITNESS","JOURNAL_WITNESS","SELECTED_MAPPIN","SHARD_STATE",
    "RELIC_DEVICE_WITNESS","TAROT_WITNESS","PLAYER_DEATH","PLAYER_RESURRECT",
    "STATUS_EFFECT_WITNESS","FAST_TRAVEL_REQUEST","FAST_TRAVEL_LOAD","BRAINDANCE_ACTIVE",
    "BRAINDANCE_LAYER","BRAINDANCE_DIRECTION","BRAINDANCE_SPEED","BRAINDANCE_FPP",
    "BRAINDANCE_END","DIALOGUE_HUBS","DIALOGUE_SELECTED_INDEX","BRAINDANCE_PROGRESS_RAW",
    "BRAINDANCE_TIME_RAW","BRAINDANCE_CLUES","SHARD_POPUP","JOURNAL_VISIT",
})
NCPD_TTL = 6.0
NCPD_VARIANTS = frozenset({"GangWatchVariant","HiddenStashVariant","OutpostVariant"})
NCPD_BOUNDARIES = frozenset({"MENU","WORLD_BOUNDARY"})
NCPD_NEGATIVES = NCPD_BOUNDARIES | {"READ_FAILED","ENTRY_LIMIT","TIME_BUDGET","PARTIAL",
                                    "IDENTITY_UNRESOLVED","AMBIGUOUS","NO_ELIGIBLE_MARKER"}


class ProtocolError(ValueError):
    pass


def require(ok):
    if not ok:
        raise ProtocolError("INVALID_FRAME")


def integer(v, lo=0, hi=MAX_NUMBER):
    return type(v) is int and lo <= v <= hi


def number(v):
    return type(v) in (int, float) and abs(v) <= MAX_NUMBER and math.isfinite(v)


def text(v):
    return isinstance(v, str) and 0 < len(v) <= 16384 and bool(v.strip())


def identity(v):
    try:
        return isinstance(v, str) and str(uuid.UUID(v)) == v
    except (ValueError, AttributeError):
        return False


def timestamp(v):
    try:
        if not isinstance(v, str) or len(v) not in (20, 24):
            return False
        fmt = "%Y-%m-%dT%H:%M:%SZ" if len(v) == 20 else "%Y-%m-%dT%H:%M:%S.%fZ"
        parsed = datetime.strptime(v, fmt)
        canonical = parsed.strftime(fmt)
        if len(v) == 24:
            canonical = canonical[:-4] + "Z"
        return canonical == v
    except (ValueError, TypeError):
        return False


def signed_hash(value):
    # Same nonzero signed Int32 representation as the previous diagnostic.
    return (isinstance(value,str) and len(value)<=11 and
            re.fullmatch(r"-?[1-9][0-9]*",value) is not None
            and -2147483648 <= int(value) <= 2147483647)


CANDIDATE_GAME_VERSIONS = ("2.5", "2.51")

def ncpd_payload(p, prov, game_version="2.5"):
    """Versioned nearby-only candidate, deliberately not the old root/terminal shape."""
    require(game_version in CANDIDATE_GAME_VERSIONS)
    require(isinstance(p,dict) and p.get("contract_version")=="0.2"
            and integer(p.get("generation"),1,CHAIN_CAP)
            and integer(p.get("sample_seq"),1,CHAIN_CAP))
    require(prov.get("ncpd_parallel_candidate")=={
        "version":"0.2","generation":p["generation"],"game_version":game_version,
        "terminal_mapping":"NONE","product_admission":"DIAGNOSTIC_ONLY"}
        and "game_version_attestation" not in prov)
    base={"contract_version","generation","sample_seq","availability"}
    if p.get("availability")=="UNAVAILABLE":
        require(set(p)==base|{"reason"} and p.get("reason") in NCPD_NEGATIVES)
        return False
    mandatory=base|{"poi_hash","quest_root_status","variant","native_mappin_phase","distance_m",
                    "sample_kind","mappin_phase_fresh","journal_root_verified"}
    require(p.get("availability")=="NEARBY" and mandatory<=set(p)
            and set(p)<=mandatory|{"quest_hash","poi_id"}
            and signed_hash(p["poi_hash"]) and p.get("variant") in NCPD_VARIANTS
            and p.get("native_mappin_phase")=="DiscoveredPhase"
            and number(p.get("distance_m")) and 0<=p["distance_m"]<=115
            and p.get("sample_kind")=="nearby" and p.get("mappin_phase_fresh") is True
            and p.get("journal_root_verified") is False
            and p.get("quest_root_status") in {"ABSENT","UNAVAILABLE","REFERENCED"})
    if p["quest_root_status"]=="REFERENCED":
        require(signed_hash(p.get("quest_hash")))
    else:
        require("quest_hash" not in p)
    if "poi_id" in p:
        require(isinstance(p["poi_id"],str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}",p["poi_id"]))
    return True


def point(p):
    return isinstance(p, dict) and all(number(p.get(k)) for k in ("x", "y", "z"))


def item_key(row):
    require(isinstance(row, dict) and text(row.get("item_id")))
    for k in ("record_id", "item_type"):
        require(row.get(k) is None or text(row[k]))
    return (row["item_id"], row.get("record_id") or "", row.get("item_type") or "")


def snapshot(p):
    require(p.get("scope") == "player_transaction_inventory" and p.get("sync_kind") == "STATE_SYNC")
    entries = p.get("entries")
    n = p.get("entry_count")
    if entries == {} and n == 0:
        entries = []  # an empty Lua table can encode as an object
    excluded, total, cap = (p.get(k) for k in ("excluded_entry_count", "source_entry_count", "max_entries"))
    require(integer(n, 0, MAX_ENTRIES) and isinstance(entries, list) and len(entries) == n
            and integer(excluded) and integer(total) and total == n + excluded
            and integer(cap, 1, MAX_ENTRIES) and n <= cap
            and type(p.get("truncated")) is bool)
    result = Counter()
    for row in entries:
        key = item_key(row)
        q = row.get("quantity")
        require(integer(q, 1))
        result[key + (q,)] += 1
    return result if not p["truncated"] and excluded == 0 else None


def delta(p, baseline):
    require(p.get("scope") == "player_transaction_inventory" and p.get("sync_kind") == "STATE_CHANGE")
    changes = p.get("changes")
    require(isinstance(changes, list) and 1 <= len(changes) <= MAX_ENTRIES * 2
            and integer(p.get("change_count"), 1, MAX_ENTRIES * 2)
            and len(changes) == p["change_count"])
    removed, added = Counter(), Counter()
    affected = 0
    for row in changes:
        key = item_key(row)
        before, after, n = (row.get(k) for k in ("before_quantity", "after_quantity", "occurrences"))
        require(integer(before) and integer(after) and integer(n, 1, MAX_ENTRIES)
                and integer(row.get("quantity_delta"), -MAX_NUMBER, MAX_NUMBER)
                and row["quantity_delta"] == after - before
                and type(row.get("identity_ambiguous")) is bool)
        kind = row.get("change_type")
        require((kind == "added" and before == 0 < after)
                or (kind == "removed" and after == 0 < before)
                or (kind == "quantity_changed" and before > 0 and after > 0 and before != after
                    and n == 1 and not row["identity_ambiguous"]))
        if before:
            removed[key + (before,)] += n
        if after:
            added[key + (after,)] += n
        affected += n
    require(integer(p.get("affected_entry_count"), 1, MAX_ENTRIES * 2)
            and affected == p["affected_entry_count"])
    if baseline is None:
        return None  # a delta cannot restore an expired/partial baseline
    require(all(baseline[k] >= n for k, n in removed.items()))
    result = baseline.copy()
    result.subtract(removed)
    result = +result + added
    require(sum(result.values()) <= MAX_ENTRIES)
    return result


def unique_object(pairs):
    obj = {}
    for k, v in pairs:
        require(k not in obj)
        obj[k] = v
    return obj


def reject_constant(_):
    raise ProtocolError("INVALID_NUMBER")


def world_time(p, previous_seq):
    """Validate the opt-in clock extension without inferring a gameplay cause."""
    require(p.get("contract_version") == "0.1"
            and integer(p.get("sample_seq"), 1, 2147483647)
            and p["sample_seq"] == previous_seq + 1)
    base = {"contract_version", "sample_seq", "availability"}
    if p.get("availability") == "UNAVAILABLE":
        require(set(p) == base | {"reason"} and p.get("reason") in
                {"menu", "loading", "session_boundary", "read_error"})
        return False
    mandatory = base | {"hour", "minute", "minute_of_day", "precision",
                        "continuity", "clock_change", "skip_finish_callback_seen"}
    optional = {"day", "second", "world_seconds", "playthrough_seconds", "delta_world_seconds"}
    require(p.get("availability") == "OBSERVED" and mandatory <= set(p) <= mandatory | optional
            and integer(p["hour"], 0, 23) and integer(p["minute"], 0, 59)
            and integer(p["minute_of_day"], 0, 1439)
            and p["minute_of_day"] == p["hour"]*60+p["minute"]
            and type(p["skip_finish_callback_seen"]) is bool
            and p["continuity"] in {"INITIAL", "ADJACENT", "AFTER_MENU", "AFTER_WORLD_BOUNDARY",
                                   "AFTER_READ_GAP", "AFTER_POLL_GAP"})
    if "day" in p:
        require(integer(p["day"], 0, 2147483647))
    if p["precision"] == "SECOND":
        require(integer(p.get("world_seconds"), 0, 2147483647)
                and integer(p.get("second"), 0, 59) and "day" in p
                and p["world_seconds"] == p["day"]*86400+p["minute_of_day"]*60+p["second"])
    else:
        require(p["precision"] == "MINUTE" and "world_seconds" not in p and "second" not in p)
    if "playthrough_seconds" in p:
        require(number(p["playthrough_seconds"]) and 0 <= p["playthrough_seconds"] <= 2147483647)
    if "delta_world_seconds" in p:
        d=p["delta_world_seconds"]
        require("world_seconds" in p and integer(d, -2147483647, 2147483647)
                and p["continuity"] in {"ADJACENT", "AFTER_MENU", "AFTER_POLL_GAP"}
                and p["clock_change"] == ("BACKWARD" if d<0 else "UNCHANGED" if d==0
                                           else "LARGE_FORWARD" if d>=300 else "FORWARD"))
    else:
        require(p["clock_change"] == "NO_COMPARISON")
    return True


# 0.3 review only. Never rebuild a lost event, derive state from a callback,
# or issue a BASE token. The fence is the *existing* validated native row.
_POLL_LOSS = {
    1: ("STATUS_EFFECTS",), 2: ("POLICE_PHASE",), 3: ("MANUAL_MAPPIN",),
    4: ("PROGRESSION",), 5: ("TAROT_COLLECTION",), 6: ("RELIC_PROGRESS",),
    7: ("PROXIMITY",), 8: ("EQUIPMENT_AREA", "EQUIPMENT_ITEM"),
}
_HOOK_DEPENDENTS = {
    "STATUS_EFFECT_WITNESS": ("STATUS_EFFECTS",),
    "RELIC_DEVICE_WITNESS": ("RELIC_PROGRESS",),
    "TAROT_WITNESS": ("TAROT_COLLECTION",),
    "SELECTED_MAPPIN": ("MANUAL_MAPPIN",),
    "FAST_TRAVEL_REQUEST": ("MANUAL_MAPPIN",),
    "FAST_TRAVEL_LOAD": ("MANUAL_MAPPIN",),
    "JOURNAL_WITNESS": ("TRACKED_ROOT_STATE", "ROOT_JOURNAL_READBACK"),
    "DEVICE_COMPLETION": ("DEVICE_READBACK",),
}


class _NativeReviewFences:
    """Bounded receipt watermarks for one TCP Window, never cached product facts."""

    def __init__(self):
        self.losses = self.dropped = 0
        self.menu = self.menu_floor = None
        self.need_menu = False
        self.reset()

    def reset(self):
        self.blocked = False
        self.budget = None
        self.families = {}  # key space limited to candidate kinds
        self.scope = None
        self.root_anchor = False

    def leave(self):
        self.need_menu = True
        self.menu = self.menu_floor = None
        self.root_anchor = False

    def gameplay(self, stamp, now, utc):
        t = datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
        if not 0 <= utc - t < 2:
            self.leave()
            return
        if self.menu is not None and (not 0 <= now - self.menu[1] < 2
                                      or not 0 <= utc - self.menu[0] < 2
                                      or t < self.menu[0]):
            self.leave()
        if self.need_menu:
            self.menu_floor = t
            self.need_menu = False
        self.menu = (t, now)

    @staticmethod
    def classify(row):
        src, why, data = row["source"], row.get("reason"), row["data"]
        if row["availability"] != "UNKNOWN":
            return "UNRESOLVED", ()
        if (src == "Producer.budget" and why == "EVENTS_DROPPED"
                and set(data) == {"count"} and integer(data["count"], 1)):
            return "BUDGET", ()
        if (src == "Producer.scheduler" and why == "POLL_READ_ERROR"
                and set(data) == {"step"} and integer(data["step"], 1, 8)):
            return "SOURCE", _POLL_LOSS[data["step"]]
        if (src == "TransactionSystem.GetItemList" and set(data) == {"count"}
                and integer(data["count"], 1)):
            if why == "INVENTORY_REFERENCE_GAP":
                return "SOURCE", ("STATIC_RECORD_REFERENCES",)
            if why == "STASH_ROW_UNRESOLVED":
                return "SOURCE", NATIVE_STASH
        if why in {"HOOK_UNAVAILABLE", "CALLBACK_READ_ERROR"} and not data:
            hooks = {k for k in NATIVE_CALLBACK if src in SOURCES[k]}
            if hooks:
                return "SOURCE", hooks | {d for k in hooks for d in _HOOK_DEPENDENTS.get(k, ())}
        return "UNRESOLVED", ()

    def loss(self, row, stamp, now, utc):
        """Keep all loss counts. Unknown scope/time cannot open a recovery path."""
        self.losses += 1
        self.scope, kinds = self.classify(row)
        emitted = datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
        mark = (row["sequence"], emitted, now)
        if self.scope == "BUDGET":
            self.dropped += row["data"]["count"]
            self.leave()
            if (len(stamp) != 24 or not 0 <= utc - emitted < NATIVE_FRESH_SECONDS
                    or (self.budget and (emitted < self.budget[1] or now < self.budget[2]))):
                self.blocked = True
            self.budget = mark
            return True
        if self.scope == "SOURCE":
            for k in kinds:
                previous = self.families.get(k)
                # Malformed time for a known source closes only its own scope.
                if (len(stamp) != 24 or not 0 <= utc - emitted < NATIVE_FRESH_SECONDS
                        or (previous and (emitted < previous[1] or now < previous[2]))):
                    self.families[k] = (mark[0], float("inf"), mark[2])
                else:
                    self.families[k] = mark
            if "TRACKED_ROOT_STATE" in kinds:
                self.root_anchor = False
            return "STASH_SNAPSHOT" in kinds
        self.blocked = True
        self.leave()
        return True

    def past(self, row, source, now):
        if self.blocked or source is None:
            return False
        for mark in (self.budget, self.families.get(row["kind"])):
            if mark and not (row["sequence"] > mark[0] and source > mark[1] and now > mark[2]):
                return False
        return True

    def direct(self, row, source, now, utc):
        eligible = (self.menu is not None and 0 <= now - self.menu[1] < 2
                    and 0 <= utc - self.menu[0] < 2 and self.past(row, source, now)
                    and (self.menu_floor is None or source >= self.menu_floor)
                    and (not self.budget or (self.menu[0] > self.budget[1]
                                              and self.menu[1] > self.budget[2])))
        if row["kind"] == "TRACKED_ROOT_STATE":
            self.root_anchor = (eligible and row["availability"] == "OBSERVED"
                                and row["data"].get("native_state", {}).get("value") == 2)
        elif row["kind"] == "ROOT_JOURNAL_READBACK":
            # CandidateReplay validates the exact hash. A pre-barrier or
            # unqualified baseline cannot bootstrap a post-barrier transition.
            eligible = eligible and self.root_anchor
            self.root_anchor = False
        return eligible

    def receipt(self, row, current):
        mark = self.families.get(row["kind"])
        return {"source": row["source"], "last_loss_scope": self.scope,
                "loss_records": self.losses, "events_dropped": self.dropped,
                "budget_barrier_sequence": self.budget[0] if self.budget else None,
                "source_barrier_sequence": mark[0] if mark else None,
                "recovery_blocked": self.blocked,
                "post_barrier_read": bool(current and (self.budget or mark))}


class Window:
    """One transport connection, one producer UUID, independently expiring facts."""

    def __init__(self, ttl=10.0, clock=time.monotonic, *, inventory_current=False, ncpd_nearby=False, native_handoff=False, native_witness=False, native_witness_0_3=False, native_witness_0_4=False, utc_clock=time.time, game_version="2.5"):
        require(game_version in CANDIDATE_GAME_VERSIONS)
        self.game_version = game_version
        require(number(ttl) and 0 < ttl <= 300)
        self.ttl, self.clock = ttl, clock
        self.session = None
        self.ids = None
        self.facts = {}
        self.inventory = None
        self.inventory_at = None
        require(type(inventory_current) is bool)
        self.inventory_current = inventory_current
        require(type(ncpd_nearby) is bool)
        self.ncpd_nearby = ncpd_nearby
        require(type(native_handoff) is bool)
        self.native_handoff = native_handoff
        require(type(native_witness) is bool and (not native_witness or native_handoff))
        self.native_witness = native_witness
        require(type(native_witness_0_3) is bool and (not native_witness_0_3 or native_witness))
        self.native_witness_0_3 = native_witness_0_3
        require(type(native_witness_0_4) is bool and (not native_witness_0_4 or native_witness_0_3))
        self.native_witness_0_4 = native_witness_0_4
        self.native_envelope_mode = None  # one negotiated mode per TCP Window
        self.native_snapshot = None
        self.native_complete_snapshots = 0
        self.native_replay = CandidateReplay() if native_handoff else None
        self.native_gap = True
        self.native_last = None   # bounded receipt metadata, NEVER candidate values or product facts
        self.native_total = self.native_fresh = 0
        self._native_review = _NativeReviewFences()
        self.ncpd_generation = self.ncpd_seq = 0
        self.ncpd_boundary = True
        self.ncpd_source_at = self.ncpd_menu_source_at = None
        self.utc_clock = utc_clock
        self.inventory_meta = None
        self.inventory_last_id = None
        self.inventory_source_at = None
        self.inventory_count = None
        self.loading = None  # no world context before the first valid menu witness
        self.menu_gameplay = False
        self.world_time_seq = 0
        self.world_time_previous = None
        self.closed = False
        self.recent, self.recent_set = deque(), set()
        self.accepted = 0

    def revoke_world(self):
        self._native_review.leave()
        self.ncpd_boundary = True
        self.facts = {k: v for k, v in self.facts.items() if k == "MENU_STATE"}
        self.inventory = self.inventory_at = None
        self.native_last = None
        self.native_gap = True
        self.native_snapshot = None
        if self.native_replay is not None:self.native_replay.invalidate()

    def close(self):
        self._native_review.leave()
        self.facts.clear()
        self.inventory = self.inventory_at = None
        self.loading = True
        self.closed = True
        self.menu_gameplay = False
        self.world_time_previous = None
        self.native_last = None
        self.native_gap = True
        self.native_snapshot = None
        if self.native_replay is not None:self.native_replay.invalidate()

    def _native_handoff(self, f, now):
        """Review-only 0.1/0.2/0.3 intake; never promote callback or stash frames to LIVE.

        0.2 separates native pre-read lower bounds, snapshot collection source
        bounds, and ObserveAfter callback upper bounds. They are NOT synonyms.
        """
        require(self.native_handoff and isinstance(f.get("payload"),dict))
        p,prov=f["payload"],f["provenance"].get("native_handoff")
        base={"contract_version","row","emitted_utc","source_time_basis"}
        version=p.get("contract_version")
        require((version=="0.1" or version=="0.2" and self.native_witness
                 or version=="0.3" and self.native_witness_0_3
                 or version=="0.4" and self.native_witness_0_4)
                and isinstance(prov,dict) and p.get("emitted_utc")==f["timestamp"]
                and timestamp(p["emitted_utc"]))
        scoped = version in {"0.3", "0.4"}
        mode=version if scoped else "LEGACY"
        require(self.native_envelope_mode in (None, mode))
        self.native_envelope_mode=mode
        row=validate_candidate(p["row"])
        require(row["producer_session"]==f["session_id"] and prov=={
            "version":version,"candidate_contract":"cp25-native-candidate/0.3",
            "producer_session":f["session_id"],"generation":row["generation"],
            "sequence":row["sequence"],"source_time_basis":p["source_time_basis"],
            "product_admission":"REVIEW_ONLY"})
        basis=p["source_time_basis"]
        if scoped:
            # Python equality alone accepts True or 1.0 in place of integer 1.
            # Lua emits a qualified witness only when BOTH clocks are fractional.
            require(type(prov["generation"]) is int and type(prov["sequence"]) is int
                    and (basis=="UNQUALIFIED" or len(p["emitted_utc"])==24))
        allowed={"UNQUALIFIED","PRE_READ_LOWER_BOUND"}
        if version!="0.1":
            allowed|={"SNAPSHOT_SOURCE_LOWER_BOUND","CALLBACK_AFTER_EVENT_UPPER_BOUND"}
        require(basis in allowed)
        stamp_key=None
        if basis in {"PRE_READ_LOWER_BOUND","SNAPSHOT_SOURCE_LOWER_BOUND"}:
            stamp_key="source_sample_utc"
        elif basis=="CALLBACK_AFTER_EVENT_UPPER_BOUND":
            stamp_key="callback_observed_utc"
        progression_stats=validate_progression_stats(p)
        additional={"progression_stats"} if progression_stats is not None else set()
        legacy=None
        if "legacy_witness" in p:
            require(scoped)
            legacy=validate_legacy_witness(row["kind"],p["legacy_witness"],p["emitted_utc"])
            require(legacy is not None)
            legacy_stamp=legacy["source_sample_utc"]
            handoff_stamp=p.get("source_sample_utc")
            require(isinstance(handoff_stamp,str) and timestamp(handoff_stamp))
            if row["kind"]=="TRACKED_ROOT_STATE":
                require(legacy_stamp==handoff_stamp)
            elif row["kind"]=="PROXIMITY":
                require(legacy_stamp>=handoff_stamp)
            require(self.utc_clock() >= datetime.fromisoformat(legacy_stamp.replace("Z","+00:00")).timestamp())
            additional.add("legacy_witness")
        residual = None
        if version=="0.4":
            k=row["kind"]
            expected_residual=(basis=="CALLBACK_AFTER_EVENT_UPPER_BOUND" and k=="SHARD_STATE") or (
                basis=="PRE_READ_LOWER_BOUND" and (k in {"PROGRESSION","TAROT_COLLECTION","POLICE_PHASE"}
                    or (k=="STATUS_EFFECTS" and row["data"].get("complete") is False)))
            if expected_residual:
                require("residual_witness" in p)
        if "residual_witness" in p:
            require(version=="0.4")
            residual = self._validate_residual(p,row)
            additional.add("residual_witness")
        require(set(p)==(base|({stamp_key} if stamp_key else set())|additional))
        source=None
        if stamp_key is not None:
            v=p[stamp_key]
            require(isinstance(v,str) and len(v)==24 and timestamp(v))
            source=datetime.fromisoformat(v.replace("Z","+00:00")).timestamp()
            emitted=datetime.fromisoformat(p["emitted_utc"].replace("Z","+00:00")).timestamp()
            require(source<=emitted and 0<=self.utc_clock()-emitted<NATIVE_FRESH_SECONDS
                    and self.utc_clock()>=source)
            if basis!="SNAPSHOT_SOURCE_LOWER_BOUND":
                # A deferred stash chunk can legitimately be older than TTL.
                # Preserve the ORIGINAL source stamp and historical atomicity
                # instead of rejecting/retrying or retiming the collection.
                require(self.utc_clock()-source<NATIVE_FRESH_SECONDS)
        direct=(basis=="PRE_READ_LOWER_BOUND" and
                row["kind"] in (NATIVE_DIRECT|(NATIVE_NEW_DIRECT if version!="0.1" else frozenset())))
        if basis=="PRE_READ_LOWER_BOUND":require(direct)
        if basis=="SNAPSHOT_SOURCE_LOWER_BOUND":require(version!="0.1" and row["kind"] in NATIVE_STASH)
        if basis=="CALLBACK_AFTER_EVENT_UPPER_BOUND":require(version!="0.1" and row["kind"] in NATIVE_CALLBACK)
        # Exact preexisting native replay; invalid row cannot cross an ACK boundary.
        self.native_replay.accept(row)
        kind=row["kind"]
        review = self._native_review
        if kind=="SESSION":
            self.native_snapshot=None
            self.native_gap=not row["data"]["ready"]
            if scoped:
                review.reset()
                if self.native_gap:
                    # suspend() records only losses still pending since the last
                    # successful barrier. Count them, never mint a recovery mark.
                    outstanding = row["data"].get("dropped_events", 0)
                    if outstanding:
                        review.losses += 1
                        review.dropped += outstanding
                        review.scope = "SESSION_CLOSE"
                    review.leave()
        elif kind=="SOURCE_GAP":
            if not scoped or review.loss(row,p["emitted_utc"],now,self.utc_clock()):
                self.native_snapshot=None
            self.native_gap=True
        aggregate=False
        stash_fresh=False
        if version!="0.1" and kind=="STASH_SNAPSHOT":
            # Header alone is never a complete stash. A single native read
            # seeds all subsequent chunks with the SAME original source stamp.
            d=row["data"]
            self.native_snapshot=None
            if basis in {"SNAPSHOT_SOURCE_LOWER_BOUND","UNQUALIFIED"} and d.get("entry_count",0)>0:
                self.native_snapshot={"id":d["snapshot_id"],"next":0,
                    "expected":d["entry_count"],"complete":d["complete"],
                    "source_utc":p.get("source_sample_utc"),"basis":basis,
                    "generation":row["generation"]}
        elif version!="0.1" and kind=="STASH_SNAPSHOT_CHUNK":
            d=row["data"]
            s=self.native_snapshot
            require(s is not None and basis==s["basis"]
                    and basis in {"SNAPSHOT_SOURCE_LOWER_BOUND","UNQUALIFIED"}
                    and s["id"]==d["snapshot_id"] and s["generation"]==row["generation"]
                    and s["source_utc"]==p.get("source_sample_utc") and s["next"]==d["start"]
                    and s["next"]+len(d["rows"])<=s["expected"])
            s["next"]+=len(d["rows"])
            require(d["final"]==(s["next"]==s["expected"]))
            if d["final"]:
                aggregate=bool(s["complete"] and s["basis"]=="SNAPSHOT_SOURCE_LOWER_BOUND"
                               and self.native_replay.ready
                               and (review.past(row,source,now) if scoped
                                    else not self.native_gap))
                if aggregate:self.native_complete_snapshots+=1
                stash_fresh=aggregate and 0<=self.utc_clock()-source<NATIVE_FRESH_SECONDS
                self.native_snapshot=None
        self.native_total+=1
        # Gap history is sticky. A validated, fresh *new* independent
        # lower-bound read may be reviewed without healing other signals.
        clear = not self.native_gap
        if scoped and kind in (NATIVE_DIRECT | NATIVE_NEW_DIRECT):
            clear = review.direct(row,source,now,self.utc_clock())
        review_eligible = (direct and clear and self.native_replay.ready
                           and self.menu_gameplay and self.loading is False)
        current=(review_eligible and row["availability"]=="OBSERVED")
        if current:self.native_fresh+=1
        self.native_last={"kind":kind,"generation":row["generation"],
                          "sequence":row["sequence"],"availability":row["availability"],
                          "witness_basis":basis,"source_fresh":current,
                          "stash_atomic_review":aggregate,"stash_fresh_at_assembly":stash_fresh,
                          "integrity_gap":self.native_gap,
                          "received_at":now}
        if scoped:
            self.native_last.update(review.receipt(row,current))

        if progression_stats is not None:
            self.native_last["progression_stats_source_fresh"]=bool(
                review_eligible and any(progression_stats[k]["availability"]=="OBSERVED" for k in ("level","street_cred")))
        if legacy is not None:
            self.native_last["legacy_witness"]={
                "kind":legacy["kind"],"status":legacy["status"],"source_sample_utc":legacy["source_sample_utc"],
                "product_admission":"REVIEW_ONLY"}

        if residual is not None:
            self.native_last["residual_witness"]={
                "kind":residual["kind"],"status":residual["status"],
                "source_bound_utc":residual.get("source_sample_utc",residual.get("callback_observed_utc")),
                "product_admission":"REVIEW_ONLY"}

    def _validate_residual(self,p,row):
        witness = p["residual_witness"]
        require(type(witness) is dict)
        row_kind = row["kind"]
        emitted = p["emitted_utc"]
        basis = p["source_time_basis"]
        key = "callback_observed_utc" if row_kind=="SHARD_STATE" else "source_sample_utc"
        fields={"kind","status","source","data",key}
        require(fields <= set(witness) <= fields|{"reason"})
        stamp = witness[key]
        require(type(stamp) is str and len(stamp)==24 and timestamp(stamp)
                and len(emitted)==24 and stamp<=emitted)
        utc=self.utc_clock()
        require(0<=utc-datetime.fromisoformat(stamp.replace("Z","+00:00")).timestamp()<NATIVE_FRESH_SECONDS
                and 0<=utc-datetime.fromisoformat(emitted.replace("Z","+00:00")).timestamp()<NATIVE_FRESH_SECONDS)
        synchronous={"PROGRESSION","TAROT_COLLECTION","POLICE_PHASE","STATUS_EFFECTS"}
        if row_kind in synchronous:
            require(basis=="PRE_READ_LOWER_BOUND" and stamp==p.get("source_sample_utc"))
            if row_kind=="STATUS_EFFECTS":
                require(row["data"].get("complete") is False and
                        (row["availability"],row.get("reason")) in {
                            ("UNKNOWN","EFFECT_READ_PARTIAL"),("UNAVAILABLE","EFFECT_SOURCE_UNAVAILABLE")})
                effects=row["data"].get("effects")
                require(isinstance(effects,list) or effects=={})
                require(all(isinstance(e,dict) and isinstance(e.get("type_raw"),dict) for e in effects))
                if witness["status"]=="OBSERVED" and isinstance(witness["data"],dict) and witness["data"].get("active") is False:
                    require(not any(e["type_raw"].get("value")==10 for e in effects))
        elif row_kind=="SHARD_STATE":
            require(basis=="CALLBACK_AFTER_EVENT_UPPER_BOUND" and stamp==p.get("callback_observed_utc"))
        elif row_kind=="SCANNED_TARGET":
            require(basis=="CALLBACK_AFTER_EVENT_UPPER_BOUND" and stamp>=p.get("callback_observed_utc","~"))
        else:
            require(row_kind=="DEVICE_READBACK" and basis=="UNQUALIFIED"
                    and row["availability"]=="OBSERVED")
        if row_kind in {"PROGRESSION","TAROT_COLLECTION"}:
            try: from .residual_stats_quests import validate
            except ImportError: from residual_stats_quests import validate
        elif row_kind in {"POLICE_PHASE","STATUS_EFFECTS"}:
            try: from .residual_police_effect import validate
            except ImportError: from residual_police_effect import validate
        else:
            try: from .residual_camera_shard import validate
            except ImportError: from residual_camera_shard import validate
        try:
            if row_kind in synchronous: validate(row_kind,witness,emitted)
            else: validate(row_kind,witness,emitted,row)
        except (ValueError,TypeError,KeyError,AttributeError) as exc:
            raise ProtocolError("invalid residual witness") from exc
        return witness

    def _ncpd_menu_current(self, now):
        menu = self.facts.get("MENU_STATE")
        return (self.menu_gameplay and self.loading is False and menu is not None
                and self.ncpd_menu_source_at is not None
                and 0 <= now-menu[0] < 2.0
                and 0 <= self.utc_clock()-self.ncpd_menu_source_at < 2.0)

    def expire(self):
        now = self.clock()
        self.facts = {k: v for k, v in self.facts.items() if now - v[0] < (min(self.ttl, 2.0) if k == "WORLD_TIME" else self.ttl)}
        ncpd = self.facts.get(NCPD_KIND)
        if ncpd is not None and (not self._ncpd_menu_current(now)
                or not 0 <= now-ncpd[0] < min(self.ttl,NCPD_TTL)
                or not 0 <= self.utc_clock()-self.ncpd_source_at < NCPD_TTL):
            self.facts.pop(NCPD_KIND,None)
        if self.inventory_at is not None:
            ttl = INVENTORY_TTL if self.inventory_meta is not None else self.ttl
            expired = now - self.inventory_at >= ttl or now < self.inventory_at
            if self.inventory_meta is not None:
                age = self.utc_clock() - self.inventory_source_at
                expired = expired or not 0 <= age < ttl
            if expired:
                self.inventory = self.inventory_at = None

    def _inventory_current(self, f, now):
        """Commit one bounded acknowledged chain link, or raise before ACK.

        The reference example checks UTC and receipt age, not OS peer identity.
        Retain only the latest metadata and reconstructed multiset. Expiration
        revokes the baseline; a new complete root is the only recovery.
        """
        p, kind, mid = f["payload"], f["observation_type"], f["message_id"]
        m = f["provenance"].get("inventory_current_contract")
        require(self.inventory_current and isinstance(m, dict))
        prior = self.inventory_meta
        generation = prior["generation"] if prior is not None else 0
        sequence = prior["sequence"] if prior is not None else 0
        mandatory = {"version", "generation", "sequence", "revision"}
        if self.inventory_last_id is not None:
            mandatory.add("previous_id")
        negative = kind == "INVENTORY_UNAVAILABLE"
        root = kind == "INVENTORY_SNAPSHOT"
        if not negative:
            mandatory |= {"root_id", "state_id"}
        require(set(m) == mandatory and m.get("version") == "0.1"
                and integer(m.get("generation"), 1, CHAIN_CAP)
                and integer(m.get("sequence"), 1, CHAIN_CAP)
                and integer(m.get("revision"), 0, CHAIN_CAP)
                and m["sequence"] == sequence + 1
                and m.get("previous_id") == self.inventory_last_id
                and p.get("scope") == "player_transaction_inventory")
        if negative:
            require(m["generation"] == max(1,generation) and m["revision"] == 0
                    and set(p) == {"scope","reason"} and p.get("reason") in
                    {"READ_FAILED","PARTIAL","ENTRY_LIMIT","FRAME_LIMIT"})
            state, count, source_at = None, None, None
        else:
            require(self.menu_gameplay and self.loading is False
                    and identity(m.get("root_id")) and identity(m.get("state_id")))
            source_at = datetime.fromisoformat(f["timestamp"].replace("Z","+00:00")).timestamp()
            require(0 <= self.utc_clock()-source_at < INVENTORY_TTL)
            if root:
                require(m["generation"] == generation + 1 and m["revision"] == 1
                        and m["root_id"] == m["state_id"] == mid)
                state = snapshot(p)
                require(state is not None)
                count = p["entry_count"]
            else:
                require(prior is not None and self.inventory is not None
                        and self.inventory_source_at is not None
                        and source_at >= self.inventory_source_at
                        and m["generation"] == generation
                        and m["root_id"] == prior.get("root_id"))
                if kind == "INVENTORY_DELTA":
                    require(m["revision"] == prior["revision"] + 1 and m["state_id"] == mid)
                    state = delta(p,self.inventory)
                    require(state is not None)
                    count = sum(state.values())
                else:
                    require(kind == "INVENTORY_UNCHANGED"
                            and set(p) == {"scope","entry_count"}
                            and integer(p.get("entry_count"),0,MAX_ENTRIES)
                            and p["entry_count"] == self.inventory_count
                            and m["revision"] == prior["revision"]
                            and m["state_id"] == prior.get("state_id"))
                    # O(1) here: no state hashing/copy/rebuild for equality receipt.
                    state, count = self.inventory, self.inventory_count
        # State/metadata/receipt are committed together before returning the ACK.
        self.inventory = state
        self.inventory_count = count
        self.inventory_source_at = source_at
        self.inventory_at = now if state is not None else None
        self.inventory_meta = dict(m)
        self.inventory_last_id = mid
        return {"version":"0.1","generation":m["generation"],"sequence":m["sequence"],
                "revision":m["revision"]}

    def _ncpd_nearby(self, f, now):
        p=f["payload"]
        observed=ncpd_payload(p,f["provenance"],self.game_version)
        require(self.ncpd_nearby and p["sample_seq"]==self.ncpd_seq+1)
        boundary=not observed and p.get("reason") in NCPD_BOUNDARIES
        if boundary:
            require(self.ncpd_generation>0 and p["generation"]==self.ncpd_generation)
            self.ncpd_boundary=True
        else:
            require(self.menu_gameplay and self.loading is False
                    and p["generation"]==self.ncpd_generation+int(self.ncpd_boundary))
            self.ncpd_boundary=False
        if observed:
            source=datetime.fromisoformat(f["timestamp"].replace("Z","+00:00")).timestamp()
            require(self._ncpd_menu_current(now)
                    and 0<=self.utc_clock()-source<NCPD_TTL
                    and (self.ncpd_source_at is None or source>=self.ncpd_source_at))
            self.ncpd_source_at=source
            self.facts[NCPD_KIND]=(now,p)
        else:
            self.facts.pop(NCPD_KIND,None)
        self.ncpd_generation=p["generation"]
        self.ncpd_seq=p["sample_seq"]

    def accept(self, frame):
        self.expire()
        try:
            return self._accept(frame)
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
            self.close()
            raise ProtocolError("INVALID_FRAME") from None

    def _accept(self, f):
        require(not self.closed and isinstance(f, dict) and f.get("schema_version") == "0.03"
                and identity(f.get("session_id")) and timestamp(f.get("timestamp")))
        sid = f["session_id"]
        require(self.session is None or sid == self.session)
        if "control_type" in f:
            require(f["control_type"] == "heartbeat" and set(f) == {
                "control_type", "schema_version", "session_id", "timestamp"})
            self.session = sid
            return {"status": "heartbeat", "session_id": sid}
        require(f.get("game_id") == "cyberpunk-2077" and f.get("game_version") == self.game_version
                and f.get("source") == "chumpilot.cet"
                and all(identity(f.get(k)) for k in ("user_id", "run_id", "message_id"))
                and number(f.get("confidence")) and 0 <= f["confidence"] <= 1)
        ids = (f["user_id"], f["run_id"])
        require(self.ids is None or ids == self.ids)
        mid, kind = f["message_id"], f.get("observation_type")
        require(mid not in self.recent_set and isinstance(kind, str) and kind in KINDS)
        prov, p = f.get("provenance"), f.get("payload")
        require(isinstance(prov, dict) and prov.get("sensor") == "cyberpunk_runtime"
                and prov.get("adapter") == "chumpilot_cet" and text(prov.get("method"))
                and isinstance(p, dict))
        ack = None
        tagged = "inventory_current_contract" in prov
        require("ncpd_parallel_candidate" not in prov or kind==NCPD_KIND)
        require(not tagged or kind in INVENTORY_KINDS)
        if kind in INVENTORY_KINDS:
            require(tagged == self.inventory_current and (tagged or kind in {"INVENTORY_SNAPSHOT","INVENTORY_DELTA"}))
        now = self.clock()
        if kind == NATIVE_KIND:
            try:
                self._native_handoff(f,now)
            except (ValueError,TypeError,KeyError,AttributeError):
                # A rejected handoff cannot leave an older native review alive.
                if self.native_replay is not None:self.native_replay.invalidate()
                self.native_gap=True
                self.native_snapshot=None
                self.native_last=None
                raise
        elif kind == "MENU_STATE":
            require(type(p.get("is_menu")) is bool and type(p.get("is_loading")) is bool
                    and p.get("normalized_category") in {
                        "loading", "gameplay", "map", "inventory", "journal", "character",
                        "stats", "cyberware", "crafting", "vendor", "pause", "unknown", "other"}
                    and (p["normalized_category"] == "loading") == p["is_loading"])
            self.loading = p["is_loading"]
            self.menu_gameplay = not p["is_menu"] and not p["is_loading"] and p["normalized_category"] == "gameplay"
            if self.native_witness_0_3:
                if self.menu_gameplay:
                    self._native_review.gameplay(f["timestamp"],now,self.utc_clock())
                else:
                    self._native_review.leave()
                    if self.native_last is not None and "last_loss_scope" in self.native_last:
                        self.native_last=None
            if self.ncpd_nearby:
                self.ncpd_menu_source_at=datetime.fromisoformat(f["timestamp"].replace("Z","+00:00")).timestamp()
                if not self.menu_gameplay:
                    self.ncpd_boundary=True
                    self.facts.pop(NCPD_KIND,None)
            if not self.menu_gameplay:
                self.facts.pop("WORLD_TIME", None)
                if self.inventory_meta is not None:
                    self.inventory = self.inventory_at = None
            if self.loading:
                self.world_time_previous = None
                self.revoke_world()
        elif kind == NCPD_KIND:
            self._ncpd_nearby(f,now)
        elif kind == "WORLD_TIME":
            observed = world_time(p,self.world_time_seq)
            if observed:
                require(self.menu_gameplay and self.loading is False)
                old = self.world_time_previous
                total = p.get("world_seconds")
                if p["continuity"] in {"ADJACENT","AFTER_MENU","AFTER_POLL_GAP"} and old is not None and total is not None:
                    require(p.get("delta_world_seconds") == total-old)
                else:
                    require("delta_world_seconds" not in p)
                self.world_time_previous = total
                self.facts[kind] = (now,p)
            else:
                if p["reason"] != "menu": self.world_time_previous = None
                self.facts.pop(kind,None)
            self.world_time_seq = p["sample_seq"]
        elif kind == "JOURNAL_UNAVAILABLE":
            require(p.get("reason") in {"loading", "read_error", "session_boundary"}
                    and integer(p.get("generation")) and type(p.get("terminal")) is bool)
            self.facts.pop("ACTIVE_QUEST", None)
            self.facts.pop("ACTIVE_OBJECTIVE", None)
            if self.native_witness_0_3:
                self._native_review.root_anchor=False
            if p["reason"] in {"loading","session_boundary"}:
                self.facts.pop(NCPD_KIND,None)
                self.ncpd_boundary=True
        elif kind in INVENTORY_KINDS and tagged:
            ack = self._inventory_current(f, now)
        else:
            require(self.loading is False)
            if kind == "PLAYER_POSITION":
                require(point(p))
            elif kind == "COMBAT_STATE":
                require(type(p.get("in_combat")) is bool)
            elif kind in {"ACTIVE_QUEST", "ACTIVE_OBJECTIVE"}:
                prefix = "quest" if kind == "ACTIVE_QUEST" else "objective"
                title = "quest_title" if kind == "ACTIVE_QUEST" else "objective_text"
                require(type(p.get("active")) is bool)
                if p["active"]:
                    require(text(p.get(prefix + "_hash")) and text(p.get(title)))
                else:
                    require(p.get(prefix + "_hash") is None and p.get(title) is None)
            elif kind == "PLAYER_LIFE_STATE":
                require(number(p.get("health_current")) and number(p.get("health_max"))
                        and p["health_max"] > 0 and p.get("life_state") in {"alive", "dead"})
            elif kind == "CURRENT_WEAPON":
                require(type(p.get("equipped")) is bool
                        and (text(p.get("item_id")) if p["equipped"] else p.get("item_id") is None))
            elif kind == "VEHICLE_STATE":
                require(type(p.get("mounted")) is bool and p.get("role") in {"driver", "unknown"}
                        and (text(p.get("vehicle_id")) if p["mounted"] else p.get("vehicle_id") is None))
            elif kind == "CURRENT_DISTRICT":
                h = p.get("native_hierarchy")
                require(text(p.get("current_district_id")) and isinstance(h, list) and 1 <= len(h) <= 8
                        and all(isinstance(x, dict) and text(x.get("district_id")) for x in h)
                        and len({x["district_id"] for x in h}) == len(h)
                        and h[-1]["district_id"] == p["current_district_id"])
            elif kind == "TARGETED_ENTITY":
                require(type(p.get("present")) is bool
                        and (text(p.get("entity_id")) if p["present"] else p.get("entity_id") is None)
                        and (p.get("world_position") is None or point(p["world_position"]))
                        and (p.get("distance_m") is None or (number(p["distance_m"]) and p["distance_m"] >= 0)))
            elif kind == "INVENTORY_SNAPSHOT":
                self.inventory = snapshot(p)
                self.inventory_at = now if self.inventory is not None else None
            elif kind == "INVENTORY_DELTA":
                self.inventory = delta(p, self.inventory)
                self.inventory_at = now if self.inventory is not None else None
        # Never turn an invalidation or a partial inventory into a positive fact.
        if kind not in INVENTORY_KINDS | {"JOURNAL_UNAVAILABLE", "WORLD_TIME", NCPD_KIND, NATIVE_KIND}:
            self.facts[kind] = (now, p)
        if len(self.recent) >= 4096:
            self.recent_set.remove(self.recent.popleft())
        self.recent.append(mid)
        self.recent_set.add(mid)
        self.session, self.ids = sid, ids
        self.accepted += 1
        reply = {"status": "accepted", "message_id": mid}
        if ack is not None:
            reply["inventory_current_ack"] = ack
        return reply

    def summary(self):
        self.expire()
        return {"accepted": self.accepted, "native_handoff_review": (None if not self.native_handoff else
                 {"accepted_rows":self.native_total,"fresh_direct_rows":self.native_fresh,
                  "complete_stash_snapshots":self.native_complete_snapshots,
                  "integrity_gap":self.native_gap,"last":self.native_last}),
                "current_fact_types": sorted(self.facts),
                "inventory_entries": None if self.inventory is None else sum(self.inventory.values())}


def serve_connection(conn, window, idle_timeout=10.0):
    """Bounded JSONL framing; no raw input/output logging or filesystem writes."""
    buf = bytearray()
    conn.settimeout(0.5)
    last = time.monotonic()
    try:
        while time.monotonic() - last < idle_timeout:
            window.expire()
            try:
                data = conn.recv(65536)
            except socket.timeout:
                continue
            if not data:
                break
            buf.extend(data)
            while b"\n" in buf:
                end = buf.index(b"\n")
                require(0 < end <= MAX_FRAME)
                raw = bytes(buf[:end]).rstrip(b"\r")
                del buf[:end+1]
                frame = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                                   parse_constant=reject_constant)
                reply = window.accept(frame)
                conn.sendall(json.dumps(reply, separators=(",", ":")).encode() + b"\n")
                last = time.monotonic()  # only a completed valid frame resets idle time
            require(len(buf) <= MAX_FRAME)
    except (ValueError, TypeError, OverflowError, RecursionError):
        try:
            conn.sendall(b'{"status":"rejected","error":"invalid_frame"}\n')
        except OSError:
            pass
    except OSError:
        pass
    finally:
        window.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=20770)
    parser.add_argument("--game-version", choices=CANDIDATE_GAME_VERSIONS, default="2.5", help="expected declared candidate version, not native attestation")
    parser.add_argument("--ttl", type=float, default=10.0, help="example receive-age expiry, seconds")
    parser.add_argument("--inventory-current", action="store_true", help="admit optional acknowledged inventory chain")
    parser.add_argument("--ncpd-nearby", action="store_true", help="admit diagnostic nearby-only NCPD v0.2")
    parser.add_argument("--native-handoff", action="store_true", help="validate optional cp25-native-handoff/0.1; review ONLY")
    parser.add_argument("--native-witness", action="store_true", help="accept versioned 0.2 witness alongside 0.1, review ONLY")
    parser.add_argument("--native-witness-03", action="store_true", help="accept versioned 0.3 witness alongside 0.1/0.2, review ONLY")
    parser.add_argument("--native-witness-04", action="store_true", help="accept residual 0.4 witness; review ONLY")
    parser.add_argument("--idle-timeout", type=float, default=10.0,
                        help="disconnect idle peer; choose above the configured heartbeat interval")
    args = parser.parse_args()
    if args.native_witness and not args.native_handoff:
        parser.error("--native-witness requires --native-handoff")
    if args.native_witness_04 and not args.native_witness_03:
        parser.error("--native-witness-04 requires --native-witness-03")
    if args.native_witness_03 and not args.native_witness:
        parser.error("--native-witness-03 requires --native-witness")
    if not 1 <= args.port <= 65535 or not 0 < args.ttl <= 300 or not 0 < args.idle_timeout <= 600:
        parser.error("invalid bounds")
    # One connection at a time; every new connection has a fresh window.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", args.port))
        listener.listen(1)
        print("Listening on loopback; example only. Ctrl+C to stop.", flush=True)
        try:
            while True:
                conn, _ = listener.accept()
                with conn:
                    window = Window(args.ttl, inventory_current=args.inventory_current, ncpd_nearby=args.ncpd_nearby, native_handoff=args.native_handoff, native_witness=args.native_witness, native_witness_0_3=args.native_witness_03, native_witness_0_4=args.native_witness_04, game_version=args.game_version)
                    serve_connection(conn, window, args.idle_timeout)
                    print("Connection ended; accepted observations:", window.accepted, flush=True)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
