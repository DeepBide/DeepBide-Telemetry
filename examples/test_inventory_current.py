"""Standalone adversarial tests for the opt-in acknowledged inventory chain."""
from datetime import datetime, timezone
import unittest
from receiver import Window, ProtocolError
from test_receiver import obs, menu, inv, change, heartbeat, TIME

BASE=datetime.fromisoformat(TIME.replace("Z","+00:00")).timestamp()

def stamp(seconds):
    return datetime.fromtimestamp(BASE+seconds,timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")

def tagged(f,generation,sequence,revision,previous=None,root=None,state=None):
    m={"version":"0.1","generation":generation,"sequence":sequence,"revision":revision}
    for k,v in (("previous_id",previous),("root_id",root),("state_id",state)):
        if v is not None:m[k]=v
    f["provenance"]["inventory_current_contract"]=m
    return f

def snapshot(n,q,generation=1,sequence=1,previous=None,at=0,excluded=0):
    f=inv(n,q,excluded);f["timestamp"]=stamp(at)
    return tagged(f,generation,sequence,1,previous,f["message_id"],f["message_id"])

def unchanged(n,prior,at=10,count=3):
    m=prior["provenance"]["inventory_current_contract"]
    f=obs("INVENTORY_UNCHANGED",{"scope":"player_transaction_inventory","entry_count":count},n)
    f["timestamp"]=stamp(at)
    return tagged(f,m["generation"],m["sequence"]+1,m["revision"],prior["message_id"],m["root_id"],m["state_id"])

def changed(n,prior,before=1,after=0,at=12,occurrences=1):
    m=prior["provenance"]["inventory_current_contract"]
    f=change(n,before,after,occurrences);f["timestamp"]=stamp(at)
    return tagged(f,m["generation"],m["sequence"]+1,m["revision"]+1,prior["message_id"],m["root_id"],f["message_id"])

def unavailable(n,prior=None,at=2,reason="READ_FAILED"):
    m=prior["provenance"]["inventory_current_contract"] if prior else {"generation":1,"sequence":0}
    f=obs("INVENTORY_UNAVAILABLE",{"scope":"player_transaction_inventory","reason":reason},n)
    f["timestamp"]=stamp(at)
    return tagged(f,m["generation"],m["sequence"]+1,0,prior["message_id"] if prior else None)

class InventoryCurrent(unittest.TestCase):
    def setUp(self):
        self.now=self.wall=0
        self.w=Window(inventory_current=True,clock=lambda:self.now,utc_clock=lambda:BASE+self.wall)
        self.w.accept(menu(1))
    def advance(self,n):
        self.now=self.wall=n
    def accept(self,f):
        a=self.w.accept(f);m=f["provenance"]["inventory_current_contract"]
        self.assertEqual(a,{"status":"accepted","message_id":f["message_id"],"inventory_current_ack":{k:m[k] for k in ("version","generation","sequence","revision")}})
    def test_long_unchanged_chain_constant_object(self):
        p=snapshot(2,[1,1,2]);self.accept(p);identity=self.w.inventory
        for i in range(1,13):
            self.advance(i*10);p=unchanged(i+2,p,at=i*10);self.accept(p)
            self.assertIs(self.w.inventory,identity)
            self.assertEqual(self.w.summary()["inventory_entries"],3)
        self.assertEqual(self.w.inventory_meta["revision"],1)
    def test_delta_then_witness_and_duplicate_multiplicity(self):
        p=snapshot(2,[1,1,2]);self.accept(p);self.advance(10)
        q=changed(3,p,occurrences=2,at=10);self.accept(q)
        self.assertEqual(self.w.summary()["inventory_entries"],1)
        self.advance(20);r=unchanged(4,q,at=20,count=1);self.accept(r)
        self.assertEqual(self.w.inventory_meta["revision"],2)
        self.assertEqual(self.w.inventory_meta["state_id"],q["message_id"])
    def test_heartbeat_cannot_resurrect_expired_chain(self):
        p=snapshot(2,[1,1,2]);self.accept(p);self.advance(30)
        self.w.accept(heartbeat());self.assertIsNone(self.w.inventory)
        with self.assertRaises(ProtocolError):self.accept(unchanged(3,p,at=30))
        self.assertTrue(self.w.closed)
    def test_source_age_independent_of_receive_age(self):
        p=snapshot(2,[1,1,2]);self.accept(p);self.wall=30;self.now=1
        self.assertIsNone(self.w.summary()["inventory_entries"])
        with self.assertRaises(ProtocolError):self.accept(unchanged(3,p,at=30))
    def test_expired_source_root_rejected(self):
        self.advance(30)
        with self.assertRaises(ProtocolError):self.accept(snapshot(2,[1]))
    def test_future_and_backwards_source_rejected(self):
        for t in (11,-1):
            self.setUp();p=snapshot(2,[1,1,2]);self.accept(p);self.advance(10)
            with self.assertRaises(ProtocolError):self.accept(unchanged(3,p,at=t))
    def test_negative_and_fresh_root(self):
        p=snapshot(2,[1]);self.accept(p);self.advance(2)
        q=unavailable(3,p);self.accept(q);self.assertIsNone(self.w.inventory)
        self.advance(4);self.accept(snapshot(4,[],2,3,q["message_id"],at=4))
        self.assertEqual(self.w.summary()["inventory_entries"],0)
    def test_initial_negative_and_new_root(self):
        self.advance(2);p=unavailable(2);self.accept(p)
        self.advance(4);self.accept(snapshot(3,[1],2,2,p["message_id"],at=4))
    def test_menu_and_load_revoke_chain(self):
        for loading in (False,True):
            self.setUp();p=snapshot(2,[1]);self.accept(p)
            m=menu(3,loading)
            if not loading:m["payload"].update(is_menu=True,normalized_category="inventory")
            self.w.accept(m);self.assertIsNone(self.w.inventory)
            self.w.accept(menu(4));self.advance(2)
            self.accept(snapshot(5,[2],2,2,p["message_id"],at=2))
    def test_menu_return_cannot_refresh_old_chain(self):
        p=snapshot(2,[1,1,2]);self.accept(p)
        m=menu(3);m["payload"].update(is_menu=True,normalized_category="inventory")
        self.w.accept(m);self.w.accept(menu(4));self.advance(10)
        with self.assertRaises(ProtocolError):self.accept(unchanged(5,p,at=10))
    def test_partial_snapshot_cannot_establish_root(self):
        with self.assertRaises(ProtocolError):self.accept(snapshot(2,[1],excluded=1))
        self.assertIsNone(self.w.inventory)
    def test_wrong_chain_links_and_counts(self):
        for key,val in (("version","0.2"),("generation",2),("sequence",4),("revision",2),("root_id","wrong"),("state_id","wrong"),("previous_id","wrong")):
            self.setUp();p=snapshot(2,[1,1,2]);self.accept(p);self.advance(10)
            f=unchanged(3,p);f["provenance"]["inventory_current_contract"][key]=val
            with self.assertRaises(ProtocolError):self.accept(f)
            self.assertIsNone(self.w.inventory)
        self.setUp();p=snapshot(2,[1]);self.accept(p);self.advance(10)
        with self.assertRaises(ProtocolError):self.accept(unchanged(3,p))
    def test_atomic_invalid_delta(self):
        p=snapshot(2,[1]);self.accept(p);self.advance(12)
        with self.assertRaises(ProtocolError):self.accept(changed(3,p,occurrences=2))
        self.assertIsNone(self.w.inventory)
    def test_opt_in_required_and_no_legacy_downgrade(self):
        old=Window();old.accept(menu(1))
        with self.assertRaises(ProtocolError):old.accept(snapshot(2,[1]))
        p=snapshot(2,[1]);self.accept(p)
        with self.assertRaises(ProtocolError):self.w.accept(inv(3,[2]))
    def test_repeat_or_mixed_epoch_refused(self):
        for mode in ("repeat","epoch","negative_extra"):
            self.setUp();p=snapshot(2,[1,1,2]);self.accept(p);self.advance(10)
            f=unchanged(3,p)
            if mode=="repeat":f=p
            elif mode=="epoch":f["session_id"]="00000000-0000-4000-8000-000000000123"
            else:f=unavailable(3,p);f["payload"]["entries"]=[]
            with self.assertRaises(ProtocolError):self.accept(f)
    def test_wire_ack_and_rejection(self):
        import socket,json,threading
        from receiver import serve_connection
        left,right=socket.socketpair()
        right.settimeout(3)
        self.w=Window(inventory_current=True,clock=lambda:self.now,utc_clock=lambda:BASE+self.wall)
        def serve():
            with left:serve_connection(left,self.w,idle_timeout=3)
        thread=threading.Thread(target=serve)
        thread.start()
        try:
            with right,right.makefile("rb") as stream:
                def exchange(f):
                    right.sendall(json.dumps(f,separators=(",",":")).encode()+b"\n")
                    return json.loads(stream.readline())
                self.assertEqual(exchange(menu(1))["status"],"accepted")
                p=snapshot(2,[1,1,2]);a=exchange(p)
                self.assertEqual(a["inventory_current_ack"]["revision"],1)
                self.assertEqual(self.w.summary()["inventory_entries"],3)
                self.advance(10);q=unchanged(3,p)
                self.assertEqual(exchange(q)["inventory_current_ack"]["sequence"],2)
                self.advance(20);bad=unchanged(4,q,at=20);bad["provenance"]["inventory_current_contract"]["state_id"]=q["message_id"]
                self.assertEqual(exchange(bad)["status"],"rejected")
                self.assertEqual(stream.readline(),b"")
        finally:
            thread.join(4)
        self.assertFalse(thread.is_alive())
        self.assertIsNone(self.w.inventory)
if __name__=="__main__":unittest.main()
