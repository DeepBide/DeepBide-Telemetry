"""Native 0.3: deterministic host/producer cadence and cost regression, no game/socket.

python -B examples/test_c26_cadence.py
python -B examples/test_c26_cadence.py --report > CADENCE_DATA.md
"""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from math import ceil
from pathlib import Path
import json
import sys
import unittest

from lupa.luajit21 import LuaRuntime

MOD = Path(__file__).resolve().parents[1] / "mod" / "DeepBideTelemetry"
SECONDS = 120
WHEEL = {"MANUAL_MAPPIN": (1, 4), "POLICE_PHASE": (2, 6), "PROGRESSION": (3, 8),
         "STATUS_EFFECTS": (4, 6), "RELIC_PROGRESS": (6, 12), "PROXIMITY": (7, 8),
         "TAROT_COLLECTION": (12, 12)}
BASE = ("MENU_STATE", "ACTIVE_OBJECTIVE", "ACTIVE_QUEST", "COMBAT_STATE")
EPOCH = datetime(2026, 12, 13, 2)

# Lua harness: no CET file open, no onInit(), no network. Fake engine objects
# exercise the actual onUpdate -> pollTelemetry -> native.tick / handoff path.
STUBS = r"""
math.randomseed(13)
events={}; hooks={}; i=0; n=0; bad=false; countMap=0
function registerForEvent(name,f) events[name]=f end
function ObserveAfter(c,m,f) hooks[c.."."..m]=f end
function print(...) end
function same(x) return x end
function yes() return true end
function no() return false end
function blank() return {} end
function makeId(v) return {hash=v} end
function position() return {x=n,y=2,z=3} end
function GetSingleton() return {GetSystemRequestsHandler=function() return {IsPreGame=no} end} end
FromVariant=same; TSQ_ALL=blank
gameTargetingSet={Complete=3,Visible=1}; gamemappinsMappinTargetType={World=1}
StatsObjectID={new=same}; gameStatIDType={EntityID=1}
gamedataStatPoolType={Health=0}; gamedataStatType={Level=17,StreetCred=18}
gamedataDevelopmentPointType={}; gamedataProficiencyType={}
gameJournalRequestContext={new=same}; gameJournalRequestStateFilter={new=same}
TDBID={ToStringDEBUG=same}; TweakDBID={new=same}
ItemID={GetCombinedHash=function(id) return id.id end,IsValid=yes}
GameTime={GetSeconds=same}
player={GetEntityID=function() return makeId(101) end, IsAttached=yes,
        GetWorldPosition=position,IsInCombat=function() return n%2==1 end,IsDead=no}
vehicle={GetEntityID=function() return makeId(1000+n) end,
         GetCurrentSpeed=function() return 1+n end,IsPlayerDriver=yes}
target={GetEntityID=function() return makeId(2000+n) end,GetClassName=function() return "Device" end,
        GetRecordID=function() return "Test.Device" end,GetWorldPosition=function() return {x=n+1,y=2,z=3} end,
        IsDevice=yes,IsNPC=no,IsVehicle=no,GetDeviceState=function() return 2 end}
function quest(hash) return {h=hash,GetClassName=function() return "gameJournalQuest" end,
    GetTitle=function() return "Title"..hash end} end
function obj() return {h=3000+n,GetClassName=function() return "gameJournalQuestObjective" end,
    GetDescription=function() return "Objective"..n end,parent={h=4000+n,
    GetClassName=function() return "gameJournalQuestPhase" end,parent=quest(5000+n)}} end
journal={GetTrackedEntry=function() if noJournal then error("injected") end;return obj() end,GetEntryHash=function(_,v) return v.h end,
    GetEntryState=function() return 2 end,GetEntry=function(_,h) return quest(h) end,
    GetParentEntry=function(_,v) return v.parent end, IsEntryVisited=yes,
    GetTarots=function() return {{h=6000+n,GetIndex=function() return 1 end}} end}
relicDevice={GetOwnerID=function() return makeId(10) end,IsUsed=function() return math.floor(n/24)%2==1 end}
district={GetDistrictID=function() return "District.Test"..n end,GetDistrictRecord=function()
    return {GetID=function() return "District.Test"..n end,LocalizedName=function() return "D"..n end,
            ParentDistrict=function() end} end}
systems={PreventionSystem={GetHeatStageAsInt=function() return n%5 end,
    GetStarState=function() return n%5 end,IsChasingPlayer=no,GetCurrentDistrict=function() return district end},
    RelicPerkSystem={registeredPerkDevices={relicDevice}},
    PlayerDevelopmentSystem={GetAttributes=function() return {{attributeName=1,value=4}} end,
    GetDevPoints=function() return 1 end,GetProficiencyLevel=function() return 3 end,
    GetDevelopmentData=function() return {attributesData={{type=1,unlockedPerks={{type=1,currLevel=1}}}}} end}}
marker={IsActive=yes,IsVisible=yes,IsVisited=no,IsQuestMappin=no,
        IsQuestEntityMappin=no,IsQuestNPCMappin=no,GetPhase=function() return 1 end,
        GetVariant=function() return 2 end}
action={GetExecutor=function() return player end,GetObjectActionID=function() return "Test.Action" end,
        GetRequesterID=function() return makeId(2000+n) end,IsCompleted=yes,IsQuickHack=yes}
effect={GetID=function() return "Test.Effect"..n end,
        StatusEffectType=function() return {Type=function() return 1 end} end}
Game={GetPlayer=function() return player end,
 GetAllBlackboardDefs=function() return {UI_System={IsInMenu=1}} end,
 GetBlackboardSystem=function() return {Get=function() return {GetBool=no} end} end,
 GetJournalManager=function() return journal end, GetLocalizedText=same,
 GetStatsSystem=function() return {GetStatValue=function(_,_,id)
   if id==17 then return 1+n%60 end;return n%51 end} end,
 GetStatPoolsSystem=function() return {GetStatPoolValue=function() return 50+n%40 end,
   GetStatPoolMaxPointValue=function() return 100 end} end,
 GetTimeSystem=function() return {GetGameTime=function() return 6000+n end} end,
 GetMountedVehicle=function() if not bad then return vehicle end end,
 GetTargetingSystem=function() return {GetLookAtObject=function() return target end,
   GetTargetParts=function() return {{GetComponent=function() return {GetEntity=function() return target end} end}} end} end,
 GetScriptableSystemsContainer=function() return {Get=function(_,k) return systems[k] end} end,
 GetStatusEffectSystem=function() return {GetAppliedEffects=function()
    return {{GetRecord=function() return effect end}} end} end,
 GetMappinSystem=function() return {GetMappins=function()
   if bad then return {} end
   return {{GetVariant=function() return "GangWatchVariant" end,
   GetDistanceToPlayer=function() return 20+n%40 end,GetPhase=function() return "DiscoveredPhase" end,
   GetJournalPathHash=function() return 318 end,GetJournalQuestPathHash=function() return 0 end}} end,
   GetManuallyTrackedMappinID=function()
    countMap=countMap+1
    if missing then return nil end
    return {value=bad and 0 or 31+n} end,
    GetMappin=function() return marker end} end,
 GetTransactionSystem=function() return {GetItemInSlot=function() return {GetItemID=function() return {id=123+n} end} end,
    GetItemList=function() if noInventory then return false end;return {{GetID=function() return {id=111,tdbid="Items.Test"} end,
        GetItemType=function() return {value="Test"} end,GetQuantity=function() return n+1 end}} end} end,
 FindEntityByID=function() return target end}
-- One occupied slot per real area name; only equipment adapter output is mocked.
gear={area_names=equipment.area_names,identity=function() return {item_id="111",record_id="Items.Test"} end,
 read_area=function(_,area)
   if failGear then error("injected fixture error") end
   return {area=area,status="OBSERVED",source_count=1,complete=true,slots={{index=0,status="OBSERVED",
      occupied=true,identity={item_id="111",record_id="Items.Test"}}}} end,
 read_equipped_item=function() return {status="OBSERVED",identity_consistent=true,item_type=1,
    parts={status="OBSERVED",complete=true,rows={},source_count=0}} end}
-- One scripted pass, not an observed event rate. Some branch witnesses are
-- explicit negatives. Source of truth is the Lua row, not the mock label.
function oneEvent(j)
  local function fire(name,...) return assert(hooks[name])(...) end
  local h={
    {"gameuiScannerGameController.OnScannedObjectChanged",{},makeId(2000+n)},
    {"gameuiScannerGameController.OnStateChanged",{},1},
    {"scannerDetailsGameController.OnScannedObjectTypeChanged",{},1},
    {"QuickhacksListGameController.OnQuickhackStarted",{},{lookAtObject=target,commands={{action=action,cost=1,isLocked=false,type=1}}}},
    {"QuickhacksListGameController.OnItemSelected",{},1},
    {"QuickhacksListGameController.ApplyQuickhackSelection",{selectedData={action=action,actionOwner=makeId(2000+n)}}},
    {"ScriptableDeviceAction.CompleteAction",action},
    {"PreventionSystem.OnPlayerChoice",{},{visualizerType=1,choiceIdx=1,isSuccess=true}},
    {"InteractionUIBase.OnInteractionData",{AreInteractionsOpen=true,AreDialogsOpen=false,IsLootingOpen=false}},
    {"InteractionUIBase.OnDialogsData",{},{choiceHubs={{id=1,choices={{type={properties=1}}}}}}},
    {"InteractionUIBase.OnDialogsSelectIndex",{},1},
    {"BraindanceGameController.OnProgressUpdated",{},1.2},
    {"BraindanceGameController.OnSectionTimeUpdated",{},2.3},
    {"BraindanceGameController.OnClueDataUpdated",{clueArray={{state=1}}}},
    {"ShardCollectedInventoryCallback.OpenShardPopup",{},quest(1),{},false},
    {"gameuiPopupsManager.OnShardRead",{},{entry=quest(1),itemID={}}},
    {"gameJournalManager.SetEntryVisited",journal,quest(1),true},
    {"gameJournalManager.ChangeEntryStateByHash",journal,1,2},
    {"gameuiWorldMapMenuGameController.OnSelectedMappinChanged",{}},
    {"InteractiveDevice.OnInteractionUsed",target,{actionType=1}},
    {"ScriptedPuppet.OnInteraction",target,{actionType=1}},
    {"gameLootContainerBase.OnInteraction",target,{actionType=1}},
    {"PlayerPuppet.OnInteraction",player,{actionType=1}},
    {"ShardCaseContainer.OnShardCaseAnimationEnded",{GetEntityID=target.GetEntityID,itemTDBID="Items.Test",IsShardRead=yes}},
    {"RelicPerkSystem.OnSetPerkDeviceAsUsedRequest",systems.RelicPerkSystem,{ownerID=makeId(10)}},
    {"TarotMainGameController.OnJournalReady",{},1,{}, {},1},
    {"PlayerPuppet.OnDeath",player},{"PlayerPuppet.OnResurrected",player},
    {"PlayerPuppet.OnStatusEffectApplied",player,{staticData=effect,stackCount=1}},
    {"PlayerPuppet.OnStatusEffectRemoved",player,{staticData=effect,stackCount=1}},
    {"FastTravelSystem.OnPerformFastTravelRequest",{},{player=player,pointData={GetPointRecord=function() return "Travel.Test" end}}},
    {"FastTravelSystem.OnLoadingScreenFinished",{},true},
    {"BraindanceGameController.OnIsFPPUpdated",{},true},
    {"BraindanceGameController.OnUnInitialize",{}},
    {"BraindanceGameController.OnIsActiveUpdated",{},true},
    {"BraindanceGameController.OnVisionModeUpdated",{},1},
    {"BraindanceGameController.OnPlaybackDirectionUpdated",{},1},
    {"BraindanceGameController.OnPlaybackSpeedUpdated",{},1}}
  if h[j] then fire(unpack(h[j])) end
end
"""

