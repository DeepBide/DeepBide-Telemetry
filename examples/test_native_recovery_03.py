"""Native 0.3: offline 0.3 re-read vs historical loss; no game, files or OS peer."""
from pathlib import Path
import unittest

from receiver import Window, ProtocolError, NATIVE_KIND
from test_native_handoff import NOW, USER, native, menu
from test_native_witness import event, equipment, root, stash, witness


DIRECT = "PRE_READ_LOWER_BOUND"
SNAP = "SNAPSHOT_SOURCE_LOWER_BOUND"
CALLBACK = "CALLBACK_AFTER_EVENT_UPPER_BOUND"


def ts(ms):
    return f"2026-12-13T02:00:00.{ms:03d}Z"


def frame(row, index, basis="UNQUALIFIED", source=400, emitted=500):
    f = witness(row, index, basis, ts(source))
    f["payload"]["contract_version"] = "0.3"
    f["provenance"]["native_handoff"]["version"] = "0.3"
    f["timestamp"] = f["payload"]["emitted_utc"] = ts(emitted)
    if row["kind"] == "PROGRESSION":
        f["payload"]["progression_stats"] = {
            "source": "gameStatsSystem.GetStatValue",
            "level": {"availability": "UNKNOWN"},
            "street_cred": {"availability": "UNKNOWN"},
        }
    return f


def gap(seq, reason="EVENTS_DROPPED", src="Producer.budget", data=None):
    if data is None:
        data = {"count": 4} if reason == "EVENTS_DROPPED" else {}
    row = native(seq, "SOURCE_GAP", data, "UNKNOWN", reason)
    row["source"] = src
    return row


