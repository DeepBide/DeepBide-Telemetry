"""Native 0.3: replay only fabricated objects; no game, network, identifiers or feeds."""
from copy import deepcopy
from pathlib import Path
import unittest

from legacy_witness import validate_legacy_witness
try:
    from lupa.luajit21 import LuaRuntime, lua_type
except ImportError:
    LuaRuntime = None

STAMP = "2026-12-13T01:02:03.400Z"
END = "2026-12-13T01:02:03.450Z"


def unpack(t):
    if lua_type(t) != "table":
        return t
    if len(t):
        return [unpack(t[i + 1]) for i in range(len(t))]
    return {k: unpack(v) for k, v in t.items()}


def checked(kind, w):
    return validate_legacy_witness(kind, w, END)


class StrictSchema(unittest.TestCase):
    def test_strict_envelope_and_negative_scope(self):
        w = dict(kind="VISIBLE_TARGET_SET", source="TargetingSystem.GetTargetParts.Visible",
                 status="UNAVAILABLE", reason="VISIBLE_SOURCE", source_sample_utc=STAMP, data={})
        self.assertEqual(checked("PROXIMITY", w), w)
        for changes in (dict(source_sample_utc="2026-12-13T01:02:04.100Z"),
                        dict(source_sample_utc="2026-12-13"), dict(unknown=0),
                        dict(data={"present": False}), dict(reason="TRACKED_SOURCE"),
                        dict(source="TargetingSystem.GetTargetParts.Complete"), dict(status="OBSERVED")):
            with self.assertRaises(ValueError):
                checked("PROXIMITY", w | changes)
        for route in ["ROOT_JOURNAL_READBACK", "TRACKED_ROOT_STATE", "SOURCE_GAP", "SESSION"]:
            with self.assertRaises(ValueError):
                checked(route, w)

    def test_identity_types_privacy_and_limits(self):
        w = dict(kind="VISIBLE_TARGET_SET", source="TargetingSystem.GetTargetParts.Visible",
                 status="OBSERVED", source_sample_utc=STAMP, data=dict(
                     tested_set="visible", max_distance_m=20, raw_target_part_count=1,
                     truncated=False, entities=[dict(entity_id="12", target_part_count=1)]))
        checked("PROXIMITY", w)
        for bad in [dict(tested_set="complete"), dict(raw_target_part_count=2),
                    dict(raw_target_part_count=True), dict(max_distance_m=10),
                    dict(entities=w["data"]["entities"]*2, raw_target_part_count=2),
                    dict(truncated=True)]:
            with self.assertRaises(ValueError):
                checked("PROXIMITY", w | {"data": w["data"] | bad})
        for bad in [dict(entity_id=12), dict(entity_id="0"), dict(entity_id="012"),
                    dict(entity_id=str(2**64)), dict(distance_m=float("nan")), dict(text="private")]:
            x = deepcopy(w)
            x["data"]["entities"][0].update(bad)
            with self.assertRaises(ValueError):
                checked("PROXIMITY", x)

    def test_leaf_is_not_root_or_text(self):
        w = dict(kind="TRACKED_JOURNAL_ENTRY_STATE", source="gameJournalManager.GetTrackedEntry",
                 source_sample_utc=STAMP, status="OBSERVED",
                 data=dict(present=True, entry_hash=5, native_state=2, parent_hash=6))
        checked("TRACKED_ROOT_STATE", w)
        for changes in (dict(native_state="2"), dict(native_state=True), dict(entry_hash=0),
                        dict(parent_hash=5), dict(present=False), dict(journal_text="private")):
            with self.assertRaises(ValueError):
                checked("TRACKED_ROOT_STATE", w | {"data": w["data"] | changes})


