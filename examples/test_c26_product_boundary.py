"""Cross-layer 02.C wrapper tests (fixtures, not live CP2.51)."""
import unittest
from test_native_handoff import native
from test_native_witness import witness
from test_native_version03 import opened,w03

def progression(sidecar=True, *, observed=False, bound=True):
    row=native(2) if observed else native(
        2,"PROGRESSION",{"complete":False,"perks_complete":False},
        "UNKNOWN","PERKS_PARTIAL")
    f=w03(row,2,"PRE_READ_LOWER_BOUND" if bound else "UNQUALIFIED")
    if sidecar:
        f["payload"]["progression_stats"]={
            "source":"gameStatsSystem.GetStatValue",
            "level":{"availability":"OBSERVED","value":60} if bound else {"availability":"UNKNOWN"},
            "street_cred":{"availability":"UNKNOWN"}}
    return f

def ready03():
    w=opened(native_handoff=True,native_witness=True,native_witness_0_3=True)
    w.accept(w03(native(1,"SESSION",{"ready":True}),1))
    return w

class C26ProductBoundary(unittest.TestCase):
    def test_stats_not_perks(self):
        w=ready03()
        w.accept(progression())
        self.assertFalse(w.native_last["source_fresh"])
        self.assertTrue(w.native_last["progression_stats_source_fresh"])
        self.assertNotIn("PROGRESSION",w.facts)

    def test_no_clock_means_unknown_independent_stats(self):
        w=ready03()
        w.accept(progression(bound=False))
        self.assertFalse(w.native_last["progression_stats_source_fresh"])

    def test_03_rejects_missing_or_implausible_sidecar(self):
        w=ready03()
        with self.assertRaises(ValueError):w.accept(progression(False))
        w=ready03()
        f=progression()
        f["payload"]["progression_stats"]["level"]["value"]=True
        with self.assertRaises(ValueError):w.accept(f)
        self.assertIsNone(w.native_last)

    def test_02_does_not_accept_03_stats_sidecar(self):
        w=opened(native_handoff=True,native_witness=True,native_witness_0_3=True)
        s=witness(native(1,"SESSION",{"ready":True}),1)
        w.accept(s)
        f=progression(observed=True)
        f["payload"]["contract_version"]="0.2"
        f["provenance"]["native_handoff"]["version"]="0.2"
        with self.assertRaises(ValueError):w.accept(f)

    def test_exact_luajit_offer_preserves_legacy_bytes_and_handles_clock_reversal(self):
        from pathlib import Path
        from lupa.luajit21 import LuaRuntime
        init=(Path(__file__).resolve().parents[1]/"mod/DeepBideTelemetry/init.lua").read_text(encoding="utf-8-sig")
        start=init.index("nativeProductOffer = function(")
        end=init.index("-- Reuse the earlier CP2.5",start)
        lua=LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""
        connected=true
        config={native_product_handoff_0_1=true,native_product_witness_0_2=true}
        stamp='2026-12-13T02:00:00.500Z'
        function sourceTimestampUtc() return stamp end
        function sendObservation(kind,p) saved=p;return true end
        stats={source='gameStatsSystem.GetStatValue',
              level={availability='OBSERVED',value=60},street_cred={availability='UNKNOWN'}}
        row={kind='PROGRESSION'}
        """)
        lua.execute(init[start:end])
        g=lua.globals()
        def offered(bound):
            return g.nativeProductOffer(g.row,bound,"PRE_READ_LOWER_BOUND",g.stats)
        self.assertTrue(offered("2026-12-13T02:00:00.000Z"))
        self.assertEqual(g.saved.contract_version,"0.2")
        self.assertIsNone(g.saved.progression_stats)
        g.config.native_product_witness_0_3=True
        self.assertTrue(offered("2026-12-13T02:00:00.000Z"))
        self.assertEqual(g.saved.contract_version,"0.3")
        self.assertEqual(g.saved.progression_stats.level.value,60)
        self.assertTrue(offered("2026-12-13T02:00:00.750Z"))
        self.assertEqual(g.saved.source_time_basis,"UNQUALIFIED")
        self.assertEqual(g.saved.progression_stats.level.availability,"UNKNOWN")
        self.assertIsNone(g.saved.progression_stats.level.value)

    def test_exact_leaf_source_time_must_equal_root_time(self):
        from test_native_witness import root as tracked
        row=tracked(2,"TRACKED_ROOT_STATE",2,False)
        f=w03(row,2,"PRE_READ_LOWER_BOUND")
        f["payload"]["legacy_witness"]={
            "kind":"TRACKED_JOURNAL_ENTRY_STATE","status":"OBSERVED",
            "source":"gameJournalManager.GetTrackedEntry",
            "source_sample_utc":f["payload"]["source_sample_utc"],
            "data":{"present":True,"entry_hash":5,"native_state":2,"parent_hash":123},
        }
        w=ready03()
        w.accept(f)
        self.assertEqual(w.native_last["legacy_witness"]["status"],"OBSERVED")
        self.assertNotIn("TRACKED_JOURNAL_ENTRY_STATE",w.facts)
        f["payload"]["legacy_witness"]["source_sample_utc"]="2026-12-13T02:00:00.003Z"
        w=ready03()
        with self.assertRaises(ValueError):w.accept(f)

if __name__=="__main__":
    unittest.main()