class Recovery03Tests(unittest.TestCase):
    def setUp(self):
        self.mono, self.utc, self.index = 1., NOW, 0
        self.w = self.window()
        self.play(10)
        self.send(native(1, "SESSION", {"ready": True}), emitted=20)

    def window(self):
        return Window(game_version="2.51", native_handoff=True, native_witness=True,
                      native_witness_0_3=True, clock=lambda: self.mono, utc_clock=lambda: self.utc)

    def play(self, ms, active=True, loading=False):
        self.index += 1
        self.mono += .01
        f = menu(1000 + self.index)
        f["timestamp"] = ts(ms)
        if not active:
            f["payload"].update(is_menu=True, is_loading=loading,
                                normalized_category="loading" if loading else "inventory")
        self.w.accept(f)

    def send(self, row, basis="UNQUALIFIED", source=400, emitted=500, advance=.01):
        self.mono += advance
        self.index += 1
        self.w.accept(frame(row, self.index, basis, source, emitted))
        return self.w.native_last

    def budget(self, seq=2):
        receipt = self.send(gap(seq), emitted=200)
        self.assertEqual(receipt["last_loss_scope"], "BUDGET")
        self.assertEqual(receipt["budget_barrier_sequence"], seq)
        self.assertTrue(receipt["integrity_gap"])
        self.play(300)

    def test_budget_then_independent_read_same_generation_and_loss_retained(self):
        self.budget()
        r = self.send(equipment(3), DIRECT)
        self.assertTrue(r["source_fresh"] and r["post_barrier_read"] and r["integrity_gap"])
        self.assertEqual((r["source"], r["generation"], r["sequence"]),
                         ("TransactionSystem.GetItemData", 1, 3))
        self.assertEqual((r["loss_records"], r["events_dropped"]), (1, 4))
        self.assertTrue(self.w.native_gap)
        self.assertNotIn(NATIVE_KIND, self.w.facts)
        self.assertNotIn("item_id", r)

    def test_order_does_not_make_old_equal_or_unqualified_source_new(self):
        self.budget()
        for seq, src in ((3, 100), (4, 200)):
            self.assertFalse(self.send(equipment(seq), DIRECT, src)["source_fresh"])
        self.assertFalse(self.send(equipment(5))["source_fresh"])
        self.assertTrue(self.send(equipment(6), DIRECT)["source_fresh"])

    def test_second_gap_revokes_first_recovery(self):
        self.budget()
        self.assertTrue(self.send(equipment(3), DIRECT)["source_fresh"])
        r = self.send(gap(4), emitted=600)
        self.assertFalse(r["source_fresh"] or r["post_barrier_read"])
        self.assertEqual((r["events_dropped"], r["budget_barrier_sequence"]), (8, 4))
        self.play(650)
        self.assertFalse(self.send(equipment(5), DIRECT, 550, 690)["source_fresh"])
        self.assertTrue(self.send(equipment(6), DIRECT, 700, 750)["source_fresh"])

    def test_unrelated_hook_and_callbacks_never_restore_events(self):
        r = self.send(gap(2, "HOOK_UNAVAILABLE", event(2)["source"]), emitted=200)
        self.assertEqual(r["last_loss_scope"], "SOURCE")
        r = self.send(equipment(3), DIRECT, source=100)
        self.assertTrue(r["source_fresh"])
        self.assertFalse(r["post_barrier_read"])
        self.assertIsNone(r["source_barrier_sequence"])
        self.budget(4)
        r = self.send(event(5), CALLBACK)
        self.assertFalse(r["source_fresh"] or r["post_barrier_read"])
        self.assertNotIn("SCANNER_STATE", self.w.facts)

    def test_poll_loss_scoped_equipment_step_and_independent_retry(self):
        self.send(gap(2, "POLL_READ_ERROR", "Producer.scheduler", {"step": 8}), emitted=200)
        self.assertFalse(self.send(equipment(3), DIRECT, 200)["source_fresh"])
        self.assertTrue(self.send(native(4), DIRECT, 100)["source_fresh"])
        r = self.send(equipment(5), DIRECT, 400)
        self.assertEqual(r["source_barrier_sequence"], 2)
        self.assertTrue(r["post_barrier_read"])

    def test_budget_does_not_erase_newer_scoped_gap_or_old_callback_loss(self):
        self.budget()
        self.send(gap(3, "POLL_READ_ERROR", "Producer.scheduler", {"step": 8}), emitted=500)
        self.assertFalse(self.send(equipment(4), DIRECT, 400, 600)["source_fresh"])
        self.assertTrue(self.send(native(5), DIRECT, 400, 600)["source_fresh"])
        self.assertTrue(self.send(equipment(6), DIRECT, 650, 700)["post_barrier_read"])

    def test_no_recovery_through_source_reason_mismatch_or_unknown_scope(self):
        self.send(gap(2, src=event(2)["source"]), emitted=150)
        self.budget(3)
        r = self.send(equipment(4), DIRECT)
        self.assertTrue(r["recovery_blocked"])
        self.assertFalse(r["source_fresh"])

    def test_coarse_or_future_budget_time_not_qualified(self):
        for stamp in ("2026-12-13T02:00:00Z", "2026-12-13T02:00:02.500Z"):
            with self.subTest(stamp=stamp):
                self.setUp()
                f = frame(gap(2), 500)
                f["timestamp"] = f["payload"]["emitted_utc"] = stamp
                self.w.accept(f)
                self.play(300)
                self.assertFalse(self.send(equipment(3), DIRECT)["source_fresh"])

    def test_post_gap_renewal_must_cross_monotonic_watermark(self):
        self.send(gap(2), emitted=200)
        f = menu(777)
        f["timestamp"] = ts(300)
        self.w.accept(f)
        self.assertFalse(self.send(equipment(3), DIRECT, advance=0.)["source_fresh"])
        self.play(310)
        self.assertTrue(self.send(equipment(4), DIRECT)["source_fresh"])

    def test_menu_reentry_and_loading_not_a_reusable_ack(self):
        self.send(gap(2), emitted=200)
        self.assertFalse(self.send(equipment(3), DIRECT)["source_fresh"])
        self.play(400, False)
        self.assertFalse(self.send(equipment(4), DIRECT)["source_fresh"])
        self.play(490)
        self.assertFalse(self.send(equipment(5), DIRECT, 480, 520)["source_fresh"])
        self.assertTrue(self.send(equipment(6), DIRECT, 540, 550)["source_fresh"])
        self.play(600, False, loading=True)
        self.play(700)
        with self.assertRaises(ProtocolError):
            self.send(equipment(7), DIRECT, 750, 800)
        self.assertTrue(self.w.closed)
        self.assertIsNone(self.w.native_last)

    def test_menu_expiry_revokes_without_retiming(self):
        self.budget()
        self.mono += 2.1
        self.assertFalse(self.send(equipment(3), DIRECT)["source_fresh"])

    def test_invalid_identity_order_or_source_closes_review(self):
        for mode in ("seq", "session", "source", "generation", "bad_time", "stale"):
            with self.subTest(mode=mode):
                self.setUp()
                self.budget()
                row = equipment(5 if mode == "seq" else 3)
                if mode == "session":
                    row["producer_session"] = USER
                if mode == "source":
                    row["source"] = "Producer.budget"
                if mode == "generation":
                    row["generation"] = 2
                if mode == "stale":
                    self.utc += 7
                with self.assertRaises(ProtocolError):
                    self.send(row, DIRECT, 800 if mode == "bad_time" else 400)
                self.assertIsNone(self.w.native_last)
                self.assertFalse(self.w.native_replay.ready)

    def test_reconnect_cannot_continue_the_old_sequence(self):
        self.budget()
        old = self.w
        old.close()
        self.w = self.window()
        self.play(300)
        with self.assertRaises(ProtocolError):
            self.send(equipment(3), DIRECT)
        self.assertIsNone(self.w.native_last)

    def test_no_cross_gap_root_transition_or_unqualified_anchor(self):
        self.send(root(2, "TRACKED_ROOT_STATE", 2, False), DIRECT, 50, 100)
        self.budget(3)
        with self.assertRaises(ProtocolError):
            self.send(root(4, "ROOT_JOURNAL_READBACK", 3, True), DIRECT)
        self.setUp()
        self.budget()
        self.send(root(3, "TRACKED_ROOT_STATE", 2, False))
        r = self.send(root(4, "ROOT_JOURNAL_READBACK", 3, True), DIRECT)
        self.assertFalse(r["source_fresh"])
        self.assertNotIn("quest_completed", self.w.facts)

    def test_independent_source_gap_does_not_split_atomic_stash(self):
        self.send(stash(2, "STASH_SNAPSHOT"), SNAP, 100, 150)
        self.send(gap(3, "HOOK_UNAVAILABLE", event(3)["source"]), emitted=200)
        r = self.send(stash(4, "STASH_SNAPSHOT_CHUNK"), SNAP, 100, 500)
        self.assertTrue(r["stash_atomic_review"])
        self.assertFalse(r["source_fresh"])
        self.assertNotIn("STASH_SNAPSHOT", self.w.facts)

    def test_budget_revokes_partial_stash_without_retiming(self):
        self.send(stash(2, "STASH_SNAPSHOT"), SNAP, 100, 150)
        self.budget(3)
        with self.assertRaises(ProtocolError):
            self.send(stash(4, "STASH_SNAPSHOT_CHUNK"), SNAP, 100, 500)
        self.setUp()
        self.budget()
        self.send(stash(3, "STASH_SNAPSHOT"), SNAP, 100, 350)
        r = self.send(stash(4, "STASH_SNAPSHOT_CHUNK"), SNAP, 100, 500)
        self.assertFalse(r["stash_atomic_review"] or r["source_fresh"])
        self.send(stash(5, "STASH_SNAPSHOT", 8), SNAP, 400, 500)
        r = self.send(stash(6, "STASH_SNAPSHOT_CHUNK", 8), SNAP, 400, 550)
        self.assertTrue(r["stash_atomic_review"])
        self.assertFalse(r["source_fresh"])

    def test_explicit_close_and_new_authoritative_generation_only(self):
        self.budget()
        self.send(native(3, "SESSION", {"ready": False}), emitted=310)
        self.play(350)
        self.send(native(1, "SESSION", {"ready": True}, generation=2), emitted=360)
        row = equipment(2)
        row["generation"] = 2
        r = self.send(row, DIRECT)
        self.assertTrue(r["source_fresh"])
        self.assertFalse(r["integrity_gap"])
        self.assertIsNone(r["budget_barrier_sequence"])
        self.assertEqual(r["events_dropped"], 4)

    def test_hook_invalidates_related_direct_not_other_families(self):
        self.send(gap(2, "CALLBACK_READ_ERROR", "gameJournalManager.ChangeEntryStateByHash"),
                  emitted=200)
        r = self.send(root(3, "TRACKED_ROOT_STATE", 2, False), DIRECT, 100, 250)
        self.assertFalse(r["source_fresh"])
        self.assertEqual(r["source_barrier_sequence"], 2)
        self.assertTrue(self.send(equipment(4), DIRECT, 100, 300)["source_fresh"])
        self.assertTrue(self.send(root(5, "TRACKED_ROOT_STATE", 2, True), DIRECT)["source_fresh"])

    def test_03_provenance_numeric_alias_does_not_bind(self):
        for key, alias in (("generation", True), ("generation", 1.0), ("sequence", 2.0)):
            with self.subTest(key=key, alias=alias):
                self.setUp()
                f = frame(equipment(2), 500, DIRECT)
                f["provenance"]["native_handoff"][key] = alias
                with self.assertRaises(ProtocolError):
                    self.w.accept(f)
                self.assertIsNone(self.w.native_last)

    def test_03_fractional_source_requires_fractional_emission(self):
        self.budget()
        f = frame(equipment(3), 500, DIRECT)
        f["timestamp"] = f["payload"]["emitted_utc"] = "2026-12-13T02:00:01Z"
        with self.assertRaises(ProtocolError):
            self.w.accept(f)
        self.assertIsNone(self.w.native_last)

    def test_pending_close_losses_are_not_a_reusable_barrier(self):
        self.budget()
        r = self.send(native(3, "SESSION", {"ready": False, "dropped_events": 3}), emitted=350)
        self.assertEqual((r["events_dropped"], r["loss_records"], r["last_loss_scope"]),
                         (7, 2, "SESSION_CLOSE"))
        self.assertIsNone(r["budget_barrier_sequence"])
        self.assertFalse(r["source_fresh"] or r["post_barrier_read"])

    def test_luajit_real_budget_and_unchanged_base_only_marker(self):
        from lupa.luajit21 import LuaRuntime

        lua = LuaRuntime(unpack_returned_tuples=True)
        moddir = Path(__file__).resolve().parents[1] / "mod" / "DeepBideTelemetry"
        lua.execute("""
            registerForEvent=function(...) end
            hooks={}
            ObserveAfter=function(c,m,f) hooks[c..'.'..m]=f end
        """)
        mod = lua.execute((moddir / "native_candidate_25.lua").read_text(encoding="utf-8"))
        # Exercise the actual sendObservation serialization boundary, with
        # only an in-memory sink; never invoke onInit or a real socket.
        offer = lua.execute((moddir / "init.lua").read_text(encoding="utf-8") + """
            return function(reader,poll,renew)
                config={native_budget_fence_0_1=true}
                connected=true
                socket={SendCommand=function() return true end}
                nativeCandidate25=reader
                candidateBaseRenewDue=renew
                candidateBasePollSequence=poll
                local result={}
                json={encode=function(e) result[e.observation_type]=e.provenance; return "{}" end}
                for _,k in ipairs({"MENU_STATE","COMBAT_STATE","ACTIVE_QUEST",
                                   "ACTIVE_OBJECTIVE","PLAYER_POSITION"}) do
                    assert(sendObservation(k,{},"offline",false,"test"))
                end
                return result
            end
        """)
        got = []
        lua.globals().record = lambda row, stamp, basis: got.append(
            (row["kind"], row["sequence"], row["source"], row["reason"],
             row["data"]["count"], stamp, basis))
        sink = lua.eval("function(row,stamp,basis) record(row,stamp,basis); return true end")
        clock = lua.eval("function() return '2026-12-13T02:00:00.400Z' end")
        r = mod.new(sink, None, clock, True, True)
        r.register(r)
        r.resume(r)
        self.assertIsNone(offer(r, 1, True)["MENU_STATE"]["native_budget_fence"])
        cb = lua.globals().hooks["gameuiScannerGameController.OnStateChanged"]
        for n in range(27):
            cb(None, n % 2)
        self.assertIsNone(r.budget_fence(r))
        self.assertEqual(r.dropped, 4)
        r.tick(r, 1., lua.table())
        self.assertEqual(r.budget_fence(r), (1, 25))
        self.assertIn(("SOURCE_GAP", 25, "Producer.budget", "EVENTS_DROPPED", 4, None, None), got)
        offered = offer(r, 2, True)
        for k in ("MENU_STATE", "COMBAT_STATE", "ACTIVE_QUEST", "ACTIVE_OBJECTIVE"):
            self.assertEqual(dict(offered[k]["native_budget_fence"]),
                             {"version": "0.1", "generation": 1,
                              "barrier_sequence": 25, "poll_sequence": 2})
        self.assertIsNone(offered["PLAYER_POSITION"]["native_budget_fence"])
        self.assertIsNone(offer(r, 3, False)["MENU_STATE"]["native_budget_fence"])
        vehicle = lua.eval("""{
            GetCurrentSpeed=function() return 12.5 end,
            GetEntityID=function() return {hash='123'} end,
            IsPlayerDriver=function() return true end
        }""")
        r.vehicle(r, vehicle, ts(400))
        self.assertTrue(any(kind == "VEHICLE_NATIVE" and seq > 25 and stamp == ts(400)
                            and basis == DIRECT for kind, seq, _, _, _, stamp, basis in got))
        for n in range(30):
            cb(None, n % 2)
        self.assertIsNone(r.budget_fence(r))
        self.assertIsNone(offer(r, 4, True)["COMBAT_STATE"]["native_budget_fence"])
        r.tick(r, 1., lua.table())
        second = r.budget_fence(r)
        self.assertEqual(second[0], 1)
        self.assertGreater(second[1], 25)
        self.assertEqual(offer(r, 5, True)["ACTIVE_QUEST"]["native_budget_fence"]["barrier_sequence"],
                         second[1])
        closed = []
        lua.globals().record = lambda row, stamp, basis: closed.append(
            (row["kind"], row["data"]["dropped_events"]))
        r.suspend(r, "NOT_READY")
        self.assertIsNone(r.budget_fence(r))
        self.assertEqual(closed[-1], ("SESSION", 0))  # barriers already accounted
        r.resume(r)
        self.assertIsNone(r.budget_fence(r))
        for n in range(27):
            cb(None, n % 2)
        r.suspend(r, "NOT_READY")
        self.assertEqual(closed[-1], ("SESSION", 4))  # no new barrier offered


if __name__ == "__main__":
    unittest.main()
