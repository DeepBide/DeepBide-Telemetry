"""Native 0.2 targeted 0.2 source-class witnesses; offline, no game/installation."""
import copy
import unittest
from pathlib import Path
from receiver import Window, ProtocolError
from test_native_handoff import NOW, SOURCE, SID, EMIT, menu, native, handoff

def witness(row,index,basis="UNQUALIFIED",stamp=SOURCE):
    f=handoff(row,index)
    p=f["payload"]
    p["contract_version"]="0.2"
    p["source_time_basis"]=basis
    p.pop("source_sample_utc",None)
    if basis in {"PRE_READ_LOWER_BOUND","SNAPSHOT_SOURCE_LOWER_BOUND"}:
        p["source_sample_utc"]=stamp
    elif basis=="CALLBACK_AFTER_EVENT_UPPER_BOUND":
        p["callback_observed_utc"]=stamp
    f["provenance"]["native_handoff"]["version"]="0.2"
    f["provenance"]["native_handoff"]["source_time_basis"]=basis
    return f

def event(seq):
    r=native(seq,"SCANNER_STATE",{"raw":3,"semantic_status":"UNKNOWN"})
    r["source"]="gameuiScannerGameController.OnStateChanged"
    return r

def equipment(seq):
    r=native(seq,"EQUIPMENT_ITEM",
             {"area":"Weapon","index":0,"readback":{"status":"OBSERVED","item_id":"31"}})
    r["source"]="TransactionSystem.GetItemData"
    return r

def stash(seq,kind,header_id=7):
    if kind=="STASH_SNAPSHOT":
        d={"snapshot_id":header_id,"scope":"stash","complete":True,
           "entry_count":2,"source_count":2,"excluded_count":0}
    else:
        d={"snapshot_id":header_id,"start":0,
           "rows":[{"item_id":"31","quantity":1,"record_availability":"UNKNOWN"},
                   {"item_id":"32","quantity":1,"record_availability":"UNKNOWN"}],
           "final":True}
    r=native(seq,kind,d)
    r["source"]="TransactionSystem.GetItemList"
    return r

def root(seq,kind,value,prior):
    d={"present":True,"entry_hash":123,"entry_class":"gameJournalQuest",
       "native_state":{"availability":"OBSERVED","value":value},
       "prior_active":prior,"consequence":"UNKNOWN"}
    r=native(seq,kind,d)
    r["source"]="gameJournalManager.GetTrackedEntry" if kind=="TRACKED_ROOT_STATE" else "gameJournalManager.GetEntryState"
    return r

