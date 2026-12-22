"""Offline configuration and validated frame selection for Telemetry 1.3.0."""
from dataclasses import dataclass
from copy import deepcopy
import json
import time
from types import MappingProxyType
from . import config
from . import receiver

BASE = {
    'position': 'PLAYER_POSITION CURRENT_DISTRICT',
    'combat': 'COMBAT_STATE',
    'life': 'PLAYER_LIFE_STATE',
    'journal': 'ACTIVE_QUEST ACTIVE_OBJECTIVE JOURNAL_UNAVAILABLE',
    'weapon': 'CURRENT_WEAPON',
    'vehicle': 'VEHICLE_STATE',
    'target': 'TARGETED_ENTITY',
    'inventory': 'INVENTORY_SNAPSHOT INVENTORY_DELTA INVENTORY_UNCHANGED INVENTORY_UNAVAILABLE',
    'clock': 'WORLD_TIME',
    'ncpd': 'NCPD_PARALLEL_NATIVE_STATE',
}
NATIVE = {
    'scanner': 'SCANNED_TARGET SCANNER_STATE SCANNED_TYPE',
    'quickhacks': 'QUICKHACK_OPTIONS QUICKHACK_SELECTED QUICKHACK_REQUEST',
    'devices': 'DEVICE_COMPLETION DEVICE_READBACK',
    'dialogue': 'DIALOGUE_ATTEMPT DIALOGUE_HUBS DIALOGUE_SELECTED_INDEX',
    'interactions': 'INTERACTION_CONTEXT INTERACTION_WITNESS',
    'journal_events': 'JOURNAL_WITNESS JOURNAL_VISIT TRACKED_ROOT_STATE ROOT_JOURNAL_READBACK',
    'map': 'SELECTED_MAPPIN MANUAL_MAPPIN',
    'shards': 'SHARD_STATE SHARD_POPUP',
    'relic': 'RELIC_DEVICE_WITNESS RELIC_PROGRESS',
    'tarot': 'TAROT_WITNESS TAROT_COLLECTION',
    'life_events': 'PLAYER_DEATH PLAYER_RESURRECT',
    'effects': 'STATUS_EFFECT_WITNESS STATUS_EFFECTS',
    'travel': 'FAST_TRAVEL_REQUEST FAST_TRAVEL_LOAD',
    'braindance': 'BRAINDANCE_ACTIVE BRAINDANCE_LAYER BRAINDANCE_DIRECTION BRAINDANCE_SPEED '
                  'BRAINDANCE_FPP BRAINDANCE_END BRAINDANCE_PROGRESS_RAW BRAINDANCE_TIME_RAW BRAINDANCE_CLUES',
    'equipment': 'EQUIPMENT_AREA EQUIPMENT_ITEM',
    'police': 'POLICE_PHASE',
    'proximity': 'PROXIMITY',
    'progression': 'PROGRESSION',
    'vehicle_native': 'VEHICLE_NATIVE',
    'records': 'STATIC_RECORD_REFERENCES',
    'stash': 'STASH_SNAPSHOT STASH_SNAPSHOT_CHUNK',
}
BARRIERS = frozenset('MENU_STATE SESSION SOURCE_GAP PLAYER_DEATH PLAYER_RESURRECT PLAYER_LIFE_STATE FAST_TRAVEL_LOAD JOURNAL_UNAVAILABLE'.split())
GROUPS = MappingProxyType({k:frozenset(v.split()) for k,v in (BASE|NATIVE).items()})
DEFAULT = frozenset(BASE)-{'clock','ncpd'}
AUX = {'clock':'world_time_0_1','ncpd':'ncpd_poi_nearby_0_2','inventory_ack':'inventory_current_0_1'}
CAPS = frozenset(AUX)|{'native','base','game','protocol'}
VERSION = ('none','0.1','0.2','0.3','0.4')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def capabilities(c):
    return {'protocol':'0.03','game':c['game_version'],'base':bool(c.get(config.ON)),
            'native':VERSION[sum(bool(c.get(k)) for k in config.CHAIN)],
            **{k:bool(c.get(field)) for k,field in AUX.items()}}