HOST = r"""
config={schema_version="0.03",game_id="cyberpunk-2077",game_version="2.51",
 user_id="12345678-0000-4000-8000-000000000001",run_id="12345678-0000-4000-8000-000000000002",
 native_product_handoff_0_1=true,native_product_witness_0_2=extended,native_product_witness_0_3=modern,
 native_product_witness_0_4=residual,
 native_candidate_25=true,native_candidate_profile="expanded",native_budget_fence_0_1=true,
 poll_interval_seconds=0.5,source_utc_fractional_0_1=true,context_renewal_0_1=true,
 inventory_current_0_1=true,ncpd_poi_nearby_0_2=true,world_time_0_1=true,
 target_live_contract_0_1=true,target_renewal_seconds=2,journal_verification_0_1=true}
sessionId="12345678-0000-4000-8000-000000000003"
initialized=true;connected=true;gameSessionReady=true
journalLifecycleState="READY";journalGeneration=1
sourceTimestampUtc=function() return TS end
timestampUtc=function() return TS:sub(1,19).."Z" end
json={encode=function(v) if v.message_id then latest=v end;return encode(v) end,
      decode=function() return {status="accepted",message_id=latest.message_id,
       inventory_current_ack=latest.provenance.inventory_current_contract} end}
socket={IsConnected=yes, SendCommand=function(_,body,kind)
    capture(body);if kind==3 then receiveResponse("synthetic") end;return true end}
package.loaded["native_candidate_25"]=candidate
package.loaded["native_equipment_25"]=gear
initializeNativeCandidate25()
r=assert(nativeCandidate25)
r:set_stash_reader(function()
 local entries={}
 for j=1,stashCount do entries[j]={item_id=tostring(j),quantity=n+1,record_id="Items.Stash"} end
 return {entries=entries,excluded_entry_count=0,source_entry_count=stashCount,truncated=false}
end,compareInventoryStates)
worldClock=clockMod.new(function(payload,observedAt)
 return sendObservation("WORLD_TIME",payload,
 "Game.GetTimeSystem:GetGameTime;GameTime.GetSeconds/Hours/Minutes/Days;optional Game.GetPlaythroughTime/EngineTime.ToFloat",
 false,nil,observedAt) end,nil,sourceTimestampUtc)
function advance(dt,ts,change,ev,burst)
 TS=ts;i=i+1;n=change and i or 0
 events.onUpdate(dt)
 if ev and i<=38 then oneEvent(i) end
 for j=1,burst do hooks["QuickhacksListGameController.OnItemSelected"]({},j) end
 assert(connected,"fixture transport rejected")
end
"""


