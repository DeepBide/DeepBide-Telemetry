"""02.D T17/T15: actual producer jobs and delivery shapes, synthetic adapters."""
from pathlib import Path
import unittest

try:
    from .residual_police_effect import validate
except ImportError:
    from residual_police_effect import validate

MOD = Path(__file__).resolve().parents[1] / "mod" / "DeepBideTelemetry"
T = "2026-12-13T04:36:00.001Z"
EMIT = "2026-12-13T04:36:00.009Z"
P, E = "POLICE_PHASE", "STATUS_EFFECTS"
ID = "18446744073709551614"


def sample(k, value=False):
    if k == P:
        return {"source_sample_utc": T, "kind": "POLICE_LOCATION_KNOWLEDGE", "status": "OBSERVED",
                "source": "PreventionSystem.IsPoliceUnawareOfThePlayerExactLocation",
                "data": {"exact_location_unknown": value}}
    return {"source_sample_utc": T, "kind": "PLAYER_BURNING", "status": "OBSERVED",
            "source": "gameStatusEffectSystem.HasStatusEffectOfTypeName",
            "data": {"player_entity_id": ID, "effect_type": "Burning", "active": value}}


class Contract(unittest.TestCase):
    def test_strict_envelope_and_clock(self):
        for k in (P, E):
            for value in (True, False):
                self.assertEqual(validate(k, sample(k, value), EMIT), sample(k, value))
            for bad in (0, 1, None, "true", [], {}, 0.0):
                with self.assertRaises(ValueError):
                    validate(k, sample(k, bad), EMIT)
            for change in (dict(kind="CAMERA"), dict(source="other"), dict(reason=None), dict(added=True),
                           dict(source_sample_utc="2026-13-13T12:05:00.001Z"),
                           dict(source_sample_utc="2026-12-13T04:36:00.010Z"),
                           dict(source_sample_utc="2026-12-13T04:36:00Z"),
                           dict(status="UNKNOWN"), dict(data=[]), dict(status=[])):
                with self.assertRaises(ValueError):
                    validate(k, {**sample(k), **change}, EMIT)
            for remove in sample(k):
                w = sample(k)
                del w[remove]
                with self.assertRaises(ValueError):
                    validate(k, w, EMIT)
            for bad in (E if k == P else P, "STATUS_EFFECT_WITNESS", [], None):
                with self.assertRaises(ValueError):
                    validate(bad, sample(k), EMIT)

    def test_closed_fields_and_subject(self):
        for k, changes in [
            (P, (dict(x=0.1), dict(chasing=True), dict(known=False))),
            (E, (dict(effect_type="BaseStatusEffect.Burning"), dict(effect_type="Overheat"),
                 dict(record_id="unproven"), dict(player_entity_id="0"), dict(player_entity_id="01"),
                 dict(player_entity_id=1), dict(player_entity_id=str(2**64)), dict(player_entity_id="4ULL"))),
        ]:
            for change in changes:
                w = sample(k)
                w["data"].update(change)
                with self.assertRaises(ValueError):
                    validate(k, w, EMIT)

    def test_loss_is_not_false(self):
        for k, code, status in (
            (P, "POLICE_LOCATION_SOURCE", "UNAVAILABLE"), (P, "POLICE_LOCATION_UNRESOLVED", "UNKNOWN"),
            (E, "BURNING_SOURCE", "UNAVAILABLE"), (E, "BURNING_DISAGREEMENT", "UNKNOWN"),
            (E, "BURNING_UNRESOLVED", "UNKNOWN"), (E, "BURNING_IDENTITY", "UNKNOWN"),
        ):
            w = dict(sample(k), status=status, reason=code, data={})
            self.assertIs(validate(k, w, EMIT), w)
            for change in (dict(status="ABSENT"), dict(status="OBSERVED"), dict(reason="OTHER"),
                           dict(status="UNKNOWN" if status == "UNAVAILABLE" else "UNAVAILABLE"),
                           dict(data=sample(k)["data"])):
                with self.assertRaises(ValueError):
                    validate(k, {**w, **change}, EMIT)