def check_peer(actual, peer):
    """Match an exact session profile, never probe an existing connection."""
    require(type(peer) is dict and set(peer)==CAPS,'incomplete peer declaration')
    for k,v in actual.items():
        require(type(peer[k]) is type(v) and peer[k]==v,'peer mismatch: '+k)


@dataclass(frozen=True)
class Plan:
    _raw: bytes
    families: frozenset

    @property
    def producer(self):
        return config.parse(self._raw)

    @property
    def profile(self):
        return capabilities(self.producer)

    @property
    def receiver_args(self):
        return config.options(self.producer)

    def manifest(self):
        return {'format':'telemetry.integration/1','profile':self.profile,
                'receiver_args':self.receiver_args,'families':sorted(self.families),
                'diagnostic_log':bool(self.producer.get(config.ON) and
                                      self.producer.get(config.PROFILE)!='baseline'),
                'local_filter':True,'experimental_renewal':bool(self.producer.get(config.RENEW))}

    def session(self, *, clock=time.monotonic, utc_clock=time.time):
        return Session(self,clock,utc_clock)


def prepare(*families, existing=None, port=None, user_id=None, run_id=None,
            inventory_ack=False, peer=None):
    """Build in memory. An existing JSON byte string always takes precedence unchanged."""
    require(all(type(k) is str and k in GROUPS for k in families),'unknown family')
    require(type(inventory_ack) is bool,'inventory_ack must be boolean')
    selected=frozenset(families) or DEFAULT
    if existing is not None:
        require(type(existing) is bytes and port is None and user_id is None and run_id is None,
                'existing requires bytes and forbids identity/port overrides')
        c=config.parse(existing)
    else:
        c=config.plan('base',port=port)
        for k,value in [('user_id',user_id),('run_id',run_id)]:
            if value is not None:
                c[k]=value
        if selected & NATIVE.keys() or 'ncpd' in selected:
            c.update(native_candidate_profile='expanded',context_renewal_0_1=True)
        if selected & NATIVE.keys():
            c.update(native_budget_fence_0_1=True,source_utc_fractional_0_1=True)
            version = peer.get('native') if type(peer) is dict else '0.4'
            require(version in VERSION[1:],'native handoff unavailable')
            level = VERSION.index(version)
            # Only select an older chain when explicitly declared by the consumer.
            # Equipment items and chunked stash need 0.2. Stats require 0.3.
            c.update(dict.fromkeys(config.CHAIN[:level],True))
        for k,field in AUX.items():
            c[field]=inventory_ack if k=='inventory_ack' else k in selected
        config.validate(c)
    actual=capabilities(c)
    if peer is not None:
        check_peer(actual,peer)
    if families or inventory_ack:
        require(actual['base'],'disabled configuration')
    require(not inventory_ack or ('inventory' in selected and actual['inventory_ack']),'inventory ACK unavailable')
    for k in ('clock','ncpd'):
        require(k not in selected or actual[k],k+' unavailable')
    if selected & NATIVE.keys():
        require(actual['native']!='none','no native handoff')
        require(actual['native']!='0.1' or not selected & {'equipment','stash','journal_events','vehicle_native'},
                'selected family requires 0.2 or newer')
        if 'progression' in selected:
            require(actual['native'] in ('0.3','0.4'),'no progression stats')
    return Plan(existing if existing is not None else json.dumps(c,sort_keys=True).encode(),selected)


