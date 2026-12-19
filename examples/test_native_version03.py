"""Version-negotiation assertions for the opt-in Native 0.3 envelope."""
import unittest
from receiver import Window, ProtocolError
from test_native_handoff import NOW, menu, native
from test_native_witness import witness, equipment

def w03(row,index,basis="UNQUALIFIED"):
    f=witness(row,index,basis)
    f["payload"]["contract_version"]="0.3"
    f["provenance"]["native_handoff"]["version"]="0.3"
    return f

def opened(**kwargs):
    window=Window(game_version="2.51",utc_clock=lambda:NOW,clock=lambda:1.,**kwargs)
    window.accept(menu(100))
    return window

class NativeVersion03Tests(unittest.TestCase):
    def test_explicit_cumulative_opt_in(self):
        for opts in ({}, {"native_handoff": True}, {"native_handoff": True,"native_witness": True}):
            with self.subTest(opts=opts):
                w=opened(**opts)
                with self.assertRaises(ProtocolError):
                    w.accept(w03(native(1,"SESSION",{"ready":True}),1))
        with self.assertRaises(ProtocolError):
            opened(native_handoff=True,native_witness_0_3=True)

    def test_03_review_does_not_promote_to_product(self):
        w=opened(native_handoff=True,native_witness=True,native_witness_0_3=True)
        w.accept(w03(native(1,"SESSION",{"ready":True}),1))
        w.accept(w03(equipment(2),2,"PRE_READ_LOWER_BOUND"))
        self.assertTrue(w.native_last["source_fresh"])
        self.assertNotIn("NATIVE_CANDIDATE_HANDOFF",w.facts)

    def test_03_explicit_receiver_can_read_02(self):
        w=opened(native_handoff=True,native_witness=True,native_witness_0_3=True)
        w.accept(witness(native(1,"SESSION",{"ready":True}),1))
        w.accept(witness(equipment(2),2,"PRE_READ_LOWER_BOUND"))
        self.assertTrue(w.native_last["source_fresh"])

    def test_provenance_version_mismatch_fails_closed(self):
        w=opened(native_handoff=True,native_witness=True,native_witness_0_3=True)
        f=w03(native(1,"SESSION",{"ready":True}),1)
        f["provenance"]["native_handoff"]["version"]="0.2"
        with self.assertRaises(ProtocolError):
            w.accept(f)

    def test_no_live_switch_from_03_to_prior(self):
        w=opened(native_handoff=True,native_witness=True,native_witness_0_3=True)
        w.accept(w03(native(1,"SESSION",{"ready":True}),1))
        with self.assertRaises(ProtocolError):
            w.accept(witness(equipment(2),2,"PRE_READ_LOWER_BOUND"))

    def test_no_live_switch_from_prior_to_03(self):
        w=opened(native_handoff=True,native_witness=True,native_witness_0_3=True)
        w.accept(witness(native(1,"SESSION",{"ready":True}),1))
        with self.assertRaises(ProtocolError):
            w.accept(w03(equipment(2),2,"PRE_READ_LOWER_BOUND"))

if __name__=="__main__":
    unittest.main()
