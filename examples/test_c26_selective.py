"""02.D focused revalidation through real onUpdate, mocked game/ACK. No live socket."""
from collections import Counter
import sys
import unittest
from unittest.mock import patch

import test_c26_cadence as cadence
from test_c26_cadence import BASE, Probe, WHEEL

# Count selected native/adapter calls directly; not a CPU, FPS or wall-clock claim.
EXTRA = r"""
local menuActive=false
local observed={}
function Observe(c,m,f) observed[c.."."..m]=f end
function EnumValueToName(_,v) return {value=v} end
registerMenuObservers()
function showMenu(v)
  menuActive=v~=nil
  if menuActive then
    observed["MenuScenario_HubMenu.OnSelectMenuItem"]({menuData={identifier=v}})
  else observed["MenuScenario_HubMenu.OnCloseHubMenu"]() end
end
Game.GetBlackboardSystem=function() return {Get=function() return {GetBool=function() return menuActive end} end} end
counts={}
function hit(k) counts[k]=(counts[k] or 0)+1 end
function watch(obj,k)
  local old=assert(obj[k])
  obj[k]=function(...) hit(k);return old(...) end
end
local orig=Game.GetTransactionSystem
Game.GetTransactionSystem=function()
  local s=orig()
  if equipped~=nil then
    s.GetItemInSlot=function()
      if equipped then return {GetItemID=function() return {id=equipped} end} end
    end
  end
  if quantity then
    s.GetItemList=function() return {{GetID=function() return {id=111,tdbid="Items.Test"} end,
        GetItemType=function() return {value="Test"} end,GetQuantity=function() return quantity end}} end
  end
  return s
end
local a=gear.read_area
gear.read_area=function(p,name)
  hit("area")
  local v=a(p,name)
  if name=="Weapon" then v.slots[1].identity.item_id=tostring(gearID or 123)
  elseif name=="Head" then v.slots[1].identity.item_id="111"
  else v.slots[1].identity.item_id="112" end
  return v
end
local b=gear.read_equipped_item
gear.read_equipped_item=function(p,name,index,expected)
  hit("item")
  if name=="Weapon" and (mismatch or expected.item_id~=tostring(gearID or 123)) then
    return {status="IDENTITY_MISMATCH",identity_consistent=false}
  end
  local q=b(p,name,index,expected);q.identity=expected;return q
end
local oldQuest=journal.GetTrackedEntry
journal.GetTrackedEntry=function(...)
  local q=oldQuest(...)
  if shift then q.parent.parent=quest(shift) end
  return q
end
function journal:GetQuests(ctx)
  hit("quests")
  if badQuest then return false end
  return {quest(shift or 5000+n),quest(60000)}
end
watch(journal,"GetTarots")
watch(systems.PreventionSystem,"GetHeatStageAsInt")
systems.PreventionSystem.IsPoliceUnawareOfThePlayerExactLocation=function() hit("exact");return false end
local stats=Game.GetStatsSystem
gameStatIDType.EntityID=0;gamedataStatType.Level=945;gamedataStatType.StreetCred=1518
gamedataStatType.Armor=33;gamedataStatType.ArmorMultBonus=35
gamedataStatType.MeleeResistance=992;gamedataStatType.CarryCapacity=400
Game.GetStatsSystem=function()
  local s=stats();local old=s.GetStatValue
  s.GetStatValue=function(o,p,k)
    hit("stat")
    if k==945 then hit("level");if noLevel then error("no level") end;return lvl or (1+n%60) end
    if k==1518 then return cred or (n%51) end
    return old(o,p,k)
  end
  return s
end
local status=Game.GetStatusEffectSystem
Game.GetStatusEffectSystem=function()
  local sys=status();watch(sys,"GetAppliedEffects")
  if noEffects then sys.GetAppliedEffects=function() hit("GetAppliedEffects");return false end end
  return sys
end
local targets=Game.GetTargetingSystem
Game.GetTargetingSystem=function()
  local sys=targets();watch(sys,"GetTargetParts");return sys
end
watch(relicDevice,"IsUsed")
"""

def probe(ver=4):
    with patch.object(cadence, "HOST", cadence.HOST + "\n" + EXTRA):
        return Probe(ver)


def native(p):
    return [e["payload"]["row"] for _,_,_,e in p.frames if "row" in e.get("payload",{})]


