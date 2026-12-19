"""Native 0.1 offline handoff regression; no game, save, private data or transport installation."""
import copy
import unittest
from datetime import datetime, timezone
from pathlib import Path
from receiver import Window, ProtocolError
from expanded_contract import CONTRACT

SID = "12345678-1234-4234-8234-123456789abc"
USER = "abcdefab-1234-4234-8234-abcdefabcdef"
RUN = "00000000-0000-4000-8000-000000000004"
EMIT = "2026-12-13T02:00:00.500Z"
SOURCE = "2026-12-13T02:00:00.000Z"
NOW = datetime(2026,12,13,2,0,1,100000,tzinfo=timezone.utc).timestamp()

def wire(kind, payload, index=1, session=SID, stamp=EMIT):
    return {"schema_version":"0.03","message_id":f"00000000-0000-4000-8000-{index:012x}",
            "session_id":session,"game_id":"cyberpunk-2077","game_version":"2.51",
            "user_id":USER,"run_id":RUN,"source":"chumpilot.cet",
            "observation_type":kind,"timestamp":stamp,"confidence":1.0,
            "payload":payload,"provenance":{"sensor":"cyberpunk_runtime",
                                            "adapter":"chumpilot_cet","method":"synthetic"}}

def native(seq, kind="PROGRESSION", data=None, status="OBSERVED", reason=None, generation=1):
    if data is None:
        data={"complete":True,"perks_complete":True,"source_count":0,"perks":[]}
    r={"contract":CONTRACT,"producer_session":SID,"generation":generation,
       "sequence":seq,"elapsed_ms":(seq-1)*500,"kind":kind,
       "source":{"SESSION":"Producer.lifecycle","PROGRESSION":"PlayerDevelopmentSystem.GetDevelopmentData",
                 "SOURCE_GAP":"Producer.budget",
                 "DIALOGUE_SELECTED_INDEX":"InteractionUIBase.OnDialogsSelectIndex",
                 "STASH_SNAPSHOT":"TransactionSystem.GetItemList"}.get(kind,"Producer.lifecycle"),
       "availability":status,"data":data}
    if reason is not None:r["reason"]=reason
    if kind=="SESSION" and seq==1:r["elapsed_ms"]=0
    return r

def handoff(row,index,bounded=False):
    p={"contract_version":"0.1","row":row,"emitted_utc":EMIT,
       "source_time_basis":"PRE_READ_LOWER_BOUND" if bounded else "UNQUALIFIED"}
    if bounded:p["source_sample_utc"]=SOURCE
    f=wire("NATIVE_CANDIDATE_HANDOFF",p,index)
    f["provenance"]["native_handoff"]={
        "version":"0.1","candidate_contract":CONTRACT,"producer_session":SID,
        "generation":row["generation"],"sequence":row["sequence"],
        "source_time_basis":p["source_time_basis"],"product_admission":"REVIEW_ONLY"}
    return f

def menu(index):
    return wire("MENU_STATE",{"is_menu":False,"is_loading":False,
                               "normalized_category":"gameplay"},index)

