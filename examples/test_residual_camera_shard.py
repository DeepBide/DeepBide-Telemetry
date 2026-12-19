"""Native 0.4 focused regressions: real LuaJIT hooks/tick, no game or network."""
from copy import deepcopy
from pathlib import Path
import unittest

from lupa.luajit21 import LuaRuntime

try:
    from .expanded_contract import validate_candidate
    from .residual_camera_shard import validate
except ImportError:
    from expanded_contract import validate_candidate
    from residual_camera_shard import validate


MOD = Path(__file__).resolve().parents[1] / "mod" / "DeepBideTelemetry"
EMITTED = "2026-12-13T05:30:10.000Z"
STUBS = r"""
hooks={}; rows={}; ticks=0; getter=0; resolutions=0; itemReads=0
function ObserveAfter(c,m,f) hooks[c.."."..m]=f end
function clock()
  if clockMissing then return nil end
  ticks=ticks+1;return string.format("2026-12-13T05:30:00.%03dZ",ticks)
end
function sink(r,t,b,p,l,w)
  r.producer_session="e4566142-363d-46a1-ba7c-f546c0af7747"
  rows[#rows+1]={row=r,bound=t,basis=b,w=w}
  return true
end
function id(n) return {hash=n} end
function entity(n) return {GetEntityID=function() return id(n) end} end
player=entity("14995206747258273431")
cameraID="18446744073709551615"; liveID=cameraID; power=false; state=1
ps={GetCameraState=function() getter=getter+1;return state end,
  IsON=function() return power end,IsOFF=function() return not power end,
  IsDisabled=function() return false end}
device={GetEntityID=function() return id(liveID) end, IsDevice=function() return true end,
  GetClassName=function() return "SurveillanceCamera" end,
  GetRecordID=function() return "Devices.Mock" end,
  GetDevicePS=function() return ps end,GetDeviceState=function() return power and 1 or 0 end}
Game={GetPlayer=function() return player end,
  FindEntityByID=function(v) resolutions=resolutions+1;return device end}
TDBID={ToStringDEBUG=function(v) return v.name or v end}
ItemID={IsValid=function(v) return v.valid end,
  GetCombinedHash=function(v) itemReads=itemReads+1;return v.uid end}
action={GetExecutor=function() return player end,GetRequesterID=function() return id(cameraID) end,
  GetObjectActionID=function() return "DeviceAction.ToggleStateClassHack" end,
  IsQuickHack=function() return true end,IsCompleted=function() return true end}
function scan() hooks["gameuiScannerGameController.OnScannedObjectChanged"]({},id(cameraID)) end
function finish() hooks["ScriptableDeviceAction.CompleteAction"](action) end
container=entity(122);container.itemTDBID={name="Items.generic_fanfic_shard",hash=45,length=26}
container.IsShardRead=function() return false end
event={activator=player,read=true,item={tdbid=container.itemTDBID,uid="18446744073709551614ULL",valid=true}}
function shard() hooks["ShardCaseContainer.OnShardCaseAnimationEnded"](container,event) end
"""


def plain(value):
    if hasattr(value, "items"):
        return {key: plain(v) for key, v in value.items()}
    return value


