"""Native 0.3: historical getter and scoped Journal clocks. Offline LuaJIT only."""
import unittest
from pathlib import Path

try:
    from .expanded_contract import validate_candidate, validate_progression_stats
except ImportError:
    from expanded_contract import validate_candidate, validate_progression_stats

MOD = Path(__file__).resolve().parents[1] / "mod" / "DeepBideTelemetry"
T = "2026-12-13T04:36:00.001Z"


def sample():
    return {
        "contract_version":"0.3", "source_time_basis":"PRE_READ_LOWER_BOUND", "source_sample_utc":T,
        "row":{"contract":"cp25-native-candidate/0.3", "kind":"PROGRESSION",
               "producer_session":"e4566142-363d-46a1-ba7c-f546c0af7747", "sequence":2,
               "generation":1, "elapsed_ms":3000, "source":"PlayerDevelopmentSystem.GetDevelopmentData",
               "availability":"OBSERVED", "data":{"complete":True, "source_count":0, "perks":[]}},
        "progression_stats":{"source":"gameStatsSystem.GetStatValue",
                             "level":{"availability":"OBSERVED","value":33},
                             "street_cred":{"availability":"OBSERVED","value":0}},
    }


class SidecarTests(unittest.TestCase):
    def test_stats_not_inner_candidate_or_old_version(self):
        p=sample()
        validate_candidate(p["row"])
        self.assertEqual(validate_progression_stats(p),p["progression_stats"])
        p["row"]["data"]["level"]=p["progression_stats"]["level"]
        with self.assertRaises(ValueError):
            validate_candidate(p["row"])
        for v in ("0.1","0.2"):
            p=sample()
            p["contract_version"]=v
            with self.assertRaises(ValueError):
                validate_progression_stats(p)
            p.pop("progression_stats")
            self.assertIsNone(validate_progression_stats(p))

    def test_required_exact_keys_source_kind(self):
        for mutate in (
            lambda p: p.pop("progression_stats"),
            lambda p: p["progression_stats"].update(xp=0),
            lambda p: p["progression_stats"].pop("level"),
            lambda p: p["progression_stats"].update(source="PlayerDevelopmentSystem.GetDevelopmentData"),
            lambda p: p["row"].update(kind="STATUS_EFFECTS"),
            lambda p: p["row"].update(availability="UNKNOWN",reason="HOOK_UNAVAILABLE"),
            lambda p: p["row"].update(source="Game.GetStatsSystem"),
            lambda p: p.update(source_time_basis="CALLBACK_AFTER_EVENT_UPPER_BOUND"),
            lambda p: p.pop("source_sample_utc"),
        ):
            p=sample()
            mutate(p)
            with self.assertRaises(ValueError):
                validate_progression_stats(p)

    def test_fields_independent_and_typed_exactly(self):
        for key,lower in (("level",1),("street_cred",0)):
            p=sample()
            for value in (True,False,None,"2",2.0,2.1,lower-1,101,float("nan"),float("inf"),[]):
                p["progression_stats"][key]["value"]=value
                with self.assertRaises(ValueError):
                    validate_progression_stats(p)
            for value in (lower,100):
                p["progression_stats"][key]["value"]=value
                validate_progression_stats(p)
            p["progression_stats"][key]["availability"]="UNKNOWN"
            with self.assertRaises(ValueError):
                validate_progression_stats(p)
            p["progression_stats"][key].pop("value")
            self.assertEqual(validate_progression_stats(p)[key],{"availability":"UNKNOWN"})

    def test_perk_gap_independent_unqualified_never_observed(self):
        p=sample()
        p["row"].update(availability="UNKNOWN",reason="MODERN_PERK_SOURCE_UNAVAILABLE",data={"complete":False})
        validate_candidate(p["row"])
        self.assertEqual(validate_progression_stats(p)["level"]["value"],33)
        p.update(source_time_basis="UNQUALIFIED")
        p.pop("source_sample_utc")
        with self.assertRaises(ValueError):
            validate_progression_stats(p)
        for k in ("level","street_cred"):
            p["progression_stats"][k]={"availability":"UNKNOWN"}
        validate_progression_stats(p)


BOOT=r"""
early="2026-12-13T04:36:00.001Z"
late="2026-12-13T04:36:00.009Z"
clockValue=early
rows={}
trace={}
function mark(k) trace[#trace+1]=k end
function clock() mark("clock"); return clockValue end
function sink(row,bound,basis,stats,legacy)
  if row.kind=="PROGRESSION" or row.kind=="TRACKED_ROOT_STATE" or row.kind=="ROOT_JOURNAL_READBACK" then
    rows[#rows+1]={row=row,bound=bound,basis=basis,stats=stats,legacy=legacy}
    mark(row.kind)
  end
  return true
end
Game={}
function start(witness,modern)
  r=M.new(sink,nil,clock,witness,modern)
  r:resume()
  nativeCandidate25=r
end
"""