class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.now=NOW
        self.w=Window(game_version="2.51",native_handoff=True,clock=lambda:1.0,
                      utc_clock=lambda:self.now)
        self.w.accept(menu(100))
        self.w.accept(handoff(native(1,"SESSION",{"ready":True}),1))

    def test_exact_fresh_direct_review_not_product(self):
        receipt=self.w.accept(handoff(native(2),2,bounded=True))
        self.assertEqual(receipt["status"],"accepted")
        s=self.w.summary()
        self.assertEqual(s["native_handoff_review"]["fresh_direct_rows"],1)
        self.assertNotIn("NATIVE_CANDIDATE_HANDOFF",s["current_fact_types"])
        self.assertEqual(s["native_handoff_review"]["last"]["kind"],"PROGRESSION")

    def test_off_by_default_rejects(self):
        w=Window(game_version="2.51")
        w.accept(menu(100))
        with self.assertRaises(ProtocolError):w.accept(handoff(native(1,"SESSION",{"ready":True}),1))

    def test_uncertain_callback_never_retimed(self):
        row=native(2,"DIALOGUE_SELECTED_INDEX",{"raw":3})
        self.assertEqual(self.w.accept(handoff(row,2))["status"],"accepted")
        self.assertFalse(self.w.native_last["source_fresh"])

    def test_callback_forged_direct_time_rejected(self):
        row=native(2,"DIALOGUE_SELECTED_INDEX",{"raw":3})
        with self.assertRaises(ProtocolError):self.w.accept(handoff(row,2,bounded=True))

    def test_stale_and_future_bound_reject(self):
        frame=handoff(native(2),2,bounded=True)
        self.now+=10
        with self.assertRaises(ProtocolError):self.w.accept(frame)
        self.now=NOW
        frame["payload"]["source_sample_utc"]="2026-12-13T02:00:02.000Z"
        with self.assertRaises(ProtocolError):self.w.accept(frame)

    def test_provenance_and_session_forgery_rejected(self):
        f=handoff(native(2),2,bounded=True)
        f["provenance"]["native_handoff"]["producer_session"]=USER
        with self.assertRaises(ProtocolError):self.w.accept(f)
        f=handoff(native(2),3)
        f["payload"]["row"]["producer_session"]=USER
        with self.assertRaises(ProtocolError):self.w.accept(f)

    def test_contiguous_sequence_gap_fail_closed(self):
        with self.assertRaises(ValueError):self.w.accept(handoff(native(3),3,bounded=True))
        self.assertFalse(self.w.native_replay.ready)
        self.assertFalse(self.w.native_last["source_fresh"]) if self.w.native_last else None

    def test_explicit_gap_sticky_then_new_generation(self):
        self.w.accept(handoff(native(2,"SOURCE_GAP",{"count":3},"UNKNOWN","EVENTS_DROPPED"),2))
        self.w.accept(handoff(native(3),3,bounded=True))
        self.assertTrue(self.w.native_gap)
        self.assertFalse(self.w.native_last["source_fresh"])
        self.w.accept(handoff(native(4,"SESSION",{"ready":False}),4))
        self.w.accept(handoff(native(1,"SESSION",{"ready":True},generation=2),5))
        self.assertFalse(self.w.native_gap)
        self.w.accept(handoff(native(2,generation=2),6,bounded=True))
        self.assertTrue(self.w.native_last["source_fresh"])

    def test_stash_header_not_proven_complete_by_chunks(self):
        row=native(2,"STASH_SNAPSHOT",
                   {"snapshot_id":1,"scope":"stash","complete":False,
                    "entry_count":1,"source_count":2,"excluded_count":1},
                   "UNKNOWN","STASH_PARTIAL")
        self.w.accept(handoff(row,2))
        self.assertFalse(self.w.native_last["source_fresh"])
        self.assertNotIn("STASH_SNAPSHOT",self.w.facts)

    def test_large_invalid_perks_rejected_by_exact_validator(self):
        r=native(2)
        r["data"]["source_count"]=195
        r["data"]["perks"]=[{"attribute_type":0,"perk_type":i,"level":1} for i in range(195)]
        with self.assertRaises(ValueError):self.w.accept(handoff(r,2))

    def test_mixed_version_fails(self):
        f=handoff(native(2),2)
        f["game_version"]="2.5"
        with self.assertRaises(ProtocolError):self.w.accept(f)

    def test_no_level_guess_from_perk_read(self):
        self.w.accept(handoff(native(2),2,bounded=True))
        self.assertNotIn("level",self.w.native_last)
        self.assertNotIn("character_level",self.w.facts)

    def test_native_lua_exact_source_bound_only_in_direct_poll(self):
        try:
            from lupa.luajit21 import LuaRuntime
        except ImportError:
            self.skipTest("local LuaJIT binding unavailable")
        lua=LuaRuntime(unpack_returned_tuples=True)
        path=Path(__file__).resolve().parents[1]/"mod"/"DeepBideTelemetry"/"native_candidate_25.lua"
        lua_code=path.read_text(encoding="utf-8")
        reader_mod=lua.execute(lua_code)
        received=[]
        def record(row,bound):
            received.append((row["kind"],bound))
        lua.globals().record=record
        sink=lua.eval("function(row,bound) record(row,bound); return true end")
        clock=lua.eval("function() return '2026-12-13T02:00:00.000Z' end")
        r=reader_mod.new(sink,None,clock)
        r.resume(r)
        r.journal_unavailable(r)
        r.tick(r,0.5,lua.table())
        self.assertIn(("SESSION",None),received)
        self.assertIn(("TRACKED_ROOT_STATE",None),received)
        self.assertIn(("EQUIPMENT_AREA",SOURCE),received)

    def test_init_lua_parses_no_native_start(self):
        try:
            from lupa.luajit21 import LuaRuntime
        except ImportError:
            self.skipTest("local LuaJIT binding unavailable")
        lua=LuaRuntime()
        lua.execute("registerForEvent=function(...) end")
        path=Path(__file__).resolve().parents[1]/"mod"/"DeepBideTelemetry"/"init.lua"
        lua.execute(path.read_text(encoding="utf-8"))

if __name__=="__main__":
    unittest.main()