BOOT = r"""
local early="2026-12-13T04:36:00.001Z"
local late="2026-12-13T04:36:00.009Z"
stamp=early
playerID={hash=18446744073709551614ULL}
player={GetEntityID=function() return playerID end}
location=false; burn=false; found=0; types=0; received={}; hooks={}; list={}
function ObserveAfter(cls,m,f) hooks[cls.."."..m]=f end
function record(t,missing)
  return {
    GetID=function() if not missing then return {hash=432,length=7} end end,
    StatusEffectType=function() return {Type=function() return {value=t} end} end
  }
end
function effect(t,missing)
  return {GetRecord=function() return record(t,missing) end}
end
function populate(n,t)
  list={}
  for i=1,n do list[i]=effect(t) end
end
local prevention={
  GetHeatStageAsInt=function() stamp=late; return heat end,
  GetStarState=function() return star end,
  IsChasingPlayer=function() return chase end,
  IsPoliceUnawareOfThePlayerExactLocation=function()
    found=found+1
    if errPolice then error("unavailable") end
    return location
  end
}
local system={
  GetAppliedEffects=function(_,id)
    assert(id==playerID)
    stamp=late
    if errList then error("missing") end
    if failedList then return false,{} end
    if pairList then return true,list end
    return list
  end,
  HasStatusEffectOfTypeName=function(_,id,name)
    assert(id==playerID and name=="Burning")
    types=types+1
    if errType then error("lookup") end
    return burn
  end
}
Game={
  GetPlayer=function() return player end,
  GetScriptableSystemsContainer=function()
    return {Get=function(_,name) if name=="PreventionSystem" and not noPolice then return prevention end end}
  end,
  GetStatusEffectSystem=function() if not noSystem then return system end end
}
function start(v)
  received={}
  local function sink(row,bound,basis,stats,legacy,extra)
    received[row.kind]={row=row,bound=bound,basis=basis,extra=extra}
    return true
  end
  r=M.new(sink,nil,function() if not noClock then return stamp end end,true,v>=3,v>=4)
  r:register();r:resume()
end
function poll(kind)
  for i=1,128 do
    stamp=early
    r:tick(0.5,player)
    if received[kind] then return received[kind] end
  end
  error("missing "..kind)
end
function check(a)
  assert(a.bound==early and a.basis=="PRE_READ_LOWER_BOUND")
  assert(a.extra.source_sample_utc==a.bound and a.row.contract=="cp25-native-candidate/0.3")
end
P="POLICE_PHASE"; E="STATUS_EFFECTS"
"""


def unpack_lua(x):
    return {k: unpack_lua(v) for k,v in x.items()} if hasattr(x, "items") else x