STATS=r"""
hash=18446744073709551614ULL
player={GetEntityID=function() mark("entity"); return {hash=hash} end}
gameStatIDType={EntityID=0}
gamedataStatType={Level=945,StreetCred=1518}
gamedataProficiencyType={CoolSkill=7}
StatsObjectID={new=function(v)
  mark("id")
  assert(v.entityHash==18446744073709551614ULL and v.idType==0)
  return v
end}
level=27; cred=9; statCalls=0; devCalls=0
local statsSystem={GetStatValue=function(_,obj,k)
  assert(obj.entityHash==18446744073709551614ULL and obj.idType==0)
  statCalls=statCalls+1
  if k==945 then mark("level"); if failLevel then error("missing") end; return level end
  if k==1518 then mark("cred"); if failCred then error("missing") end; return cred end
  error("unexpected stat")
end}
Game.GetStatsSystem=function() mark("system"); return statsSystem end
local dev={
  GetDevelopmentData=function()
    mark("perks"); devCalls=devCalls+1
    if noPerks then error("missing perks") end
    return {attributesData={{type=1,unlockedPerks={}}}}
  end,
  GetAttributes=function() return {{attributeName=1,value=5}} end,
  GetProficiencyLevel=function(_,p,k) if k==7 then return 44 end end
}
Game.GetScriptableSystemsContainer=function()
  return {Get=function(_,name) if name=="PlayerDevelopmentSystem" then return dev end end}
end
function poll()
  local before=devCalls
  for i=1,40 do
    r:tick(0.5,player)
    if devCalls>before then return rows[#rows] end
  end
  error("no progression poll")
end
function checkField(f,n)
  if n==nil then assert(f.availability=="UNKNOWN" and f.value==nil)
  else assert(f.availability=="OBSERVED" and f.value==n) end
end
"""

JOURNAL=r"""
config={}
lastValues={}
function noop() end
reportOnce=noop
invalidateJournal=noop
sendObservation=noop
journalHash=noop
objectiveText=noop
questTitle=noop
function sourceTimestampUtc() mark("observedAt"); return clockValue end
local function entry(hash,class,parent,state)
  return {h=hash,GetClassName=function() return class end,parent=parent,state=state}
end
root=entry(301,"gameJournalQuest",nil,2)
phase=entry(302,"gameJournalQuestPhase",root)
leaf=entry(303,"gameJournalQuestObjective",phase)
tracked=leaf
manager={
  GetTrackedEntry=function()
    mark("selection")
    clockValue=late
    if failJournal then error("no entry API") end
    return tracked
  end,
  GetEntryHash=function(_,e) return e.h end,
  GetParentEntry=function(_,e) return e and e.parent end,
  GetEntryState=function(_,e) mark("state"); return e.state end,
  GetEntry=function(_,h) if h==301 then return root end end
}
Game.GetJournalManager=function() mark("manager"); return manager end
"""


