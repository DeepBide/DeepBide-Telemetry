"""02.D T13/T06: actual 0.4 native scheduler/sink and strict review contract."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import unittest

from residual_stats_quests import validate


MOD = Path(__file__).resolve().parents[1] / "mod" / "DeepBideTelemetry"
EARLY = "2026-12-13T04:36:00.001Z"
EMITTED = "2026-12-13T04:36:00.009Z"
V, Q = "PROGRESSION", "TAROT_COLLECTION"
BOOT = r"""
local stamp = "2026-12-13T04:36:00.001Z"
local stamp2 = "2026-12-13T04:36:00.003Z"
local function clock()
  if not noClock then return newTime and stamp2 or stamp end
end
nativeHash = 18446744073709551614ULL
player = {GetEntityID=function() return {hash=nativeHash} end}
gameStatIDType={EntityID=0}
gamedataStatType={Level=945,StreetCred=1518,Armor=33,ArmorMultBonus=35,MeleeResistance=992,CarryCapacity=400}
values={[33]=111.25,[35]=.125,[992]=-1.5,[400]=0,[945]=42,[1518]=24}
StatsObjectID={new=function(v)
  builds=builds+1
  if wrongID then v.entityHash=2ULL end
  return v
end}
Game={}
Game.GetStatsSystem=function()
  if noStats then return nil end
  return {GetStatValue=function(_,obj,k)
    if k~=945 and k~=1518 then
      vReads=vReads+1
      assert(obj.entityHash==nativeHash and obj.idType==0)
    end
    if k==throwStat then error("getter threw") end
    return values[k]
  end}
