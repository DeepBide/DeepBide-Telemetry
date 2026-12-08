"""Offline v0.2 nearby-only contract, not native activity qualification."""
import unittest
from datetime import datetime, timezone
from receiver import Window, ProtocolError, NCPD_KIND
from test_receiver import obs, menu, heartbeat, TIME

BASE=datetime.fromisoformat(TIME.replace("Z","+00:00")).timestamp()
def stamp(t):
    return datetime.fromtimestamp(BASE+t,timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")
def marker(n=2,generation=1,seq=1,t=0,**changes):
    p={"contract_version":"0.2","generation":generation,"sample_seq":seq,"availability":"NEARBY",
       "poi_hash":"505","quest_root_status":"ABSENT","variant":"GangWatchVariant",
       "native_mappin_phase":"DiscoveredPhase","distance_m":2.0,"sample_kind":"nearby",
       "mappin_phase_fresh":True,"journal_root_verified":False}
    p.update(changes)
    f=obs(NCPD_KIND,p,n);f["timestamp"]=stamp(t)
    f["provenance"]["ncpd_parallel_candidate"]={"version":"0.2","generation":generation,"game_version":"2.5","terminal_mapping":"NONE","product_admission":"DIAGNOSTIC_ONLY"}
    return f
def neg(n=3,generation=1,seq=2,t=0,reason="MENU"):
    f=marker(n,generation,seq,t)
    f["payload"]={"contract_version":"0.2","generation":generation,"sample_seq":seq,"availability":"UNAVAILABLE","reason":reason}
    return f

class Nearby(unittest.TestCase):
    def setUp(self):
        self.now=self.wall=0.0
        self.w=Window(ncpd_nearby=True,clock=lambda:self.now,utc_clock=lambda:BASE+self.wall)
        self.m(1)
    def m(self,n,gameplay=True,loading=False):
        f=menu(n,loading)
        if not gameplay and not loading:f["payload"].update(is_menu=True,normalized_category="inventory")
        f["timestamp"]=stamp(self.wall)
        return self.w.accept(f)
    def at(self,t):
        self.now=self.wall=t
    def accept(self,f):
        self.assertEqual(self.w.accept(f)["status"],"accepted")
    def current(self):
        return NCPD_KIND in self.w.summary()["current_fact_types"]
    def test_root_zero_separate_identity(self):
        self.accept(marker());self.assertTrue(self.current())
        p=self.w.facts[NCPD_KIND][1];self.assertEqual(p["quest_root_status"],"ABSENT")
        self.assertNotIn("quest_hash",p)
    def test_root_optional_ref_and_exact_id(self):
        self.accept(marker(quest_hash="-2147483648",quest_root_status="REFERENCED",poi_hash="-1",poi_id="test_poi_1"))
        self.assertTrue(self.current())
    def test_never_current_or_terminal(self):
        for changes in ({"availability":"CURRENT"},{"availability":"COMPLETED"},{"native_mappin_phase":"CompletedPhase"},
                        {"journal_root_verified":True},{"native_quest_state":"Succeeded"},{"engaged":True}):
            self.setUp()
            with self.assertRaises(ProtocolError):self.accept(marker(**changes))
            self.assertFalse(self.current())
    def test_malformed_identity(self):
        for changes in ({"poi_hash":"0"},{"poi_hash":"00"},{"poi_hash":"4294967295"},{"poi_hash":"1ULL"},
                        {"quest_hash":"0"},{"quest_root_status":"REFERENCED"},{"poi_id":"../secret"},
                        {"poi_id":True},{"poi_id":""},{"distance_m":True},{"distance_m":115.1},
                        {"native_mappin_phase":"UndiscoveredPhase"},{"variant":"Other"}):
            self.setUp()
            with self.assertRaises(ProtocolError):self.accept(marker(**changes))
    def test_legacy_rejected(self):
        self.w=Window(clock=lambda:0,utc_clock=lambda:BASE);self.m(1)
        with self.assertRaises(ProtocolError):self.accept(marker())
    def test_legacy_shape_and_forged_proof_rejected(self):
        for change in ("version","shape","attestation"):
            self.setUp();f=marker()
            if change=="version":f["provenance"]["ncpd_parallel_candidate"]["version"]="0.1"
            elif change=="shape":f["payload"].pop("poi_hash")
            else:f["provenance"]["game_version_attestation"]=True
            with self.assertRaises(ProtocolError):self.accept(f)
    def test_negative_revokes_no_identity(self):
        for reason in ("AMBIGUOUS","READ_FAILED","PARTIAL","ENTRY_LIMIT","TIME_BUDGET","IDENTITY_UNRESOLVED","NO_ELIGIBLE_MARKER"):
            self.setUp();self.accept(marker());self.at(1)
            self.accept(neg(t=1,reason=reason));self.assertFalse(self.current())
            self.accept(marker(4,1,3,1));self.assertTrue(self.current())
    def test_menu_generation_and_recovery(self):
        self.accept(marker());self.at(1);self.m(3,False);self.assertFalse(self.current())
        self.accept(neg(4,t=1));self.at(2);self.m(5)
        self.accept(marker(6,2,3,2));self.assertTrue(self.current())
    def test_menu_cannot_restore_old_generation(self):
        self.accept(marker());self.at(1);self.m(3,False);self.m(4)
        with self.assertRaises(ProtocolError):self.accept(marker(5,1,2,1))
    def test_boundary_before_menu_loading(self):
        self.accept(marker());self.at(1);self.accept(neg(reason="WORLD_BOUNDARY",t=1));self.assertFalse(self.current())
        self.m(4,False,True);self.m(5);self.accept(marker(6,2,3,1));self.assertTrue(self.current())
    def test_expiry_independent_source_and_ingress(self):
        self.accept(marker())
        for i in range(1,7):
            self.at(i);self.m(i+2)
        self.assertFalse(self.current())
        self.accept(marker(10,1,2,6));self.assertTrue(self.current())
        self.wall=12;self.m(11);self.assertFalse(self.current())
    def test_stale_menu_does_not_authorize_marker(self):
        self.at(2)
        with self.assertRaises(ProtocolError):self.accept(marker(t=2))
    def test_stale_and_future_source(self):
        for t in (-6,1):
            self.setUp()
            with self.assertRaises(ProtocolError):self.accept(marker(t=t))
    def test_seq_gap_duplicate_old_generation_and_mixed_epoch(self):
        for mode in ("seq","gen","epoch","duplicate","backward"):
            self.setUp();self.accept(marker());self.at(1);self.m(3);f=marker(4,1,2,1)
            if mode=="seq":f["payload"]["sample_seq"]=3
            elif mode=="gen":
                f["payload"]["generation"]=2;f["provenance"]["ncpd_parallel_candidate"]["generation"]=2
            elif mode=="epoch":f["session_id"]="00000000-0000-4000-8000-000000000123"
            elif mode=="duplicate":f=marker()
            else:f["timestamp"]=stamp(-1)
            with self.assertRaises(ProtocolError):self.accept(f)
            self.assertFalse(self.current())
    def test_close_clears(self):
        self.accept(marker());self.w.close();self.assertFalse(self.current())
    def test_negative_cannot_contain_marker(self):
        self.accept(marker());f=neg(reason="READ_FAILED");f["payload"]["poi_hash"]="1"
        with self.assertRaises(ProtocolError):self.accept(f)
    def test_heartbeat_not_freshness(self):
        self.accept(marker());self.at(3);self.w.accept(heartbeat());self.assertFalse(self.current())
    def test_existing_wire_ack_and_legacy_refusal(self):
        import json,socket,threading
        from receiver import serve_connection
        for opt_in in (False,True):
            self.w=Window(ncpd_nearby=opt_in,clock=lambda:0,utc_clock=lambda:BASE)
            left,right=socket.socketpair();right.settimeout(3)
            def serve():
                with left:serve_connection(left,self.w,idle_timeout=3)
            t=threading.Thread(target=serve);t.start()
            try:
                with right,right.makefile("rb") as stream:
                    def exchange(f):
                        right.sendall(json.dumps(f,separators=(",",":")).encode()+b"\n")
                        return json.loads(stream.readline())
                    m=menu(1);m["timestamp"]=stamp(0)
                    self.assertEqual(exchange(m)["status"],"accepted")
                    self.assertEqual(exchange(marker())["status"],"accepted" if opt_in else "rejected")
                    if opt_in:
                        self.assertTrue(self.current())
                        self.assertEqual(exchange(neg(reason="READ_FAILED"))["status"],"accepted")
                        self.assertFalse(self.current())
                    else:self.assertEqual(stream.readline(),b"")
            finally:t.join(4)
            self.assertFalse(t.is_alive())

class IncrementalVersion(unittest.TestCase):
    def window(self, version='2.51'):
        return Window(ncpd_nearby=True, game_version=version, clock=lambda:0, utc_clock=lambda:BASE)

    def gameplay(self, w, version='2.51'):
        f=menu(1); f['timestamp']=stamp(0); f['game_version']=version
        return w.accept(f)

    def witness(self, version='2.51', provenance_version='2.51'):
        f=marker(); f['game_version']=version
        f['provenance']['ncpd_parallel_candidate']['game_version']=provenance_version
        return f

    def test_explicit_251_nearby_and_revocation(self):
        w=self.window(); self.gameplay(w)
        self.assertEqual(w.accept(self.witness())['status'],'accepted')
        self.assertIn(NCPD_KIND,w.summary()['current_fact_types'])
        f=neg(); f['game_version']='2.51'; f['provenance']['ncpd_parallel_candidate']['game_version']='2.51'
        w.accept(f); self.assertNotIn(NCPD_KIND,w.summary()['current_fact_types'])

    def test_default_and_mixed_version_rejected(self):
        w=Window(); f=menu(1); f['game_version']='2.51'
        with self.assertRaises(ProtocolError): w.accept(f)
        w=self.window(); self.gameplay(w)
        with self.assertRaises(ProtocolError): w.accept(self.witness('2.5','2.5'))

    def test_wrong_provenance_and_unknown_version_rejected(self):
        for version in ('2.52','2.x','2.510',2.51):
            with self.assertRaises(ProtocolError): self.window(version)
        w=self.window(); self.gameplay(w)
        with self.assertRaises(ProtocolError): w.accept(self.witness(provenance_version='2.5'))
        w=self.window(); self.gameplay(w)
        f=self.witness(); f['provenance']['game_version_attestation']=True
        with self.assertRaises(ProtocolError): w.accept(f)
if __name__=="__main__":unittest.main()