class NativeReaderTests(unittest.TestCase):
    def setUp(self):
        try:
            from lupa.luajit21 import LuaRuntime
        except ImportError:
            self.skipTest("LuaJIT 2.1 unavailable")
        lua=LuaRuntime(unpack_returned_tuples=True)
        lua.globals().M=lua.execute((MOD/"native_candidate_25.lua").read_text(encoding="utf-8"))
        lua.execute(BOOT)
        self.lua=lua

    def journal(self,test):
        # Exercise the actual init.lua caller, not a reconstruction of its clock order.
        src=(MOD/"init.lua").read_text(encoding="utf-8")
        i=src.index("local function observeJournal(player, worldReady)")
        fn=src[i:src.index("\nend\n",i)+5]
        self.lua.execute(JOURNAL+"\n"+fn+"\n"+test)

    def test_batch02_uint64_and_pre_read_clock(self):
        self.lua.execute(STATS+r"""
        start(true,true)
        local a=poll()
        assert(a.bound==early and a.basis=="PRE_READ_LOWER_BOUND" and statCalls==2)
        assert(a.row.availability=="OBSERVED" and a.row.data.skills.CoolSkill.value==44)
        assert(a.row.contract=="cp25-native-candidate/0.3" and a.row.data.level==nil and a.row.data.street_cred==nil)
        assert(a.stats.source=="gameStatsSystem.GetStatValue")
        checkField(a.stats.level,27); checkField(a.stats.street_cred,9)
        assert(table.concat(trace,","):find("clock,system,entity,id,level,cred,perks,PROGRESSION",1,true))
        """)

    def test_stat_only_delta_and_negative_bypass_dedup_without_retiming(self):
        self.lua.execute(STATS+r"""
        start(true,true)
        poll(); assert(#rows==1)
        clockValue=late; poll(); assert(#rows==1 and rows[1].bound==early)
        cred=0; local b=poll(); assert(#rows==2 and b.bound==late)
        checkField(b.stats.level,27); checkField(b.stats.street_cred,0)
        failLevel=true; local c=poll(); assert(#rows==3)
        checkField(c.stats.level,nil); checkField(c.stats.street_cred,0)
        level=1; failLevel=false; failCred=true
        local d=poll(); assert(#rows==4)
        checkField(d.stats.level,1); checkField(d.stats.street_cred,nil)
        """)

    def test_stat_and_perk_failures_isolated(self):
        self.lua.execute(STATS+r"""
        start(true,true)
        noPerks=true; local a=poll()
        assert(a.row.availability=="UNKNOWN" and a.row.reason=="MODERN_PERK_SOURCE_UNAVAILABLE")
        checkField(a.stats.level,27); checkField(a.stats.street_cred,9)
        noPerks=false; gamedataStatType.StreetCred=nil
        local b=poll(); assert(b.row.availability=="OBSERVED")
        checkField(b.stats.level,27); checkField(b.stats.street_cred,nil)
        gamedataStatType.StreetCred=1518; gamedataStatType.Level=nil
        local c=poll(); checkField(c.stats.level,nil); checkField(c.stats.street_cred,9)
        hash=0; local d=poll()
        checkField(d.stats.level,nil); checkField(d.stats.street_cred,nil)
        assert(statCalls==4)
        """)

    def test_stat_ranges_nan_fraction_and_non_numeric_refused(self):
        self.lua.execute(STATS+r"""
        start(true,true)
        for _,bad in ipairs({false,"1",0/0,math.huge,-math.huge,101,2.4,-1}) do
          level=bad; cred=bad
          local a=poll(); checkField(a.stats.level,nil); checkField(a.stats.street_cred,nil)
        end
        level=0; cred=100; local b=poll()
        checkField(b.stats.level,nil); checkField(b.stats.street_cred,100)
        level=100; cred=0; local c=poll()
        checkField(c.stats.level,100); checkField(c.stats.street_cred,0)
        """)

    def test_no_stat_read_or_invention_without_bound(self):
        self.lua.execute(STATS+r"""
        start(true,true); clockValue=nil
        local a=poll()
        assert(a.bound==nil and a.basis==nil and statCalls==0)
        checkField(a.stats.level,nil); checkField(a.stats.street_cred,nil)
        clockValue=early; local b=poll()
        assert(#rows==2 and b.bound==early and statCalls==2)
        checkField(b.stats.level,27); checkField(b.stats.street_cred,9)
        """)

    def test_pre_selection_bound_whole_root_readback_absence_and_error(self):
        self.journal(r"""
        start(true,true); observeJournal({},true)
        assert(trace[1]=="observedAt" and trace[2]=="manager" and trace[3]=="selection")
        assert(rows[1].row.data.entry_hash==301 and rows[1].row.data.native_state.value==2)
        assert(rows[1].bound==early and rows[1].basis=="PRE_READ_LOWER_BOUND")
        tracked=nil; root.state=3; clockValue="2026-12-13T04:36:00.005Z"
        observeJournal({},true)
        local b,c=rows[2],rows[3]
        assert(b.row.kind=="ROOT_JOURNAL_READBACK" and b.row.data.entry_hash==301)
        assert(b.row.data.native_state.value==3 and b.row.data.consequence=="UNKNOWN")
        assert(c.row.kind=="TRACKED_ROOT_STATE" and c.row.availability=="ABSENT")
        assert(b.bound=="2026-12-13T04:36:00.005Z" and c.bound==b.bound)
        assert(b.basis=="PRE_READ_LOWER_BOUND" and c.basis==b.basis)
        failJournal=true; clockValue=early; observeJournal({},true)
        assert(rows[4].row.availability=="UNAVAILABLE" and rows[4].bound==early)
        assert(not table.concat(trace,","):find("clock",1,true))
        """)

    def test_missing_selection_timestamp_never_replaced_late(self):
        self.journal(r"""
        start(true,true); clockValue=nil; observeJournal({},true)
        assert(#rows==1 and rows[1].bound==nil and rows[1].basis==nil)
        r:journal_unavailable("bad")
        assert(#rows==2 and rows[2].bound==nil)
        assert(not table.concat(trace,","):find("clock",1,true))
        """)

    def test_legacy_profiles_no_extra_getters_or_wire_reinterpretation(self):
        self.lua.execute(STATS)
        self.journal(r"""
        for _,profile in ipairs({false,true}) do
          rows={}; clockValue=early; start(profile,false)
          observeJournal({},true)
          assert(#rows==1 and rows[1].legacy==nil)
          if profile then assert(rows[1].bound==late and rows[1].basis=="PRE_READ_LOWER_BOUND")
          else assert(rows[1].bound==nil) end
          r:journal_unavailable(early); assert(rows[2].bound==nil)
          local a=poll()
          assert(statCalls==0 and a.stats==nil and a.row.data.level==nil and a.row.data.street_cred==nil)
        end
        assert(not pcall(M.new,sink,nil,clock,false,true))
        """)


if __name__=="__main__":
    unittest.main()