def plain(v):
    if not hasattr(v, "items"):
        return v
    children = dict(v.items())
    if children and set(children) == set(range(1, len(children)+1)):
        return [plain(children[i]) for i in range(1, len(children)+1)]
    return {k: plain(x) for k, x in children.items()}


def compact(v):
    return json.dumps(plain(v), ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


class Probe:
    def __init__(self, version=3, stash=49):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.t = 0
        self.frames = []
        self.g = g = self.lua.globals()
        g.extended = version >= 2
        g.modern = version >= 3
        g.residual = version == 4
        g.stashCount = stash
        g.encode = compact
        g.capture = self.capture
        for key, file in (("candidate","native_candidate_25.lua"), ("equipment","native_equipment_25.lua"),
                          ("clockMod","world_time.lua")):
            g[key] = self.lua.execute((MOD/file).read_text(encoding="utf-8"))
        self.lua.execute(STUBS)
        self.lua.execute((MOD/"init.lua").read_text(encoding="utf-8") + "\n" + HOST)

    def capture(self, text):
        envelope = json.loads(text)
        payload = envelope.get("payload", {})
        row = payload.get("row", {})
        kind = row.get("kind") or envelope.get("observation_type") or envelope["control_type"]
        self.frames.append((self.t, kind, len(text.encode("utf-8"))+1, envelope))

    def step(self, dt=0.5, change=False, events=False, burst=0):
        self.t += round(dt * 1000)
        stamp = (EPOCH + timedelta(milliseconds=self.t)).isoformat(timespec="milliseconds")+"Z"
        self.g.advance(dt, stamp, change, events, burst)

    def run(self, seconds=SECONDS, **kwargs):
        for _ in range(seconds * 2):
            self.step(**kwargs)
        return self

    def times(self, family):
        return [t for t, k, _, _ in self.frames if k == family]

    def rows(self, family):
        return [e["payload"]["row"] for _, k, _, e in self.frames if k == family]

    def payloads(self, family):
        return [e["payload"] for _, k, _, e in self.frames if k == family]


def stress():
    p = Probe()
    p.step()
    p.step(burst=40)
    p.run(3)
    p.g.bad = p.g.noInventory = p.g.noJournal = True
    p.run(4)
    p.g.missing = True
    p.run(4)
    p.g.bad = p.g.missing = p.g.noInventory = p.g.noJournal = False
    return p.run(12)


def pct(values, q=0.99):
    return sorted(values)[ceil(len(values)*q)-1] if values else 0


def report():
    trials = [Probe(2).run(), Probe().run(), Probe().run(change=True, events=True), stress()]
    print("# Native 0.3: medidas de cadencia sintética\n")
    print("LuaJIT 2.1, dt=500 ms, ACK síncrono simulado. Ver CADENCE.md para hipótesis, "
          "campos, límites, cambios y negativos. UTF-8 compacto + LF por trama. "
          "Sin FPS, tráfico real ni TTL semántico inferido.\n")
    print("| Escenario | segundos | tramas | tramas/s | B/s | B/trama p99/máx | tramas/tick p99/máx | B/tick p99/máx | nativas/s media, pico* |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for title, p in zip(("0.2 estable", "0.3 estable", "0.3 cambio + hooks", "0.3 presión + negativos"), trials):
        seconds = p.t/1000
        sizes = [size for _,_,size,_ in p.frames]
        per_tick = Counter(t for t,*_ in p.frames)
        byte_tick = Counter()
        budget = Counter()
        for t, k, size, e in p.frames:
            byte_tick[t] += size
            row = e.get("payload",{}).get("row")
            if row:
                budget[row["elapsed_ms"]//1000] += 1
        print(f"|{title}|{seconds:g}|{len(sizes)}|{len(sizes)/seconds:.3f}|{sum(sizes)/seconds:.1f}|"
              f"{pct(sizes)}/{max(sizes)}|{pct(per_tick.values())}/{max(per_tick.values())}|"
              f"{pct(byte_tick.values())}/{max(byte_tick.values())}|{sum(budget.values())/seconds:.3f}, {max(budget.values())}|")
    print("\n*Pico nativo en ventana del productor floor(elapsed), no ventana móvil. "
          "Las otras tramas no consumen ese cupo. Percentiles nearest-rank. "
          "E=estable, C=cambio, P=presión. Por familia, separación p99/máx entre envíos "
          "en **ms**, no latencia del motor. Por área/ítem y chunk se detalla aparte. "
          "Sin dos filas: n/d. Los eventos no tienen periodo garantizado.\n")
    print("| familia | E filas/s | E B/s | E intervalo | C filas/s | C B/s | C intervalo | P filas/s | P B/s | B/trama p99/máx E+C+P |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for family in sorted({k for p in trials[1:] for _,k,_,_ in p.frames}):
        fields, sizes = [], []
        for p in trials[1:]:
            times = p.times(family)
            local = [b for _,k,b,_ in p.frames if k==family]
            sizes.extend(local)
            gaps = [b-a for a,b in zip(times,times[1:])]
            fields += [f"{len(local)*1000/p.t:.4f}", f"{sum(local)*1000/p.t:.1f}"]
            if p is not trials[-1]:
                fields.append(f"{pct(gaps)}/{max(gaps)}" if gaps else "n/d")
        print("|" + "|".join([family,*fields,f"{pct(sizes)}/{max(sizes)}"]) + "|")
    p = trials[-1]
    print("\n**Presión y negativos.** Primer aviso de pérdida:",
          [(r["elapsed_ms"],r["reason"],r["data"]) for r in p.rows("SOURCE_GAP")],
          "Marcador:", [(r["elapsed_ms"],r["availability"]) for r in p.rows("MANUAL_MAPPIN")], ".")
    print("\n**Desglose de campos de las filas nativas.** El coste se imputa una sola vez "
          "a la fila padre, incluidos sus subcampos. Listas y valores comparten su lectura "
          "salvo las excepciones de CADENCE.md. Las claves son permitidas, no garantizadas.\n")
    from expanded_contract import DATA_KEYS
    for family, keys in sorted(DATA_KEYS.items()):
        print(f"- {family}: {', '.join(sorted(keys))}.")
    print("\n**Sidecars 0.3 (ya incluidos en el coste).** Tamaño incremental: clave, "
          "valor y coma. Ninguna fila adicional.\n")
    for p,label in zip(trials[1:3], ("E","C")):
        for family in ("PROGRESSION","PROXIMITY","TRACKED_ROOT_STATE"):
            key = "progression_stats" if family=="PROGRESSION" else "legacy_witness"
            extra = [len(compact({key:d[key]}).encode())-1 for d in p.payloads(family) if key in d]
            print(f"- {label} {family}: {len(extra)} adjuntos, {sum(extra)*1000/p.t:.1f} B/s, "
                  f"{pct(extra)}/{max(extra,default=0)} B p99/máx.")


class CadenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stable = Probe().run()
        cls.changed = Probe().run(change=True, events=True)
        cls.pressure = stress()

    def test_exact_inherited_marker_probe_and_no_new_sidecar(self):
        for v in (1, 2):
            p = Probe(v).run(46)
            self.assertEqual(p.times("MANUAL_MAPPIN"), [3000, 17000, 31000, 45000])
            self.assertTrue(all(d["contract_version"] == f"0.{v}" and
                                "legacy_witness" not in d and "progression_stats" not in d
                                for _,_,_,e in p.frames if "row" in (d := e.get("payload",{}))))

    def test_five_full_wheels_stable_and_changed(self):
        for key,(start,period) in WHEEL.items():
            stable_period = period * (2 if key in {"PROGRESSION","TAROT_COLLECTION","RELIC_PROGRESS"} else 1)
            for p,interval in ((self.stable,stable_period),(self.changed,period)):
                self.assertEqual(p.times(key), list(range(start*1000, SECONDS*1000+1, interval*1000)), key)
                for d in p.payloads(key):
                    self.assertEqual(d["source_time_basis"],"PRE_READ_LOWER_BOUND",key)
                    self.assertEqual(d["source_sample_utc"],d["emitted_utc"])
        self.assertEqual(self.stable.g.countMap,30)
        self.assertEqual(self.changed.g.countMap,30)
        self.assertEqual(sum(len(self.changed.rows(k)) for k in WHEEL),SECONDS)
        self.assertEqual(self.changed.rows("SOURCE_GAP"),[])

    def test_identity_readback_and_sidecars(self):
        for p in (self.stable,self.changed):
            for family,expected in (("PROXIMITY","VISIBLE_TARGET_SET"),("TRACKED_ROOT_STATE","TRACKED_JOURNAL_ENTRY_STATE")):
                for d in p.payloads(family):
                    self.assertEqual(d["legacy_witness"]["kind"],expected)
                    self.assertEqual(d["legacy_witness"]["status"],"OBSERVED")
            for family in ("EQUIPMENT_ITEM","EQUIPMENT_AREA"):
                by_id = defaultdict(list)
                for row in p.rows(family):
                    by_id[row["data"]["area"]].append(row["elapsed_ms"])
                self.assertEqual(len(by_id),20)
                for ts in by_id.values():
                    self.assertEqual([b-a for a,b in zip(ts,ts[1:])],[40000,40000])
            self.assertEqual(p.times("STASH_SNAPSHOT"),[5000,36000,67000,98000])
            chunks = p.payloads("STASH_SNAPSHOT_CHUNK")
            self.assertEqual(len(chunks),8)
            for j,chunk in enumerate(chunks):
                header = p.payloads("STASH_SNAPSHOT")[j//2]
                self.assertEqual(chunk["source_sample_utc"],header["source_sample_utc"])
                self.assertLess(chunk["source_sample_utc"],chunk["emitted_utc"])
                self.assertEqual(chunk["row"]["data"]["final"],j%2==1)
        # No change in perks/attributes: stats changes alone bypass dedup.
        self.assertEqual(len({compact(d["row"]["data"]) for d in self.changed.payloads("PROGRESSION")}),1)
        self.assertGreater(len({compact(d["progression_stats"]) for d in self.changed.payloads("PROGRESSION")}),1)

    def test_real_base_and_dynamic_signals(self):
        ticks = list(range(500,SECONDS*1000+1,500))
        for k in BASE:
            self.assertEqual(self.stable.times(k),ticks,k)
            self.assertEqual(self.changed.times(k),ticks,k)
        for k in ("VEHICLE_NATIVE","TARGETED_ENTITY","TRACKED_ROOT_STATE"):
            self.assertEqual(self.changed.times(k),ticks,k)
            ts = self.stable.times(k)
            self.assertEqual(max(b-a for a,b in zip(ts,ts[1:])),2000,k)
        self.assertEqual(self.stable.times("INVENTORY_UNCHANGED"),list(range(10500,120001,10000)))
        self.assertEqual(self.changed.times("INVENTORY_DELTA"),list(range(2500,120001,2000)))
        self.assertEqual(self.stable.times("NCPD_PARALLEL_NATIVE_STATE"),list(range(500,120001,4000)))
        self.assertEqual(self.stable.times("heartbeat"),list(range(2000,120001,2000)))

    def test_pressure_barrier_base_rejoins_and_fresh_reads_only(self):
        p = self.pressure
        gaps = p.rows("SOURCE_GAP")
        self.assertEqual([(r["elapsed_ms"],r["reason"]) for r in gaps],[(2000,"EVENTS_DROPPED")])
        self.assertGreater(gaps[0]["data"]["count"],0)
        self.assertTrue(all(t==1000 for t in p.times("QUICKHACK_SELECTED")))
        self.assertLess(len(p.times("QUICKHACK_SELECTED")),40)
        native = [e["payload"]["row"] for _,_,_,e in p.frames if "row" in e.get("payload",{})]
        self.assertEqual(max(Counter(r["elapsed_ms"]//1000 for r in native).values()),24)
        self.assertEqual([r["sequence"] for r in native],list(range(1,len(native)+1)))
        self.assertEqual({r["generation"] for r in native},{1})
        marker = [(r["elapsed_ms"],r["availability"]) for r in p.rows("MANUAL_MAPPIN")]
        self.assertEqual(marker[:4],[(1000,"OBSERVED"),(5500,"ABSENT"),(9500,"UNAVAILABLE"),(13500,"OBSERVED")])
        self.assertEqual(p.times("VEHICLE_NATIVE")[:2],[500,2000])  # reset dedup, not a replay
        self.assertEqual(p.times("INVENTORY_UNAVAILABLE"),[4500])
        self.assertEqual(p.times("JOURNAL_UNAVAILABLE"),[4500])
        def fence(t,k):
            return next(e["provenance"].get("native_budget_fence") for at,f,_,e in p.frames if at==t and k==f)
        self.assertIsNone(fence(2000,"MENU_STATE"))
        for k in BASE:
            self.assertEqual(fence(2500,k),{"version":"0.1","generation":1,
                             "barrier_sequence":gaps[0]["sequence"],"poll_sequence":5})

    def test_all_native_keys_and_unqualified_events(self):
        from expanded_contract import DATA_KEYS, validate_candidate
        seen = set()
        for p in (self.stable,self.changed,self.pressure):
            for t,k,_,e in p.frames:
                if "row" not in e.get("payload",{}):
                    continue
                d=e["payload"]
                seen.add(k)
                validate_candidate(d["row"])
                if d["source_time_basis"]=="CALLBACK_AFTER_EVENT_UPPER_BOUND":
                    self.assertNotIn("source_sample_utc",d)
                    self.assertEqual(d["callback_observed_utc"],d["emitted_utc"])
        self.assertEqual(seen,set(DATA_KEYS))
        self.assertEqual(self.changed.payloads("SCANNER_STATE")[0]["source_time_basis"],"CALLBACK_AFTER_EVENT_UPPER_BOUND")
        self.assertEqual(self.changed.rows("DEVICE_READBACK")[0]["reason"],"IDENTITY_MISMATCH")

    def test_repeated_loss_and_no_spurious_replay(self):
        p=Probe()
        p.step()
        p.step(burst=40)
        p.step()
        p.step(burst=40)
        p.run(3)
        self.assertEqual(p.times("SOURCE_GAP"),[2000,3000])
        self.assertTrue(all(t in (1000,2000) for t in p.times("QUICKHACK_SELECTED")))
        self.assertEqual(p.rows("SESSION")[0]["generation"],1)
        self.assertEqual(len(p.rows("SESSION")),1)

    def test_slow_tick_no_catchup_utc_independent(self):
        p=Probe().run(1)
        # One delayed host update cannot trigger a catch-up burst, even if UTC jumps.
        p.step(10)
        self.assertEqual(p.g.countMap,1)
        p.g.advance(0.5,"2026-12-13T04:30:00.000Z",False,False,0)
        self.assertEqual(p.g.countMap,1)
        p.g.advance(0.5,"2026-12-13T01:00:00.000Z",False,False,0)
        self.assertEqual(p.g.countMap,1)
        p.step(61)
        self.assertFalse(p.g.r.active)
        self.assertEqual(p.rows("SESSION")[-1]["data"]["reason"],"CLOCK_GAP")

    def test_equipment_failure_has_separate_03_scope(self):
        p=Probe()
        p.g.failGear=True
        p.run(2)
        self.assertEqual([(r["reason"],r["data"]) for r in p.rows("SOURCE_GAP")],[("POLL_READ_ERROR",{"step":8})])
        self.assertEqual(p.times("MANUAL_MAPPIN"),[1000])

    def test_stash_maximum_4096_bounded(self):
        p=Probe(stash=4096).run(79)
        self.assertEqual(p.times("STASH_SNAPSHOT"),[5000,78000])
        chunks=[d for d in p.payloads("STASH_SNAPSHOT_CHUNK") if d["row"]["data"]["snapshot_id"]==1]
        self.assertEqual(len(chunks),86)
        self.assertEqual(sum(len(c["row"]["data"]["rows"]) for c in chunks),4096)
        self.assertEqual({d["source_sample_utc"] for d in chunks},{p.payloads("STASH_SNAPSHOT")[0]["source_sample_utc"]})
        self.assertTrue(chunks[-1]["row"]["data"]["final"])
        self.assertEqual(p.times("SOURCE_GAP"),[])


if __name__=="__main__":
    if "--report" in sys.argv:
        report()
    else:
        unittest.main()
