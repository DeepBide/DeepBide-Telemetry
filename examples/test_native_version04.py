"""Native 0.4 public envelope and continuity regression, offline only."""
import unittest
from receiver import ProtocolError, Window
from test_c26_cadence import Probe, EPOCH
from datetime import timezone
from test_native_handoff import native
from test_native_version03 import opened, w03
from test_native_witness import equipment

OPTS = dict(native_handoff=True, native_witness=True, native_witness_0_3=True)

def w04(row,index,basis="UNQUALIFIED"):
    f=w03(row,index,basis)
    f["payload"]["contract_version"]="0.4"
    f["provenance"]["native_handoff"]["version"]="0.4"
    return f

def begin(version=4):
    w=opened(**OPTS,native_witness_0_4=True)
    env=w04 if version==4 else w03
    w.accept(env(native(1,"SESSION",{"ready":True}),1))
    return w

class NativeVersion04Tests(unittest.TestCase):
    def test_strict_cumulative_opt_in(self):
        with self.assertRaises(ProtocolError):
            opened(native_handoff=True,native_witness=True,native_witness_0_4=True)
        with self.assertRaises(ProtocolError):
            opened(**OPTS).accept(w04(native(1,"SESSION",{"ready":True}),1))

    def test_legacy_replay_unchanged(self):
        for version in (3,4):
            w=begin(version)
            stamp=w04 if version==4 else w03
            receipt=w.accept(stamp(equipment(2),2,"PRE_READ_LOWER_BOUND"))
            self.assertEqual(receipt["status"],"accepted")
            self.assertTrue(w.native_last["source_fresh"])
            self.assertNotIn("NATIVE_CANDIDATE_HANDOFF",w.facts)

    def test_no_live_upgrade_or_downgrade(self):
        for version in (3,4):
            with self.subTest(version=version), self.assertRaises(ProtocolError):
                begin(version).accept((w04 if version==3 else w03)(equipment(2),2,"PRE_READ_LOWER_BOUND"))

    def test_unrelated_route_rejected_before_review(self):
        w=begin()
        f=w04(equipment(2),2,"PRE_READ_LOWER_BOUND")
        f["payload"]["residual_witness"]={
            "kind":"V_STATS","status":"OBSERVED","data":{},
            "source":"unrelated","source_sample_utc":f["payload"]["source_sample_utc"]}
        with self.assertRaises(ProtocolError):
            w.accept(f)
        self.assertIsNone(w.native_last)

    def test_sidecar_is_forbidden_on_03(self):
        w=begin(3)
        f=w03(equipment(2),2,"PRE_READ_LOWER_BOUND")
        f["payload"]["residual_witness"]={}
        with self.assertRaises(ProtocolError):
            w.accept(f)

    def test_wire_luajit_residuals_with_explicit_negatives_and_atomic_quest_collection(self):
        p=Probe(version=4)
        p.lua.execute("""
         systems.PreventionSystem.IsPoliceUnawareOfThePlayerExactLocation=function() return false end
         gameStatIDType.EntityID=0
         gamedataStatType.Armor=33;gamedataStatType.ArmorMultBonus=35
         gamedataStatType.MeleeResistance=992;gamedataStatType.CarryCapacity=400
         Game.GetStatsSystem=function() return {GetStatValue=function(_,id,stat)
           assert(id.entityHash==101 and id.idType==0);return stat==35 and 0.125 or stat end} end
         journal.GetQuests=function(_,ctx)
           assert(ctx.stateFilter.active and not ctx.stateFilter.succeeded);return {quest(13),quest(9)} end
         target.GetDevicePS=function() return {GetCameraState=function() return 1 end,IsON=no} end
         shard_container={GetEntityID=function() return makeId(1012) end,itemTDBID="Items.Test",IsShardRead=no}
         shard_event={activator=player,item={},read=true}
         Game.GetStatusEffectSystem=function() return {
           GetAppliedEffects=function() return false end,
           HasStatusEffectOfTypeName=function(_,id,name)
             assert(id.hash==101 and name=="Burning");return false
           end} end
        """)
        for i in range(52):
            p.step()
            if i==1:
                p.lua.execute('hooks["gameuiScannerGameController.OnScannedObjectChanged"]({},makeId(2000));'
                              'hooks["ScriptableDeviceAction.CompleteAction"](action);'
                              'hooks["ShardCaseContainer.OnShardCaseAnimationEnded"](shard_container,shard_event)')
        epoch=EPOCH.replace(tzinfo=timezone.utc).timestamp()
        clocks={"s":0.0}
        w=Window(game_version="2.51",clock=lambda:clocks["s"],
                 utc_clock=lambda:epoch+clocks["s"]+0.001,**OPTS,native_witness_0_4=True,
                 inventory_current=True,ncpd_nearby=True)
        seen=set()
        for elapsed,_,_,frame in p.frames:
            clocks["s"]=elapsed/1000
            w.accept(frame)
            witness=frame.get("payload",{}).get("residual_witness")
            if witness is None: continue
            seen.add(witness["kind"])
            self.assertEqual(w.native_last["residual_witness"]["product_admission"],"REVIEW_ONLY")
            if witness["kind"]=="POLICE_LOCATION_KNOWLEDGE":
                self.assertIs(witness["data"]["exact_location_unknown"],False)
            if witness["kind"]=="PLAYER_BURNING":
                self.assertIs(witness["data"]["active"],False)
            if witness["kind"]=="V_STATS":
                self.assertEqual(witness["data"]["stats"]["ArmorMultBonus"]["value"],0.125)
            if witness["kind"]=="ACTIVE_QUEST_CENSUS":
                self.assertEqual([x["entry_hash"] for x in witness["data"]["entries"]],[9,13])
            if witness["kind"]=="SHARD_ANIMATION_EVENT":
                self.assertIs(witness["data"]["read_requested"],True)
                self.assertEqual(witness["status"],"OBSERVED")
            if witness["kind"]=="CAMERA_ID_STATE_READBACK":
                self.assertEqual(witness["data"]["camera_state"],1)
        self.assertEqual(seen,{"POLICE_LOCATION_KNOWLEDGE","PLAYER_BURNING","V_STATS","ACTIVE_QUEST_CENSUS",
                               "CAMERA_ID_STATE_READBACK","SHARD_ANIMATION_EVENT"})
        self.assertNotIn("NATIVE_CANDIDATE_HANDOFF",w.facts)

if __name__=="__main__":
    unittest.main()