def peak(p):
    return max(Counter(r["elapsed_ms"]//1000 for r in native(p)).values())


def trace(version, mode):
    p=probe(version)
    for i in range(120):
        if mode=="edges":
            if i==8: p.g.oneEvent(29)
            if i==14: p.g.oneEvent(30)
            if i==24: p.g.lvl=44; p.g.cred=23; p.g.shift=7002
            if i==36: p.g.oneEvent(25)
            if i==46: p.g.oneEvent(26)
            if i==50: p.g.oneEvent(1)
            if i==58: p.g.oneEvent(18)
            if i==68: p.g.showMenu("Inventory")
            if i==70: p.g.showMenu(None)
            if i==80: p.g.equipped=555; p.g.gearID=555
            if i==94: p.g.quantity=7
            if i==100: p.lua.execute("player.IsInCombat=yes")
            if i==110: p.lua.execute("player.IsInCombat=no")
        p.step(change=mode=="churn",events=mode=="churn")
    return p


def report():
    print("| 60 s / versión | tramas/s | B/s | nativas/s | pico | B/s diferencia |")
    print("|---|---:|---:|---:|---:|---:|")
    rows=[]
    for mode in ("quiet","edges","churn"):
        before=None
        for v in (3,4):
            p=trace(v,mode)
            assert not p.rows("SOURCE_GAP")
            rate=sum(b for _,_,b,_ in p.frames)/60
            if before is None: before=rate
            print(f"| {mode} 0.{v} | {len(p.frames)/60:.3f} | {rate:.1f} | {len(native(p))/60:.3f} | {peak(p)} | {rate-before:+.1f} |")
            rows.append((mode,v,dict(p.g.counts.items())))
    keys=["GetAppliedEffects","GetHeatStageAsInt","exact","level","stat","area","item","GetTargetParts","GetTarots","quests","IsUsed"]
    print("\n| Llamadas / 60 s | "+" | ".join(keys)+" |")
    print("|---|"+"---:|"*len(keys))
    for mode,v,counts in rows:
        print(f"| {mode} 0.{v} | "+" | ".join(str(counts.get(k,0)) for k in keys)+" |")

class SelectiveCadence(unittest.TestCase):
    def test_no_hints_no_global_raise(self):
        old=trace(3,"quiet");new=trace(4,"quiet")
        self.assertIsNone(old.g.r.select04)
        for family in list(WHEEL)+list(BASE)+["EQUIPMENT_AREA","EQUIPMENT_ITEM","STASH_SNAPSHOT","TRACKED_ROOT_STATE"]:
            self.assertEqual(old.times(family),new.times(family),family)
        self.assertEqual(old.g.counts["level"],new.g.counts["level"])
        self.assertEqual(new.g.counts["quests"],new.g.counts["GetTarots"])
        self.assertFalse(any("residual_witness" in e.get("payload",{}) for _,_,_,e in old.frames))
        self.assertEqual(new.g.counts["stat"],6*new.g.counts["level"])
        self.assertFalse(new.rows("SOURCE_GAP"))

    def test_coalesced_effect_after_verified_actor_and_forced_actual_read(self):
        p=probe().run(4)
        p.g.oneEvent(29); p.g.oneEvent(30); p.g.oneEvent(29)
        self.assertEqual(p.g.counts["GetAppliedEffects"],1)
        p.step()
        self.assertEqual(p.g.counts["GetAppliedEffects"],2)
        self.assertEqual(p.times("STATUS_EFFECTS"),[4000,4500])
        last=p.payloads("STATUS_EFFECTS")[-1]
        self.assertEqual(last["source_time_basis"],"PRE_READ_LOWER_BOUND")
        self.assertEqual(last["source_sample_utc"],last["emitted_utc"])
        self.assertGreater(last["source_sample_utc"],p.payloads("STATUS_EFFECT_WITNESS")[-1]["callback_observed_utc"])
        p.run(6)
        self.assertEqual(p.times("STATUS_EFFECTS"),[4000,4500,10000])
        q=probe(3).run(4); q.g.oneEvent(29); q.run(6)
        self.assertEqual(q.times("STATUS_EFFECTS"),[4000,10000])

    def test_effect_missing_or_foreign_or_partial(self):
        p=probe().run(4)
        p.lua.execute('hooks["PlayerPuppet.OnStatusEffectApplied"](target,{staticData=effect,stackCount=1})')
        p.lua.execute('hooks["PlayerPuppet.OnStatusEffectApplied"](player,{})')
        p.step()
        self.assertEqual(p.times("STATUS_EFFECTS"),[4000])
        self.assertEqual([r["availability"] for r in p.rows("STATUS_EFFECT_WITNESS")],["UNKNOWN"])
        p.g.noEffects=True;p.g.oneEvent(29);p.run(1)
        self.assertEqual(p.rows("STATUS_EFFECTS")[-1]["availability"],"UNAVAILABLE")
        self.assertEqual(p.times("STATUS_EFFECTS"),[4000,5500])

    def test_root_change_and_real_getters(self):
        p=probe().run(4)
        p.g.lvl=44;p.g.cred=23;p.g.shift=7002;p.run(3)
        self.assertEqual(p.times("PROGRESSION"),[3000,5500])
        self.assertEqual(p.times("TAROT_COLLECTION"),[6500])
        d=p.payloads("PROGRESSION")[-1]
        self.assertEqual(d["progression_stats"]["level"]["value"],44)
        self.assertEqual(d["progression_stats"]["street_cred"]["value"],23)
        self.assertEqual(d["residual_witness"]["status"],"OBSERVED")
        self.assertEqual(p.g.counts["quests"],1)
        self.assertEqual(p.payloads("TAROT_COLLECTION")[0]["residual_witness"]["status"],"OBSERVED")

    def test_verified_journal_signal_never_supplies_level_or_census(self):
        p=probe().run(4)
        p.g.badQuest=True;p.g.noLevel=True;p.g.oneEvent(18);p.run(2)
        self.assertEqual(p.times("PROGRESSION"),[3000,4500])
        self.assertEqual(p.times("TAROT_COLLECTION"),[5500])
        self.assertEqual(p.payloads("PROGRESSION")[-1]["progression_stats"]["level"]["availability"],"UNKNOWN")
        self.assertNotEqual(p.payloads("TAROT_COLLECTION")[-1]["residual_witness"]["status"],"OBSERVED")
        q=probe().run(4);q.lua.execute("journal.GetEntry=function() return nil end");q.g.oneEvent(18);q.run(2)
        self.assertEqual(q.times("PROGRESSION"),[3000])
        self.assertEqual(q.times("TAROT_COLLECTION"),[])

    def test_menu_exit_invalidates_only_selected_families(self):
        for item,expected in [("Character","PROGRESSION"),("Cyberware","PROGRESSION"),("Journal","TAROT_COLLECTION"),("Map","MANUAL_MAPPIN"),("Other",None)]:
            p=probe().run(5)
            p.g.showMenu(item);p.step()
            p.g.showMenu(None);p.step()
            p.step()
            self.assertEqual([k for k in WHEEL if 6500 in p.times(k)],[expected] if expected else [],item)
            self.assertEqual(p.times("EQUIPMENT_AREA").count(6500),1)

    def test_combat_is_a_hint_not_police_state(self):
        p=probe().run(4)
        p.lua.execute("player.IsInCombat=yes")
        p.run(4)
        self.assertEqual(p.times("POLICE_PHASE"),[2000,5500,8000])
        self.assertEqual(p.times("PROGRESSION"),[3000,6500])
        self.assertFalse(p.rows("POLICE_PHASE")[1]["data"]["chasing"]["value"])
        self.assertEqual(p.g.counts["GetHeatStageAsInt"],3)

    def test_weapon_area_then_item_identity_guard(self):
        for mismatch in (False,True):
            p=probe().run(4)
            p.g.gearID=555;p.g.equipped=555;p.g.mismatch=mismatch;p.run(4)
            area=[r for r in p.rows("EQUIPMENT_AREA") if r["data"]["area"]=="Weapon"]
            item=[r for r in p.rows("EQUIPMENT_ITEM") if r["data"]["area"]=="Weapon"]
            self.assertEqual([r["elapsed_ms"] for r in area],[500,5500])
            self.assertEqual([r["elapsed_ms"] for r in item],[1500,7500])
            self.assertEqual(area[-1]["data"]["slots"][0]["identity"]["item_id"],"555")
            self.assertEqual(item[-1]["availability"],"UNKNOWN" if mismatch else "OBSERVED")
            self.assertEqual(item[-1]["data"]["readback"]["identity_consistent"],not mismatch)
            self.assertIn(6500,p.times("PROGRESSION"))
            for k in ("EQUIPMENT_AREA","EQUIPMENT_ITEM"):
                for d in p.payloads(k):
                    self.assertEqual(d["source_time_basis"],"PRE_READ_LOWER_BOUND")

    def test_inventory_identity_bounded_and_unambiguous(self):
        p=probe().run(4);p.g.quantity=7;p.run(3)
        self.assertEqual(p.times("INVENTORY_DELTA"),[4500])
        self.assertEqual([r["elapsed_ms"] for r in p.rows("EQUIPMENT_AREA") if r["data"]["area"]=="Head"],[2500,5500])
        q=probe().run(8)
        q.lua.execute('r:hint04("inventory",{{item_id="111",identity_ambiguous=true},{item_id="112",identity_ambiguous=false}})')
        q.lua.execute('local h={};for i=1,32 do h[i]={item_id="0",identity_ambiguous=false} end;h[33]={item_id="111",identity_ambiguous=false};r:hint04("inventory",h)')
        self.assertIsNone(q.g.r.select04.queue[8])

    def test_relic_tarot_scanned_target_with_pause(self):
        for idx,key in [(25,"RELIC_PROGRESS"),(26,"TAROT_COLLECTION"),(1,"PROXIMITY"),(32,"PROXIMITY")]:
            p=probe().run(4);p.g.oneEvent(idx);p.step()
            self.assertIn(4500,p.times(key),(idx,key))
        p=probe().run(4);p.g.r.proximityPaused=True;p.g.oneEvent(1);p.run(4)
        self.assertEqual(p.times("PROXIMITY"),[])

    def test_gaps_expiry_and_budget_guard(self):
        p=probe().run(4);p.g.oneEvent(29);p.g.r.remaining=8;p.step()
        self.assertEqual(p.times("STATUS_EFFECTS"),[4000])
        p.run(1);self.assertEqual(p.times("STATUS_EFFECTS"),[4000,5500])
        p=probe().run(4);p.g.oneEvent(29);p.step(6)
        self.assertEqual(p.times("STATUS_EFFECTS"),[4000])
        p=probe().run(4);p.g.oneEvent(29);p.lua.execute('r:suspend("RECONNECT")')
        p.step();self.assertEqual(p.times("STATUS_EFFECTS"),[4000])
        p=probe();p.step();p.step();p.g.oneEvent(29)
        p.lua.execute('for j=1,40 do hooks["QuickhacksListGameController.OnItemSelected"]({},j) end')
        p.run(2)
        self.assertEqual(p.times("STATUS_EFFECTS"),[])
        self.assertEqual(peak(p),24)
        self.assertEqual(len(p.rows("SOURCE_GAP")),1)
        gap=p.rows("SOURCE_GAP")[0]
        self.assertEqual(gap["reason"],"EVENTS_DROPPED")
        for family in BASE:
            f=next(e["provenance"]["native_budget_fence"] for t,k,_,e in p.frames if t==2500 and k==family)
            self.assertEqual(f,{"version":"0.1","generation":1,"barrier_sequence":gap["sequence"],"poll_sequence":5})

    def test_adversarial_churn_does_not_replace_baselines_or_catch_up(self):
        p=trace(4,"churn")
        self.assertFalse(p.rows("SOURCE_GAP"))
        self.assertLessEqual(peak(p),24)
        for k in BASE: self.assertEqual(p.times(k),list(range(500,60001,500)))
        for k,(first,period) in WHEEL.items():
            self.assertTrue(set(range(first*1000,60001,period*1000))<=set(p.times(k)),k)
        counts=Counter(r["elapsed_ms"] for r in native(p) if r["kind"] in set(WHEEL)|{"EQUIPMENT_AREA","EQUIPMENT_ITEM"})
        self.assertTrue(all(n<=(1 if t%1000==0 else 2) for t,n in counts.items()))
        self.assertLessEqual(sum(counts.values()),180)
        self.assertLessEqual(len(dict(p.g.r.select04.queue.items())),9)


if __name__=="__main__":
    if "--report" in sys.argv:report()
    else:unittest.main()