end
gameJournalRequestStateFilter={new=function(f) return f end}
gameJournalRequestContext={new=function(c)
  if brokenFilter then c.stateFilter.succeeded=true end
  return c
end}
active={{h=-1,s=2},{h=7,s={value=2}}}
local journal={
  GetEntryHash=function(_,entry) hashReads=hashReads+1;return entry.h end,
  GetEntryState=function(_,entry) return entry.s end,
  GetQuests=function(_,ctx)
    questReads=questReads+1
    local f=ctx.stateFilter
    assert(f.active and f.inactive==false and f.succeeded==false and f.failed==false)
    if sourceThrows then error("no source") end
    if returnsFalse then return false,active end
    if viaOut then return true,active end
    return active
  end,
  GetTarots=function(_,ctx)
    if noTarot then return nil end
    return {{h=90,s=3,GetIndex=function() return 0 end}}
  end
}
Game.GetJournalManager=function() if not noJournal then return journal end end
function start(enabled)
  builds,vReads,questReads,hashReads=0,0,0,0
  received={}
  local function sink(row,t,basis,prog,legacy,residual)
    if row.kind=="PROGRESSION" or row.kind=="TAROT_COLLECTION" then
      local rows=received[row.kind] or {}
      received[row.kind]=rows
      rows[#rows+1]={row=row,bound=t,basis=basis,stats=prog,legacy=legacy,w=residual}
    end
    return true
  end
  r=M.new(sink,nil,clock,true,true,enabled)
  r:resume()
end
function poll(kind)
  local n=received[kind] and #received[kind] or 0
  for i=1,130 do
    r:tick(0.5,player)
    if received[kind] and #received[kind]>n then return received[kind][n+1] end
  end
  error("no emitted "..kind)
end
"""


def _plain(obj):
    if not hasattr(obj, "items"):
        return obj
    values = {k: _plain(v) for k, v in obj.items()}
    if values and set(values) == set(range(1, len(values)+1)):
        return [values[i] for i in range(1, len(values)+1)]
    return values


class ResidualReaders(unittest.TestCase):
    def lua(self, setup="", enabled=True):
        try:
            from lupa.luajit21 import LuaRuntime
        except ImportError:
            self.skipTest("LuaJIT 2.1 unavailable")
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().M = lua.execute((MOD / "native_candidate_25.lua").read_text(encoding="utf-8"))
        lua.execute(BOOT)
        lua.execute(setup)
        lua.globals().start(enabled)
        return lua

    def read(self, kind, setup="", status="OBSERVED"):
        lua = self.lua(setup)
        receipt = _plain(lua.globals().poll(kind))
        witness = receipt["w"]
        self.assertEqual(receipt["basis"], "PRE_READ_LOWER_BOUND")
        self.assertEqual(receipt["bound"], witness["source_sample_utc"])
        self.assertEqual(witness["status"], status)
        self.assertIs(validate(kind, witness, EMITTED), witness)
        return lua, receipt

    def test_stats_reuse_uint64_without_item_or_perk_dependency(self):
        lua, receipt = self.read(V)
        self.assertEqual((lua.globals().builds, lua.globals().vReads), (1, 4))
        self.assertEqual(receipt["stats"]["level"]["value"], 42)
        self.assertEqual(receipt["row"]["availability"], "UNKNOWN")
        self.assertNotIn("stats", receipt["row"]["data"])
        d = receipt["w"]["data"]
        self.assertEqual((d["subject"], d["entity_id"]), ("V", "18446744073709551614"))
        self.assertEqual({k:v["value"] for k, v in d["stats"].items()},
                         {"Armor":111.25, "ArmorMultBonus":.125, "MeleeResistance":-1.5, "CarryCapacity":0})

    def test_stats_partial_loss_explicit_and_independent(self):
        for setup in ("values[33]=math.huge", "values[33]=0/0", "values[33]=10000001",
                      "values[33]=true", "throwStat=33", "gamedataStatType.Armor=35"):
            with self.subTest(setup=setup):
                _, receipt = self.read(V, setup, "UNKNOWN")
                w = receipt["w"]
                self.assertEqual(w["reason"], "V_STATS_PARTIAL")
                self.assertEqual(w["data"]["stats"]["Armor"], {"availability":"UNKNOWN"})
                self.assertEqual(w["data"]["stats"]["ArmorMultBonus"]["value"], .125)

    def test_missing_or_mismatched_player_has_no_stats(self):
        for setup, status, reason in (("nativeHash=0", "UNAVAILABLE", "V_SUBJECT"),
                                      ("nativeHash=9007199254740992", "UNAVAILABLE", "V_SUBJECT"),
                                      ("noStats=true", "UNAVAILABLE", "V_STATS_SOURCE"),
                                      ("wrongID=true", "UNKNOWN", "V_STATS_IDENTITY")):
            lua, receipt = self.read(V, setup, status)
            self.assertEqual(lua.globals().vReads, 0)
            self.assertEqual((receipt["w"]["reason"],receipt["w"]["data"]), (reason, {}))

    def test_active_only_atomic_sorted_independent_of_tarot_and_tracking(self):
        lua, r = self.read(Q,"noTarot=true;viaOut=true")
        self.assertEqual(r["row"]["availability"],"UNAVAILABLE")
        self.assertEqual(lua.globals().questReads, 1)
        self.assertEqual(r["w"]["data"], {"scope":"ACTIVE_ONLY","complete":True,"source_count":2,"read_count":2,
                         "entries":[{"entry_hash":7,"state_raw":2},{"entry_hash":4294967295,"state_raw":2}]})
        _, r = self.read(Q,"active={}")
        self.assertEqual(r["w"]["data"]["source_count"],0)
        self.assertTrue(r["w"]["data"]["complete"])

    def test_no_partial_data_no_terminal_or_zero_inference(self):
        for setup in ("active[1].s=3", "active[1].s=4", "active[1].s=nil",
                      "active[2].h=4294967295", "active[2].h=0", "active[2].h=4294967296",
                      "active[3]={}", "active[5]=active[2]", "active.n=2"):
            with self.subTest(setup=setup):
                _, r = self.read(Q, setup, "UNKNOWN")
                self.assertEqual((r["w"]["reason"],r["w"]["data"]),("QUEST_PARTIAL",{}))

    def test_no_unsafe_query_or_swallowed_tarot(self):
        for setup in ("brokenFilter=true", "noJournal=true", "sourceThrows=true", "returnsFalse=true"):
            lua, r = self.read(Q, setup, "UNAVAILABLE")
            self.assertEqual(r["w"]["data"], {})
            if setup == "brokenFilter=true":
                self.assertEqual(lua.globals().questReads, 0)
            if setup != "noJournal=true":
                self.assertEqual(r["row"]["availability"], "OBSERVED")

    def test_collection_size_and_cpu_budgets_are_fail_closed(self):
        many = "active={};for i=1,256 do active[i]={h=4294967296-i,s=2} end;os.clock=function() return 0 end"
        _, r = self.read(Q, many)
        self.assertEqual(len(r["w"]["data"]["entries"]),256)
        self.assertLess(len(json.dumps(r, separators=(",",":"))), 32768)
        for setup in (many+";active[257]={h=42,s=2}", "os.clock=nil",
                      "t=0;os.clock=function() t=t+0.02;return t end"):
            lua, r = self.read(Q, setup, "UNKNOWN")
            self.assertEqual((r["w"]["reason"], r["w"]["data"]), ("QUEST_BUDGET", {}))
            self.assertEqual(r["row"]["availability"], "OBSERVED")

    def test_off_or_unbounded_never_queries_residual_sources(self):
        for setup, enabled in (("",False), ("noClock=true",True)):
            lua = self.lua(setup,enabled)
            for k in (V,Q):
                self.assertNotIn("w", _plain(lua.globals().poll(k)))
            self.assertEqual((lua.globals().vReads,lua.globals().questReads),(0,0))

    def test_only_residual_changed_participates_in_dedup(self):
        for kind, delta, counter in ((V,"values[33]=98.25","builds"),(Q,"active[2].h=6","questReads")):
            lua, before = self.read(kind)
            reads = lua.globals()[counter]
            lua.execute(delta + ";newTime=true")
            after = _plain(lua.globals().poll(kind))
            self.assertEqual(lua.globals()[counter], reads+1)
            self.assertEqual(after["row"]["data"], before["row"]["data"])
            self.assertNotEqual(after["w"]["data"], before["w"]["data"])
            self.assertNotEqual(after["w"]["source_sample_utc"], EARLY)
            validate(kind, after["w"], EMITTED)

    def test_validator_cross_route_bad_clock_metadata_and_privacy(self):
        for kind, wrong in ((V,Q),(Q,V)):
            _, r = self.read(kind)
            w = r["w"]
            with self.assertRaises(ValueError):
                validate(wrong, w, EMITTED)
            for bad in (dict(w,source="other"),dict(w,kind="other"),dict(w,reason=None),
                        dict(w,source_sample_utc="2026-12-13T04:36:00.010Z"),
                        dict(w,source_sample_utc="2026-12-13T04:36:00Z"),
                        dict(w,data=dict(w["data"],title="hidden"))):
                with self.assertRaises(ValueError):
                    validate(kind, bad, EMITTED)

    def test_validator_subject_identity_and_type_integrity(self):
        _, r = self.read(V)
        for bad in ("0", "012", "-1", 1, "18446744073709551616"):
            w = deepcopy(r["w"])
            w["data"]["entity_id"] = bad
            with self.assertRaises(ValueError):
                validate(V, w, EMITTED)
        for bad in ({"stat_type":35}, {"value":False}, {"value":float("inf")}, {"value":float("nan")},
                    {"value":10_000_001}, {"availability":"UNKNOWN"}, {"item_id":"garment"}):
            w = deepcopy(r["w"])
            w["data"]["stats"]["Armor"].update(bad)
            with self.assertRaises(ValueError):
                validate(V, w, EMITTED)
        w = deepcopy(r["w"])
        w["data"]["subject"] = "ITEM"
        with self.assertRaises(ValueError):
            validate(V, w, EMITTED)

    def test_validator_quest_scope_uniqueness_and_loss(self):
        _, r = self.read(Q)
        d = r["w"]["data"]
        for bad in ({"scope":"ALL"}, {"read_count":1}, {"source_count":False}, {"complete":False},
                    {"entries":d["entries"][::-1]}, {"entries":[d["entries"][0]]*2},
                    {"entries":[{"entry_hash":7,"state_raw":3},d["entries"][1]]},
                    {"entries":[{"entry_hash":True,"state_raw":2},d["entries"][1]]}):
            with self.assertRaises(ValueError):
                validate(Q, dict(r["w"],data=dict(d,**bad)), EMITTED)
        with self.assertRaises(ValueError):
            validate(Q, dict(r["w"],status="UNKNOWN",reason="QUEST_PARTIAL"), EMITTED)


if __name__ == "__main__":
    unittest.main()