class NativeWitnessTests(unittest.TestCase):
    def setUp(self):
        self.now=NOW
        self.w=Window(game_version="2.51",native_handoff=True,native_witness=True,
                      utc_clock=lambda:self.now,clock=lambda:1.)
        self.w.accept(menu(100))
        self.w.accept(witness(native(1,"SESSION",{"ready":True}),1))

    def test_old_01_preserved_in_02_consumer(self):
        self.w.accept(handoff(native(2),2,bounded=True))
        self.assertTrue(self.w.native_last["source_fresh"])

    def test_02_opt_in_denied_by_01_consumer(self):
        w=Window(game_version="2.51",native_handoff=True)
        w.accept(menu(100))
        with self.assertRaises(ProtocolError):
            w.accept(witness(native(1,"SESSION",{"ready":True}),1))
        self.assertTrue(w.native_gap)

    def test_direct_item_and_identity_bound(self):
        self.w.accept(witness(equipment(2),2,"PRE_READ_LOWER_BOUND"))
        self.assertTrue(self.w.native_last["source_fresh"])
        self.assertNotIn("NATIVE_CANDIDATE_HANDOFF",self.w.facts)
        self.assertEqual(self.w.native_last["kind"],"EQUIPMENT_ITEM")

    def test_tracked_root_readback_link_without_terminal_guess(self):
        self.w.accept(witness(root(2,"TRACKED_ROOT_STATE",2,False),2,"PRE_READ_LOWER_BOUND"))
        self.w.accept(witness(root(3,"ROOT_JOURNAL_READBACK",3,True),3,"PRE_READ_LOWER_BOUND"))
        self.assertTrue(self.w.native_last["source_fresh"])
        self.assertNotIn("quest_completed",self.w.facts)
        self.assertIsNone(self.w.native_replay.active_root)

    def test_event_upper_bound_not_state(self):
        self.w.accept(witness(event(2),2,"CALLBACK_AFTER_EVENT_UPPER_BOUND"))
        self.assertFalse(self.w.native_last["source_fresh"])
        self.assertEqual(self.w.native_last["witness_basis"],"CALLBACK_AFTER_EVENT_UPPER_BOUND")
        self.assertNotIn("SCANNER_STATE",self.w.facts)

    def test_event_forged_as_direct_rejected_revokes(self):
        with self.assertRaises(ProtocolError):
            self.w.accept(witness(event(2),2,"PRE_READ_LOWER_BOUND"))
        self.assertTrue(self.w.native_gap)
        self.assertIsNone(self.w.native_last)

    def test_direct_forged_as_callback_rejected(self):
        with self.assertRaises(ProtocolError):
            self.w.accept(witness(equipment(2),2,"CALLBACK_AFTER_EVENT_UPPER_BOUND"))
        self.assertTrue(self.w.native_gap)

    def test_duplicate_time_keys_rejected(self):
        f=witness(event(2),2,"CALLBACK_AFTER_EVENT_UPPER_BOUND")
        f["payload"]["source_sample_utc"]=SOURCE
        with self.assertRaises(ProtocolError):self.w.accept(f)

    def test_snapshot_atomic_before_claim(self):
        self.w.accept(witness(stash(2,"STASH_SNAPSHOT"),2,"SNAPSHOT_SOURCE_LOWER_BOUND"))
        self.assertEqual(self.w.native_complete_snapshots,0)
        self.assertFalse(self.w.native_last["source_fresh"])
        self.assertFalse(self.w.native_last["stash_atomic_review"])
        self.w.accept(witness(stash(3,"STASH_SNAPSHOT_CHUNK"),3,"SNAPSHOT_SOURCE_LOWER_BOUND"))
        self.assertEqual(self.w.native_complete_snapshots,1)
        self.assertTrue(self.w.native_last["stash_atomic_review"])
        self.assertFalse(self.w.native_last["source_fresh"])
        self.assertNotIn("STASH_SNAPSHOT",self.w.facts)

    def test_unqualified_stash_still_accounted_without_fresh_claim(self):
        self.w.accept(witness(stash(2,"STASH_SNAPSHOT"),2))
        self.w.accept(witness(stash(3,"STASH_SNAPSHOT_CHUNK"),3))
        self.assertEqual(self.w.native_complete_snapshots,0)
        self.assertFalse(self.w.native_last["stash_atomic_review"])
        self.assertFalse(self.w.native_last["source_fresh"])
        self.assertIsNone(self.w.native_snapshot)

    def test_stash_timestamp_cannot_be_retimed(self):
        self.w.accept(witness(stash(2,"STASH_SNAPSHOT"),2,"SNAPSHOT_SOURCE_LOWER_BOUND"))
        f=witness(stash(3,"STASH_SNAPSHOT_CHUNK"),3,"SNAPSHOT_SOURCE_LOWER_BOUND",
                  "2026-12-13T02:00:00.001Z")
        with self.assertRaises(ProtocolError):self.w.accept(f)
        self.assertIsNone(self.w.native_snapshot)
        self.assertTrue(self.w.native_gap)

    def test_orphan_chunk_rejected(self):
        with self.assertRaises(ProtocolError):
            self.w.accept(witness(stash(2,"STASH_SNAPSHOT_CHUNK"),2,"SNAPSHOT_SOURCE_LOWER_BOUND"))

    def test_negative_event_and_gap_sticky(self):
        g=native(2,"SOURCE_GAP",{"count":2},"UNKNOWN","EVENTS_DROPPED")
        g["source"]="Producer.budget"
        self.w.accept(witness(g,2))
        self.w.accept(witness(equipment(3),3,"PRE_READ_LOWER_BOUND"))
        self.assertFalse(self.w.native_last["source_fresh"])

    def test_future_and_stale_event_upper_rejected(self):
        self.now+=10.
        with self.assertRaises(ProtocolError):
            self.w.accept(witness(event(2),2,"CALLBACK_AFTER_EVENT_UPPER_BOUND"))
        self.assertTrue(self.w.native_gap)

    def test_runtime_luajit_callback_upper_bound(self):
        from lupa.luajit21 import LuaRuntime
        lua=LuaRuntime(unpack_returned_tuples=True)
        code=(Path(__file__).resolve().parents[1]/"mod"/"DeepBideTelemetry"/"native_candidate_25.lua").read_text(encoding="utf-8")
        mod=lua.execute(code)
        events=[]
        def record(row,stamp,basis):events.append((row["kind"],stamp,basis))
        lua.globals().record=record
        lua.execute("callbacks={}; ObserveAfter=function(c,m,f) callbacks[c..'.'..m]=f end")
        sink=lua.eval("function(row,stamp,basis) record(row,stamp,basis);return true end")
        clock=lua.eval("function() return '2026-12-13T02:00:00.000Z' end")
        r=mod.new(sink,None,clock,True)
        r.resume(r)
        r.register(r)
        cb=lua.globals().callbacks["gameuiScannerGameController.OnStateChanged"]
        cb(None,3)
        self.assertIn(("SCANNER_STATE",SOURCE,"CALLBACK_AFTER_EVENT_UPPER_BOUND"),events)
        self.assertIn(("SESSION",None,None),events)

    def test_runtime_luajit_equipment_item_stamped_at_read(self):
        from lupa.luajit21 import LuaRuntime
        lua=LuaRuntime(unpack_returned_tuples=True)
        mod=lua.execute((Path(__file__).resolve().parents[1]/"mod"/"DeepBideTelemetry"/"native_candidate_25.lua").read_text(encoding="utf-8"))
        got=[]
        lua.globals().record=lambda row,stamp,basis:got.append((row["kind"],stamp,basis))
        sink=lua.eval("function(row,stamp,basis) record(row,stamp,basis); return true end")
        clock=lua.eval("function() return '2026-12-13T02:00:00.000Z' end")
        equipment=lua.eval("""{
          area_names=function() return {'Weapon'} end,
          read_area=function() return {status='OBSERVED',area='Weapon',complete=true,
             slots={{index=0,occupied=true,identity={item_id='31'},status='OBSERVED'}}} end,
          read_equipped_item=function() return {status='OBSERVED',item_id='31'} end
        }""")
        r=mod.new(sink,equipment,clock,True)
        r.resume(r)
        for i in range(3):r.tick(r,0.5,lua.table())
        self.assertIn(("EQUIPMENT_AREA",SOURCE,"PRE_READ_LOWER_BOUND"),got)
        self.assertIn(("EQUIPMENT_ITEM",SOURCE,"PRE_READ_LOWER_BOUND"),got)

    def test_old_stash_source_not_retimed_and_not_current(self):
        self.w.accept(witness(stash(2,"STASH_SNAPSHOT"),2,"SNAPSHOT_SOURCE_LOWER_BOUND"))
        self.now=NOW+10
        late=witness(stash(3,"STASH_SNAPSHOT_CHUNK"),3,"SNAPSHOT_SOURCE_LOWER_BOUND")
        late["timestamp"]=late["payload"]["emitted_utc"]="2026-12-13T02:00:10.500Z"
        self.w.accept(late)
        self.assertEqual(self.w.native_complete_snapshots,1)
        self.assertTrue(self.w.native_last["stash_atomic_review"])
        self.assertFalse(self.w.native_last["stash_fresh_at_assembly"])
        self.assertFalse(self.w.native_last["source_fresh"])

    def test_runtime_luajit_single_stash_source_shared_by_chunks(self):
        from lupa.luajit21 import LuaRuntime
        lua=LuaRuntime(unpack_returned_tuples=True)
        mod=lua.execute((Path(__file__).resolve().parents[1]/"mod"/"DeepBideTelemetry"/"native_candidate_25.lua").read_text(encoding="utf-8"))
        received=[]
        lua.globals().record=lambda row,stamp,basis:received.append((row["kind"],stamp,basis))
        sink=lua.eval("function(row,stamp,basis) record(row,stamp,basis); return true end")
        clock=lua.eval("function() return '2026-12-13T02:00:00.000Z' end")
        state=lua.eval("function() return {entries={{item_id='31',quantity=1,record_id='Items.Example'}},source_entry_count=1,excluded_entry_count=0,truncated=false} end")
        compare=lua.eval("function() return {} end")
        r=mod.new(sink,None,clock,True)
        r.set_stash_reader(r,state,compare)
        r.resume(r)
        for i in range(14):r.tick(r,0.5,lua.table())
        self.assertIn(("STASH_SNAPSHOT",SOURCE,"SNAPSHOT_SOURCE_LOWER_BOUND"),received)
        self.assertIn(("STASH_SNAPSHOT_CHUNK",SOURCE,"SNAPSHOT_SOURCE_LOWER_BOUND"),received)

    def test_runtime_luajit_vehicle_and_root_readbacks(self):
        from lupa.luajit21 import LuaRuntime
        lua=LuaRuntime(unpack_returned_tuples=True)
        mod=lua.execute((Path(__file__).resolve().parents[1]/"mod"/"DeepBideTelemetry"/"native_candidate_25.lua").read_text(encoding="utf-8"))
        got=[]
        lua.globals().record=lambda row,stamp,basis:got.append((row["kind"],row["availability"],stamp,basis))
        sink=lua.eval("function(row,stamp,basis) record(row,stamp,basis);return true end")
        clock=lua.eval("function() return '2026-12-13T02:00:00.000Z' end")
        r=mod.new(sink,None,clock,True)
        r.resume(r)
        vehicle=lua.eval("""{
            GetCurrentSpeed=function() return 12.5 end,
            GetEntityID=function() return {hash='123'} end,
            IsPlayerDriver=function() return true end
        }""")
        r.vehicle(r,vehicle,SOURCE)
        journal=lua.eval("""{
            state=2,
            GetEntryHash=function() return 123 end,
            GetEntryState=function(self) return self.state end,
            GetParentEntry=function() return nil end,
            GetEntry=function(self) return self.entry end
        }""")
        entry=lua.eval("{GetClassName=function() return 'gameJournalQuest' end}")
        journal.entry=entry
        r.tracked_root(r,journal,entry)
        journal.state=3
        r.tracked_root(r,journal,None)
        for k in ("VEHICLE_NATIVE","TRACKED_ROOT_STATE","ROOT_JOURNAL_READBACK"):
            self.assertIn((k,"OBSERVED",SOURCE,"PRE_READ_LOWER_BOUND"),got)

    def test_runtime_luajit_manual_marker_bound_from_poll(self):
        from lupa.luajit21 import LuaRuntime
        lua=LuaRuntime(unpack_returned_tuples=True)
        mod=lua.execute((Path(__file__).resolve().parents[1]/"mod"/"DeepBideTelemetry"/"native_candidate_25.lua").read_text(encoding="utf-8"))
        got=[]
        lua.globals().record=lambda row,stamp,basis:got.append((row["kind"],row["availability"],stamp,basis))
        sink=lua.eval("function(row,stamp,basis) record(row,stamp,basis);return true end")
        clock=lua.eval("function() return '2026-12-13T02:00:00.000Z' end")
        lua.execute("""Game={GetMappinSystem=function() return {
           GetManuallyTrackedMappinID=function() return {value='31'} end,
           GetMappin=function() return {} end
        } end}""")
        r=mod.new(sink,None,clock,True)
        r.resume(r)
        for i in range(7):r.tick(r,0.5,lua.table())
        self.assertIn(("MANUAL_MAPPIN","OBSERVED",SOURCE,"PRE_READ_LOWER_BOUND"),got)

    def test_init_luajit_02_parses_without_running_game(self):
        from lupa.luajit21 import LuaRuntime
        lua=LuaRuntime()
        lua.execute("registerForEvent=function(...) end")
        lua.execute((Path(__file__).resolve().parents[1]/"mod"/"DeepBideTelemetry"/"init.lua").read_text(encoding="utf-8"))

if __name__=="__main__":
    unittest.main()