class Session:
    """One validated connection. Return (original ACK, optional review event)."""
    def __init__(self,plan,clock,utc_clock):
        c=plan.producer
        require(c.get(config.ON),'disabled configuration')
        self.ids=(c['user_id'],c['run_id'])
        self.native=plan.profile['native']
        self.kinds=BARRIERS.union(*(GROUPS[k] for k in plan.families))
        self.window=receiver.Window(game_version=c['game_version'],clock=clock,utc_clock=utc_clock,
            inventory_current=c.get('inventory_current_0_1',False),ncpd_nearby=c.get('ncpd_poi_nearby_0_2',False),
            **dict(zip(('native_handoff','native_witness','native_witness_0_3','native_witness_0_4'),
                       [c.get(k,False) for k in config.CHAIN])))

    def close(self):
        self.window.close()

    def expire(self):
        self.window.expire()

    def accept(self,frame):
        try:
            if isinstance(frame,dict) and 'control_type' not in frame:
                require((frame.get('user_id'),frame.get('run_id'))==self.ids,'unexpected identity')
            ack=self.window.accept(frame)
            kind=frame.get('observation_type')
            if kind==receiver.NATIVE_KIND:
                payload=frame['payload']
                require(payload['contract_version']==self.native,'unexpected native version')
                kind=payload['row']['kind']
            return ack,deepcopy(frame) if kind in self.kinds else None
        except Exception:
            self.close()
            raise


class TransportWindow:
    """Adapter for receiver.serve_connection. Handler must never block."""
    def __init__(self, session, on_event):
        self.session = session
        self.on_event = on_event

    def accept(self, frame):
        ack, event = self.session.accept(frame)
        if event is not None:
            self.on_event(event)
        return ack

    def expire(self):
        self.session.expire()

    def close(self):
        self.session.close()


from collections import deque
from threading import Lock


class BufferedWindow:
    """Optional one-reader, one-consumer adapter. Queue entries are immutable JSON bytes."""
    def __init__(self, session, *, max_events=128, max_bytes=1048576,
                 max_age=1.0, clock=time.monotonic):
        require(type(max_events) is int and 1<=max_events<=4096,'invalid event cap')
        require(type(max_bytes) is int and 1<=max_bytes<=16777216,'invalid byte cap')
        require(type(max_age) in (int,float) and 0<max_age<=15,'invalid backlog age')
        self._session=session
        self._clock=clock
        self._lock=Lock()
        self._queue=deque()
        self._size=0
        self._limits=(max_events,max_bytes,max_age)
        self._last=None
        self._reason=None

    def _stop(self, reason):
        if self._reason is None:
            self._reason=reason
            self._queue.clear()
            self._size=0
            self._session.close()

    def _check(self):
        require(self._reason is None,'retired window')
        now=self._clock()
        if not (0<=now<float('inf')) or (self._last is not None and now<self._last):
            self._stop('clock')
            raise ValueError('invalid queue clock')
        self._last=now
        if self._queue and now-self._queue[0][0]>=self._limits[2]:
            self._stop('age')
            raise ValueError('consumer backlog expired')
        return now

    def accept(self,frame):
        with self._lock:
            try:
                now=self._check()
                ack,event=self._session.accept(frame)
                if event is not None:
                    if len(self._queue)>=self._limits[0]:
                        self._stop('count')
                        raise ValueError('consumer event limit')
                    raw=json.dumps(event,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
                    if self._size+len(raw)>self._limits[1]:
                        self._stop('bytes')
                        raise ValueError('consumer byte limit')
                    self._queue.append((now,raw))
                    self._size+=len(raw)
                return ack
            except Exception:
                self._stop('invalid')
                raise

    def poll(self):
        """Return one immutable encoded event or None. Parse outside the lock."""
        with self._lock:
            self._check()
            if not self._queue:return None
            _,raw=self._queue.popleft()
            self._size-=len(raw)
            return raw

    def expire(self):
        with self._lock:
            self._check()
            self._session.expire()

    def status(self):
        with self._lock:
            return len(self._queue),self._size,self._reason

    def close(self):
        with self._lock:
            self._stop('closed')