@unittest.skipUnless(LuaRuntime, "requires optional lupa.luajit21")
class Reader(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        path = Path(__file__).resolve().parents[1] / "mod" / "DeepBideTelemetry" / "native_candidate_25.lua"
        self.lua.globals().M = self.lua.execute(path.read_text(encoding="utf-8-sig"))
        self.lua.globals().stamp = STAMP
        self.lua.execute("""
            player={GetWorldPosition=function()return {x=0,y=0,z=0} end}
            function entity(id)
              return {GetEntityID=function() return {hash=id} end,
                GetClassName=function() return "Dummy" end,
                GetWorldPosition=function() return {x=4,y=3,z=0} end}
            end
            function part(id)
              return {GetComponent=function() return {GetEntity=function() return entity(id) end} end}
            end
            gameTargetingSet={Complete=3,Visible=77} -- two distinct synthetic constants, not RTTI claims
            TSQ_ALL=function()return {testedSet=3} end
            calls=0
            parts={part(23),part(23),part("18446744073709551615ULL")}
            Game={GetTargetingSystem=function()
              return {GetTargetParts=function(_,p,q)
                calls=calls+1
                if q.testedSet==3 then return {} end
                assert(q.testedSet==77 and q.maxDistance==20)
                assert(q.filterObjectByDistance and q.ignoreInstigator)
                return true,parts
              end}
            end}
            parent={hash=10,GetClassName=function()return "gameJournalQuest" end}
            entry={hash=-2,GetClassName=function()return "gameJournalQuestObjective" end}
            j={GetEntryHash=function(_,e)return e.hash end,
               GetEntryState=function(_,e)if e==entry then return 1 else return 2 end end,
               GetParentEntry=function(_,e)if e==entry then return parent end end,
               GetTrackedEntry=function()error("must not reread")end}
        """)

    def test_visible_source_shape_dedupe_and_scope(self):
        w = checked("PROXIMITY", unpack(self.lua.eval("M.read_visible(player,stamp)")))
        self.assertEqual(self.lua.globals().calls, 1)
        self.assertEqual(w["data"]["entities"][0]["entity_id"], "18446744073709551615")
        self.assertEqual(w["data"]["entities"][1]["target_part_count"], 2)
        self.assertEqual(w["data"]["entities"][1]["distance_m"], 5)
        self.lua.execute("parts={};for i=1,33 do parts[i]=part(i) end")
        w = checked("PROXIMITY", unpack(self.lua.eval("M.read_visible(player,stamp)")))
        self.assertEqual((w["status"], len(w["data"]["entities"])), ("UNKNOWN", 32))
        self.lua.execute("parts={};for i=1,513 do parts[i]=part(i) end")
        w = checked("PROXIMITY", unpack(self.lua.eval("M.read_visible(player,stamp)")))
        self.assertEqual(w["reason"], "VISIBLE_BUDGET")

    def test_no_assumption_on_default_missing_enum_clock_or_budget(self):
        self.lua.execute("gameTargetingSet.Visible=nil")
        self.assertIsNone(self.lua.eval("M.read_visible(player,nil)"))
        for expr, reason in [("M.read_visible(player,stamp)", "VISIBLE_SOURCE"),
                             ("M.read_visible(player,stamp,true)", "VISIBLE_BUDGET")]:
            self.assertEqual(checked("PROXIMITY", unpack(self.lua.eval(expr)))["reason"], reason)
        self.assertEqual(self.lua.globals().calls, 0)

    def test_leaf_single_selection_and_own_state(self):
        w = checked("TRACKED_ROOT_STATE", unpack(self.lua.eval("M.read_tracked(j,entry,stamp)")))
        self.assertEqual(w["data"], dict(present=True, entry_hash=2**32-2, parent_hash=10, native_state=1))
        for expr, status in [("nil,nil", "UNAVAILABLE"), ("j,nil", "ABSENT"), ("j,{}", "UNKNOWN")]:
            w = checked("TRACKED_ROOT_STATE", unpack(self.lua.eval(f"M.read_tracked({expr},stamp)")))
            self.assertEqual(w["status"], status)

    def test_one_real_emit_sidecar_no_diag_reinterpretation(self):
        for flag in (False, True):
            self.lua.globals().flag = flag
            self.lua.execute("""
                payload=nil;leaf=nil
                c=M.new(function(row,t,b,stats,legacy)
                    if row.kind=="TRACKED_ROOT_STATE" then payload=row;leaf=legacy end
                    return true end,nil,function()return stamp end,true,flag)
                c:resume()
                c:tracked_root(j,entry,stamp)
            """)
            row = unpack(self.lua.globals().payload)
            self.assertNotIn("legacy_witness", row)
            self.assertEqual(row["data"]["entry_hash"], 10)
            side = unpack(self.lua.globals().leaf)
            if flag:
                self.assertEqual(checked("TRACKED_ROOT_STATE", side)["data"]["entry_hash"], 2**32-2)
            else:
                self.assertIsNone(side)


if __name__ == "__main__":
    unittest.main()