class CameraShard(unittest.TestCase):
    def run_lua(self, code, enabled=True):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(STUBS)
        g = lua.globals()
        g.eq = lua.execute((MOD / "native_equipment_25.lua").read_text(encoding="utf-8-sig"))
        g.native = lua.execute((MOD / "native_candidate_25.lua").read_text(encoding="utf-8-sig"))
        g.enabled = enabled
        lua.execute("agent=native.new(sink,eq,clock,true,true,enabled);agent:register();agent:resume()")
        lua.execute(code)
        events = [plain(g.rows[i]) for i in range(1, len(g.rows)+1)]
        selected = []
        for e in events:
            r = e["row"]
            if r["kind"] not in ("SCANNED_TARGET", "DEVICE_COMPLETION", "DEVICE_READBACK", "SHARD_STATE"):
                continue
            validate_candidate(r)
            if "w" in e:
                validate(r["kind"], e["w"], EMITTED, r)
            selected.append(e)
        return selected, (g.getter, g.resolutions, g.itemReads)

    def test_scanner_completion_delayed_scan_without_enum_to_power(self):
        rows, costs = self.run_lua("scan();finish();agent:tick(.24,player);assert(getter==1);"
                                   "power=true;agent:tick(.011,player);scan();power=false;scan()")
        before, completed, later, rescan, after = rows
        self.assertEqual(costs, (4, 4, 0))
        self.assertNotIn("w", completed)
        self.assertEqual([x["w"]["data"]["camera_state"] for x in (before, later, rescan, after)], [1]*4)
        self.assertEqual([x["row"]["data"]["device_state"]["on"]["value"]
                          for x in (before, later, rescan, after)], [False, True, True, False])
        self.assertEqual(later["w"]["data"]["completion_sequence"], completed["row"]["sequence"])
        self.assertEqual(later["w"]["data"]["entity_id"], "18446744073709551615")
        self.assertGreaterEqual(later["row"]["elapsed_ms"], 250)
        self.assertNotIn("bound", later)  # Only the readback has the fresh pre-read stamp.
        self.assertGreater(later["w"]["source_sample_utc"], completed["bound"])
        self.assertGreater(before["w"]["source_sample_utc"], before["bound"])

    def test_scanner_dedup_values_not_timestamps_and_no_camera_fallback(self):
        rows, _ = self.run_lua("scan();scan();state=0;scan();state=9;scan();state=nil;scan()")
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[1]["w"]["data"]["camera_state"], 0)
        self.assertEqual(rows[2]["w"]["reason"], "CAMERA_ENUM_UNRESOLVED")
        self.assertNotIn("w", rows[3])
        rows, _ = self.run_lua("device.GetRecordID=nil; scan();finish();agent:tick(.26,player)")
        self.assertEqual(rows[0]["row"]["reason"], "RECORD_UNRESOLVED")
        self.assertEqual(rows[0]["w"]["status"], "OBSERVED")
        self.assertNotIn("w", rows[-1])

    def test_no_readback_on_mismatch_expiry_supersession_or_generation(self):
        for command, reason in (
                ('liveID="345";agent:tick(.26,player)', "IDENTITY_MISMATCH"),
                ('agent:tick(2.1,player)', "READBACK_EXPIRED"),
                ('finish()', "READBACK_SUPERSEDED"),
                ('agent:suspend("SESSION_BOUNDARY");agent:resume();agent:tick(.26,player)', "SESSION_BOUNDARY")):
            rows, cost = self.run_lua("finish();" + command)
            closed = [x for x in rows if x["row"]["kind"] == "DEVICE_READBACK"]
            self.assertEqual(len(closed), 1)
            self.assertEqual(closed[0]["row"]["reason"], reason)
            self.assertNotIn("w", closed[0])
            self.assertEqual(cost[0], 0)
        rows, costs = self.run_lua("finish();agent.dropped=1;agent:tick(1.0,player)")
        self.assertEqual([x["row"]["kind"] for x in rows], ["DEVICE_COMPLETION"])
        self.assertEqual(costs[0], 0)

    def test_shard_original_event_only(self):
        rows, costs = self.run_lua("shard();event.read=false;shard();event=nil;shard()")
        first, second, missing = rows
        self.assertEqual(costs, (0, 0, 2))
        d = first["w"]["data"]
        self.assertEqual(first["basis"], "CALLBACK_AFTER_EVENT_UPPER_BOUND")
        self.assertEqual(first["bound"], first["w"]["callback_observed_utc"])
        self.assertEqual(first["w"]["status"], "OBSERVED")
        self.assertEqual(d["activator_id"], d["player_id"])
        self.assertIs(d["player_executor"], True)
        self.assertEqual(d["item_id"], "18446744073709551614")
        self.assertIs(d["read_requested"], True)
        self.assertIs(first["row"]["data"]["visited"]["value"], False)
        self.assertIs(second["w"]["data"]["read_requested"], False)
        self.assertEqual(second["w"]["status"], "OBSERVED")
        self.assertEqual(missing["w"]["reason"], "SHARD_EVENT_PARTIAL")
        self.assertNotIn("player_executor", missing["w"]["data"])

    def test_nonplayer_conflict_invalid_id_remain_unknown(self):
        for command, reason in (
                ("event.activator=entity(999)", "SHARD_NONPLAYER"),
                ("event.item.tdbid={name=container.itemTDBID.name,hash=99,length=26}", "SHARD_RECORD_CONFLICT"),
                ("event.item.valid=false", "SHARD_EVENT_PARTIAL"),
                ('event.item.uid="18446744073709551616"', "SHARD_EVENT_PARTIAL"),
                ("event.read=1", "SHARD_EVENT_PARTIAL"),
                ("event.activator=entity(0)", "SHARD_EVENT_PARTIAL")):
            rows, _ = self.run_lua(command+";shard()")
            self.assertEqual(rows[0]["w"]["reason"], reason)
            self.assertEqual(rows[0]["w"]["status"], "UNKNOWN")

    def test_no_clock_and_previous_profile_do_not_mint_witnesses(self):
        for prefix, enabled in (("clockMissing=true;", True), ("", False)):
            events, costs = self.run_lua(prefix+"scan();finish();agent:tick(.26,player);shard()", enabled)
            self.assertEqual(len(events), 4)
            self.assertFalse(any("w" in x for x in events))
            self.assertEqual(costs, (0, 2, 0))

    def test_scoped_byte_delta_and_calls_against_prior_carriers(self):
        import json
        code = "scan();finish();power=true;agent:tick(.26,player);scan();power=false;scan();shard()"
        prior, old_cost = self.run_lua(code, False)
        now, new_cost = self.run_lua(code, True)
        self.assertEqual(len(now), 6)
        self.assertEqual([x["row"] for x in prior], [x["row"] for x in now])
        self.assertEqual(old_cost, (0, 4, 0))
        self.assertEqual(new_cost, (4, 4, 1))
        # Incremental compact JSON field only, not a TCP/application benchmark.
        increments = [len(json.dumps({"residual_witness": x["w"]}, ensure_ascii=True,
                                     separators=(",", ":")).encode("ascii")) - 1
                      for x in now if "w" in x]
        self.assertEqual(increments, [269, 280, 269, 269, 471])

    def test_validator_rejects_rebinding_contradictions_and_inference(self):
        rows, _ = self.run_lua("scan();finish();agent:tick(.26,player);shard()")
        for idx, mutate in (
                (0, lambda w: w["data"].update(camera_state=True)),
                (0, lambda w: w.update(source_sample_utc="2026-12-13T05:30:11.000Z")),
                (0, lambda w: w.update(callback_observed_utc=EMITTED)),
                (0, lambda w: w.update(source="PlayerPuppet.Other")),
                (2, lambda w: w["data"].update(completion_sequence=True)),
                (2, lambda w: w["data"].update(completion_sequence=1)),
                (2, lambda w: w["data"].update(entity_id="33")),
                (2, lambda w: w["data"].update(consequence="SUCCESS")),
                (3, lambda w: w["data"].update(player_executor=1)),
                (3, lambda w: w["data"].update(read_requested=0)),
                (3, lambda w: w["data"].update(activator_id="11")),
                (3, lambda w: w["data"].update(item_id="00")),
                (3, lambda w: w["data"].update(item_record={"record_id": "Items.other"})),
                (3, lambda w: w["data"].update(visited=True)),
                (3, lambda w: w.update(source_sample_utc=EMITTED))):
            r, bad = rows[idx]["row"], deepcopy(rows[idx]["w"])
            mutate(bad)
            with self.assertRaises(ValueError):
                validate(r["kind"], bad, EMITTED, r)


if __name__ == "__main__":
    unittest.main()