class Collector(unittest.TestCase):
    def setUp(self):
        try:
            from lupa.luajit21 import LuaRuntime
        except ImportError:
            self.skipTest("LuaJIT 2.1 unavailable")
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().M = self.lua.execute((MOD/"native_candidate_25.lua").read_text(encoding="utf-8"))
        self.lua.execute(BOOT)

    def run_case(self, k, case):
        a = self.lua.execute(case)
        if a.extra is not None:
            extra = unpack_lua(a.extra)
            self.assertEqual(validate(k, extra, EMIT), extra)
        return a

    def test_police_boolean_raw_and_independent(self):
        for value in (True, False):
            a = self.run_case(P, f"location={str(value).lower()};start(4);local a=poll(P);check(a);return a")
            self.assertEqual(unpack_lua(a.extra), sample(P, value))
            self.assertEqual(a.row.availability, "UNAVAILABLE")
            self.assertIsNone(a.row.data.exact_location_unknown)

    def test_police_failure_does_not_change_other_observations(self):
        for failure in ("location=0", "location=nil", "location='false'", "errPolice=true"):
            a = self.run_case(P, failure+";heat=0;chase=false;start(4);return poll(P)")
            self.assertEqual(a.row.availability, "OBSERVED")
            self.assertIs(a.row.data.chasing.value, False)
            self.assertEqual(a.extra.reason, "POLICE_LOCATION_UNRESOLVED")
        a = self.run_case(P, "noPolice=true;start(4);return poll(P)")
        self.assertEqual(a.extra.status, "UNAVAILABLE")

    def test_complete_reuses_list_without_extra_getter(self):
        for phase in ("list={}", "populate(32,10)", "pairList=true;populate(4,33)"):
            a = self.run_case(E, phase+";start(4);local a=poll(E);assert(types==0);return a")
            self.assertIs(a.row.data.complete, True)
            self.assertIsNone(a.extra)
            if a.row.data.source_count == 32:
                self.assertEqual(a.row.data.effects[1].type_raw.value, 10)

    def test_callback_keeps_original_time_semantics_and_player_filter(self):
        self.lua.execute(r"""
          start(4)
          local a="PlayerPuppet.OnStatusEffectApplied"
          local b="PlayerPuppet.OnStatusEffectRemoved"
          local k="STATUS_EFFECT_WITNESS"
          local evt={staticData=record(10,true)}
          hooks[a]({GetEntityID=function() return {hash=1} end},evt)
          assert(received[k]==nil)
          hooks[a](player,evt)
          assert(received[k].row.data.type_raw.value==10 and received[k].row.data.applied==true)
          assert(received[k].basis=="CALLBACK_AFTER_EVENT_UPPER_BOUND" and received[k].extra==nil)
          hooks[b](player,evt)
          assert(received[k].row.data.type_raw.value==10 and received[k].row.data.applied==false and types==0)
        """)

    def test_partial_or_failed_list_is_not_named_absence(self):
        for phase in ("populate(33,33)", "list={effect(33,true)}", "list={effect(67)}",
                      "list={effect(66)}", "list={[4]=effect(33)}", "list={unknown=true}",
                      "list={{}}", "failedList=true", "errList=true"):
            a = self.run_case(E, phase+";burn=true;types=0;start(4);local a=poll(E);check(a);assert(types==1);return a")
            self.assertIs(a.row.data.complete, False)
            self.assertNotEqual(a.row.availability, "OBSERVED")
            self.assertEqual(unpack_lua(a.extra), sample(E, True))
        a = self.run_case(E, "burn=false;start(4);return poll(E)")
        self.assertEqual(unpack_lua(a.extra), sample(E, False))

    def test_missing_identity_or_type_is_not_false(self):
        for bad in ("0", "nil", "'01'", "'18446744073709551616'", "9007199254740992"):
            a = self.run_case(E, "playerID={hash="+bad+"};start(4);local a=poll(E);assert(types==0);return a")
            self.assertEqual(a.extra.reason, "BURNING_IDENTITY")
        self.lua.execute("playerID={hash=18446744073709551614ULL};list=nil")
        for bad in ("burn=nil", "burn=0", "burn='true'", "errType=true"):
            a = self.run_case(E, bad+";start(4);return poll(E)")
            self.assertEqual(a.extra.reason, "BURNING_UNRESOLVED")
        a = self.run_case(E, "noSystem=true;start(4);return poll(E)")
        self.assertEqual(a.extra.reason, "BURNING_SOURCE")

    def test_conflicting_partial_list_and_named_type_do_not_assert_false(self):
        a = self.run_case(E, "populate(33,10);burn=false;start(4);return poll(E)")
        self.assertEqual(a.extra.reason, "BURNING_DISAGREEMENT")

    def test_legacy_and_lost_clock_do_not_invoke_extra_getters(self):
        for cfg in ("start(2)", "start(3)", "noClock=true;start(4)"):
            self.lua.execute("list=nil;"+cfg+r"""
               local p=poll(P);local e=poll(E)
               assert(found==0 and types==0 and p.extra==nil and e.extra==nil)
            """)


if __name__ == "__main__":
    unittest.main()
