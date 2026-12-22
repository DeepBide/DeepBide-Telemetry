# DeepBide-Telemetry wire guide

Version 2.0.0 for Cyberpunk 2077 2.51. The game producer
does not depend on a particular consumer, assistant, database or HUD. No game
version, dependency binary or producer identity is authenticated by this
protocol alone. The example is for a local developer, not an approved deployment.

## TCP stream (schema 0.03)

Listen on IPv4 loopback only. The default port is 20770 and the producer's
configuration can select another local port. Use UTF-8 JSON objects separated
by LF, optionally preceded by CR. Handle split/coalesced TCP reads. RedSocket
provides framing on the producer side; do not append CR/LF inside SendCommand.
Bound a frame to at most 1 MiB. No TLS, authentication, encryption, remote
control, or commands into the game are supplied. Restrict access to the host;
any local process may imitate an endpoint. Treat input and output as untrusted.
Do not log raw frames, UUIDs, item/entity identifiers or game text by default.

Each observation has these fields:

- schema_version: "0.03"; game_id: "cyberpunk-2077"; game_version: "2.51" (legacy default "2.5")
- message_id, session_id, user_id, run_id: canonical lowercase UUID strings.
  A message ID identifies the offered frame; session_id identifies a TCP epoch.
  User/run IDs are local correlation labels, not accounts or credentials.
- source: "chumpilot.cet"; historical wire literal, not a dependency.
- observation_type: one of the types below; timestamp: UTC YYYY-MM-DDTHH:MM:SSZ, or optional canonical
  YYYY-MM-DDTHH:MM:SS.sssZ.
- payload: a JSON object; provenance: object with sensor "cyberpunk_runtime",
  adapter "chumpilot_cet", method describing the native read. Optional
  journal_reference_contract or live_contract carry sample sequencing.
- confidence: producer's confidence value, not proof of receiver identity,
  causality, or independently verified native state.

Reply once per accepted observation with
`{"status":"accepted","message_id":"<the exact received UUID>"}` followed by LF.
An ACK means the receiving application processed/accepted the offered frame
according to its stated scope. Never issue it for a frame you rejected. For
malformed or unacceptable input, send
`{"status":"rejected","error":"invalid_frame"}` and close the connection. The
producer rejects unknown, duplicate or prior-epoch ACK IDs, oversized/malformed
responses (limit 4096 bytes), resets the TCP epoch, and offers fresh baselines.
It tracks at most 256 outstanding observation ACKs; unanswered observations
time out after 15 seconds of elapsed updates (checked at most once per second).
Inventory sync/change frames are serialized on their correlated ACK. This
is not exactly-once delivery, end-to-end authentication, or persistence.

Heartbeat is a separate control object:

```json
{"control_type":"heartbeat","schema_version":"0.03","session_id":"12345678-1234-4234-8234-123456789abc","timestamp":"2026-11-25T00:00:00Z"}
```

Reply `{"status":"heartbeat","session_id":"<the received session UUID>"}`
followed by LF. Heartbeat is transport liveness, never renewal of an observation.
Use a new connection/window on reconnect; pin the UUID and user/run labels to
the connection and never merge state across connections. A UUID change inside
an existing stream is not evidence of a new native session.

### Base types

| Type | Payload and scope |
|---|---|
| MENU_STATE | is_menu, is_loading, normalized_category; optional raw_menu_scenario/raw_menu_item. Loading invalidates world facts; ordinary menus are not necessarily detached. |
| PLAYER_POSITION | x, y, z native world coordinates. |
| COMBAT_STATE | in_combat boolean from player. |
| PLAYER_LIFE_STATE | health_current, health_max, life_state alive/dead; no cause of death inferred. |
| ACTIVE_QUEST | active; quest_hash and quest_title for a resolved active quest. |
| ACTIVE_OBJECTIVE | active; objective_hash and objective_text for a resolved tracked objective. |
| JOURNAL_UNAVAILABLE | optional verification mode: reason, generation, terminal, last_sample_seq. Revoke quest/objective; not active=false. |
| CURRENT_WEAPON | equipped; item_id when equipped. |
| VEHICLE_STATE | mounted, role driver/unknown; vehicle_id when mounted, optional record_id and vehicle_type. |
| CURRENT_DISTRICT | current_district_id; native_hierarchy root to leaf, up to eight levels, optional localized names. |
| TARGETED_ENTITY | present; entity_id when present, optional class_name, record_id, world_position and distance_m. No action or identity of a human inferred. |
| INVENTORY_SNAPSHOT | STATE_SYNC, scope player_transaction_inventory, entries, entry_count, source_entry_count, excluded_entry_count, max_entries, truncated. |
| INVENTORY_DELTA | STATE_CHANGE, same scope, changes, change_count, affected_entry_count. |

Optional target and Journal extensions retain their existing sample sequence,
baseline and (Journal) generation fields. Their stronger ordering and any
consumer-specific admission policy are not implemented by the small example.
Read the supplied Lua for exact native calls and optional fields.

Inventory: maintain a multiset of (item_id, record_id or empty, item_type or
empty, quantity), not a map keyed only by item_id. IDs are strings; do not
convert native uint64 to floating-point numbers. Each entry's quantity is a
positive integer. A snapshot is a usable complete baseline only when
truncated=false, excluded_entry_count=0 and counts agree. An empty Lua table
may be encoded as an empty object for zero entries. Do not treat a missing
read as an empty inventory. Deltas carry change_type (added, removed,
quantity_changed), before_quantity, after_quantity, quantity_delta,
occurrences, identity_ambiguous and the same identity fields. Quantity zero
marks the side absent from that change, not an inventory entry. Subtract the
before tuples and add after tuples with their multiplicity; reject a removal
that the prior baseline cannot support. Never invent an instance pairing from
duplicate identities or attribute a delta to a particular loot/craft action.
Partial/expired/missing baselines remain unknown until a fresh complete sync.
The source is the player's transaction inventory, not a census of all storage.

### Freshness and loss

The producer offers world facts only when its current attachment, lifecycle,
menu and loading witnesses permit them. A verified MENU_STATE loading revokes
old world facts. Ambiguous readiness after world observations retires the TCP
epoch. Do not infer absence from silence, deduplication or disconnected
transport. Clear all facts on disconnect/reject/new epoch; revoke world facts
on loading and Journal facts on JOURNAL_UNAVAILABLE. Explicit positive or
negative payloads describe the particular successful native read. Never use
a previous fact as evidence that a new read succeeded.

Choose an expiry policy independently for each fact. The example uses a
conservative ten-second receive-age window (configurable); no unchanged fact
is renewed by heartbeat. That can deliberately expire an unchanged fact even
while the connection is healthy. The receiver's monotonic clock only bounds
receipt age, not game/source freshness, and sender timestamp is not trusted
as an authenticated clock. A fresh row can renew only the fact it actually
reports. A later delta does not renew an expired full inventory baseline.
The opt-in acknowledged inventory extension below can renew only an
unexpired, verified reconstruction; its fixed inventory age is separate.
The example retains a loading boundary until an explicit nonloading menu
witness and requires a menu witness before world data. It is not an advice
engine or a complete product admission implementation.

### Incremental game-version profile

The native candidate accepts exactly configured game_version 2.5 or 2.51;
2.5 remains the example/default. 2.51 is an explicit profile,
not native ABI attestation. The reference receiver requires --game-version 2.51
for that connection; default 2.5 rejects it. NCPD provenance game_version
must equal the envelope and expected connection version. No schema or
contract version changes, no wildcard, no producer-issued attestation.
Consumers must independently verify actual executable, dependency hashes, peer,
installation/configuration and scoped native compatibility before admission.
See [release notes](RELEASE.md) for the scope of in-game checks on 2.51.

### Opt-in NCPD nearby-only candidate 0.2

`ncpd_poi_nearby_0_2` defaults false (absence equivalent), requires an explicit 2.5/2.51 candidate profile,
schema 0.03, expanded native profile, context renewal and the existing 0.5 s
general poll. Enable only with a reviewed compatible consumer. Reuses the
earlier independent parallel POI diagnostic and its
`NCPD_PARALLEL_NATIVE_STATE` kind; 0.2 has a deliberately different,
nearby-only payload and provenance version. Old 0.1 root/last-chance
receivers must not silently accept it. No current-activity or terminal
mapping is supplied.

A verified gameplay poll reads at most one World mappin array per four
seconds of producer update time, no catch-up, no Map fallback, at most
512 array entries and eight distinct eligible candidates. A best-effort
5 ms os.clock guard aborts the scan instead of offering a partial positive;
it cannot interrupt a native getter or bound engine materialization,
allocation/GC, serialization or scheduling time. No additional poll on
rapid menu toggles. Default off makes zero extra list calls. Existing native
stream/budget, inventory and clock contracts are unchanged.

Use only the allowlisted native variants GangWatchVariant,
HiddenStashVariant and OutpostVariant with DiscoveredPhase and native
distance <=115 m. These are candidate marker categories, not a proof of
current activity or a complete census. No undiscovered marker is emitted.
Select one closest eligible POI only if every inspected array entry is
valid for selection, and a distinct second candidate is >=35 m farther
away. Exact duplicate marker observations may collapse; conflicting
identity/variant/root/distance, incomplete arrays or overflow revoke.
A completed marker phase does not establish completion and is not emitted
as a positive. No combat/quest-title/proximity heuristic, last-chance
root handle, save access, location coordinates, HUD text or game writes.

Positive example payload (synthetic identity):

```json
{"contract_version":"0.2","generation":1,"sample_seq":1,"availability":"NEARBY","poi_hash":"505","quest_root_status":"ABSENT","variant":"GangWatchVariant","native_mappin_phase":"DiscoveredPhase","distance_m":2.0,"sample_kind":"nearby","mappin_phase_fresh":true,"journal_root_verified":false}
```

- Nonzero canonical signed Int32 string poi_hash comes from
  PointOfInterestMappin.GetJournalPathHash. Zero root hash is NOT a
  rejection. quest_root_status ABSENT means the separate root getter
  returned zero; UNAVAILABLE means missing/invalid getter; REFERENCED
  carries a separate optional nonzero canonical quest_hash from
  GetJournalQuestPathHash, not a verified quest root. Never substitute
  the tracked quest or a parent folder. journal_root_verified stays false.
- Optional poi_id is the bounded static Journal entry ID returned by a
  lookup of the exact POI hash and matching GetEntryHash. Hash-only
  identity remains usable as a marker witness, not a confirmed catalogue
  mapping. No localized names, parent state or native quest terminal.
- Provenance ncpd_parallel_candidate must equal
  {version:"0.2",generation:<same>,game_version:<same declared version>,
  terminal_mapping:"NONE",product_admission:"DIAGNOSTIC_ONLY"}.
- UNAVAILABLE has only contract_version, generation, sample_seq,
  availability and reason. Reasons READ_FAILED, ENTRY_LIMIT, TIME_BUDGET,
  PARTIAL, IDENTITY_UNRESOLVED, AMBIGUOUS, NO_ELIGIBLE_MARKER, MENU,
  WORLD_BOUNDARY. No eligible marker does not imply absence from the
  game or completion. Repeated read negatives coalesce; fresh positive
  samples renew. Explicit boundary negative closes that scope; the next
  actual eligible read opens a new generation (including a negative).
- Generation starts at 1 per TCP epoch, increments after boundary; sequence
  starts at 1 and increases exactly once per offered row, no wrap. A failed
  offer retires the connection. MENU_STATE is offered first; load, tracker
  detach/restart, unverified world, reconnect and menu invalidate. No native
  handles retained across polls or generations. The UTC stamp is sampled
  before the World read using the optional existing source clock.
- Reference receiver `--ncpd-nearby` admits only this shape. It requires
  exact epoch/user/run/sequence, current gameplay MENU_STATE with
  source+receipt age <2 s and positive POI source+receipt age <6 s (or
  shorter configured receipt TTL). Future/backward positive UTC and
  malformed/stale/gapped/reordered frames are rejected; negatives revoke
  immediately and cannot renew. A later actual fresh sample can recover
  after age expiry; menu/world boundaries require a new generation.
  Consumer must still independently attest peer/version/install/config
  and current native lifecycle/backlog/source/freshness before use.
  Native budget gaps are not repaired by this TCP marker. No CURRENT,
  engagement, objective success, causal event or NCPD_COMPLETED may be
  inferred from NEARBY, phase, distance, identity, disappearance or combat.

Earlier physical CP2.5 evidence established an independent discovered
POI hash with root zero, but not a successful transport of this contract.
Prior deferred save-backed completion is distinct and unchanged. This
new bounded producer/consumer delta is validated offline only. A
source-derived quest tracker presentation seam needs a focused exact
identity/visibility/active-objective qualification before it can establish
even presented activity; manual tracking alone is not engagement.

### Opt-in acknowledged current inventory 0.1 (1.3.0)

`inventory_current_0_1` is false by default (absence is equivalent).
It requires the enabled CP2.5/2.51/schema-0.03 producer and the existing
0.5 s general / 2 s inventory poll. Both baseline and expanded profiles
are supported offline. Enable only with a consumer that implements the
ACK contract below; a legacy acceptance ACK is deliberately insufficient.

The player_transaction_inventory scope is exactly the existing
(item_id, record_id or empty, item_type or empty, quantity) multiset.
Do not infer current equipped/stash state, every item property, acquisition
cause or authoritative absence from unresolved record identities. A
complete array read has matching counts, no sparse/foreign keys,
exclusions or truncation, and at most 1024 entries. A missing/failed read
is never an empty inventory. The producer checks raw string-byte bounds
and exact encoded size (1 MiB including framing); the compact witness
is capped at 1024 encoded bytes including LF. An oversize or invalid
read revokes current context, not a truncated positive.

After a complete initial or recovery INVENTORY_SNAPSHOT, reuse the
existing actual native GetItemList call and multiset comparison at each
eligible 2 s inventory poll. On change send INVENTORY_DELTA as before.
On equality, offer the new INVENTORY_UNCHANGED only when at least
10 seconds of producer update time have elapsed since the last
acknowledged inventory sample. Its payload is just
`{"scope":"player_transaction_inventory","entry_count":49}`.
No extra native traversal, periodic full snapshot, whole-state hash or
whole-state JSON serialization is performed on this path. No burst
catch-up. A due poll samples UTC before the native read (using the
already available fractional UTC option if enabled); ACK delay cannot
retimestamp it. These are nominal cadences, not delivery guarantees.
A new delta renews only the verified resulting state. One pending
inventory ACK covers all four inventory kinds.

New INVENTORY_UNAVAILABLE payload:
`{"scope":"player_transaction_inventory","reason":"READ_FAILED"}`.
Reasons READ_FAILED, PARTIAL, ENTRY_LIMIT, FRAME_LIMIT. This revokes
the baseline. Repeated failures are coalesced until a new complete
sync; the producer retries at the existing eligible cadence. If a
negative cannot be offered, retire the connection or expire the
consumer state. Ordinary menus and loading revoke inventory; no
periodic inventory reading while in menus in this mode. A return
requires a fresh complete sync, at the existing inventory interval
(no accelerated read after a rapid menu toggle). Ambiguous tracker
restarts and in-flight inventory boundaries can conservatively retire
the TCP epoch. No stored inventory or changes to game/save state.

Every inventory frame in the optional chain has
`provenance.inventory_current_contract`:
- version "0.1", generation and sequence positive integers <=2147483647,
  revision 0..2147483647. Counters never wrap. Sequence is the next
  link in the acknowledged inventory-only chain, not a global frame
  number or a count of unsuccessful reads.
- previous_id is the previous accepted inventory message UUID, omitted
  only for the first frame in the connection. Snapshot sets generation
  = previous generation + 1 (initial 1), revision=1, root_id and state_id
  both equal its own message_id.
- Delta requires the same generation/root and a still valid prior
  reconstructed state; revision increases by one and state_id becomes
  its message_id. Unchanged retains generation, root, revision and
  state_id, has the exact reconstructed entry_count, and advances
  previous_id/sequence without rebuilding the multiset.
- Negative uses the current generation (1 if first), revision=0,
  no root_id or state_id, and advances previous_id/sequence. It cannot
  carry entries or assert possession. Recovery requires a new
  complete snapshot generation with the next chain sequence.
- Session/user/run/connection/scope must remain exact. A new complete
  root may replace a revoked/expired baseline; it is never a silent
  historical replay. Ordinary menu/loading revokes validity without
  discarding the last chain link. A TCP reset clears all chain state.

A consumer must validate and reconstruct atomically BEFORE returning
the enriched ACK, e.g.
```json
{"status":"accepted","message_id":"00000000-0000-4000-8000-000000000002","inventory_current_ack":{"version":"0.1","generation":1,"sequence":1,"revision":1}}
```
The producer registers the candidate before SendCommand. Both a
successful offer and an exact accepted ACK (message_id plus version,
generation, sequence, revision) are required to advance the anchor;
this handles synchronous or asynchronous callbacks. A refusal,
wrong/legacy/late ACK, timeout or ambiguous boundary must not establish
new state. Existing 256 outstanding ACK / 15 s timeout remain.
Consumer rejects malformed, duplicate, skipped, mixed-epoch, mismatched
root/previous/revision, invalid delta or expired chain before ACK,
and revokes on rejection. No heartbeat or late frame can resurrect
expired state. On failure use the existing bounded connection recovery.

The reference Python receiver explicitly opts in with
`--inventory-current`; legacy and tagged inventory frames are not mixed.
It enforces independent 30 s source UTC and monotonic receipt age
for this opt-in inventory only, never extending other fact TTLs.
It rejects future or backward continuation timestamps and does O(1)
state-reference/count verification for unchanged (no copy/hash).
This example has no authenticated OS peer or production application
policy. Real consumers independently enforce actual approved producer,
peer, identity, ingress, lifecycle and freshness gates (including
the existing 30 s maximum for current inventory), and recheck them
before use. ACK alone is not identity/semantic qualification.
No physical/performance guarantee follows from offline validation.

### Opt-in current-context renewal 0.1

Introduced in the unpublished 1.1.0 development branch and delivered
in 1.2.0; schema_version remains 0.03.
The new optional boolean config field `context_renewal_0_1` defaults to
false (missing is also false). With native_candidate_25 enabled, true
requires native_candidate_profile="expanded" and poll_interval_seconds=0.5
(the existing default if omitted). Non-boolean values or incompatible
enabled configurations are refused before registration/socket creation.
An omitted or false option keeps existing deduplication and the independent
Journal/target contracts unchanged. It does not enable the producer itself.

In a verified, connected gameplay poll (current UI says not in menu,
attached player, not pregame, no unresolved loading state), the existing
native reads for MENU_STATE, COMBAT_STATE, ACTIVE_QUEST and ACTIVE_OBJECTIVE
may bypass same-value deduplication. Each emitted observation is a fresh
successful read, with a new message ID and ordinary producer timestamp;
by default timestamp resolution is unchanged and consecutive samples may have equal
timestamp strings. No cached or failed read is relabeled. A successful
explicit negative read is valid; unknown is not absence. Combat=true is a
valid current reading. No other type, payload schema or provenance field
is changed by this option. The Journal 0.2 sample_seq/generation/baseline
and invalidation contract, if enabled separately, remains intact: its
existing renewals and the new bypass do not emit duplicate observations
for one read. Without Journal verification, failed Journal reads remain
suppressed; the consumer must expire them. No synthetic invalidation or
positive value is invented.

The nominal interval is 0.5 s of update time while eligible; no guaranteed
wall-clock, receive or delivery deadline. A delayed update does not emit
catch-up samples, and the existing ACK window/refusal behavior remains.
No new periodic renewal during ordinary menus/loading/unknown readiness,
or when disconnected. Existing transitions and independently enabled
Journal/target renewal continue as before. Fresh entry or new TCP epoch
rearms the four-read renewal; loading revokes old world state and existing
native generation/Journal lifecycle remains authoritative. Consumers must
discard/expire on loss, session changes and generation boundaries, never
treat heartbeat or same-value dedup silence as fresh evidence, and require
the next eligible current observations after recovery. A nominal rate
does not justify expanding any consumer freshness limit. No consumer
should infer game semantics, a connected process identity, or advice
eligibility from cadence alone.

### Optional native budget recovery fence 0.1

Set `native_budget_fence_0_1=true` only with `context_renewal_0_1=true`,
`native_candidate_25=true`, expanded profile and 0.5-second polling.
Missing/false preserves existing behavior; incompatible/invalid configs
are refused before socket/observer registration. This is an optional
producer-side provenance extension, not a new sensor, wire type or
consumer policy. Schema remains 0.03; expanded row contract remains 0.3.

The native budget remains 24 offered rows per elapsed-second bucket.
After loss the producer suppresses further correlated state until an
explicit `SOURCE_GAP` (`source=Producer.budget`,
`reason=EVENTS_DROPPED`) is offered. The barrier is prioritized at
replenishment; the existing bounded lifecycle close path reserves a
close and reports pending loss. Counts are aggregate attempted emission/
callback/scheduler loss indicators, not an exact census of distinct
native actions or their kinds. A gap invalidates native correlations,
including pending device/root/stash state; future snapshots cannot repair
the historical loss. Budget loss is not a TCP epoch break by itself.

The independent BASE poll uses current UI, attachment, lifecycle and
Journal/combat reads, not the optional native replay or its dedup cache.
For each genuinely renewed MENU_STATE, ACTIVE_OBJECTIVE, ACTIVE_QUEST
and COMBAT_STATE, the optional provenance object may be offered:

```json
{"native_budget_fence":{"version":"0.1","generation":3,"barrier_sequence":166,"poll_sequence":42}}
```

Integers are positive and at most 2147483647. The envelope session_id
identifies the TCP epoch and matches the expanded row producer_session.
generation and barrier_sequence identify the exact successfully offered
native budget gap in that epoch. poll_sequence is increasing per TCP
epoch, never reused, and does not count missed polls or promise timing.
The marker is read at each frame's offer boundary; absent before any
barrier, while loss is pending, on inactive native generation, or on
an unavailable marker. There is no tag on cached facts, heartbeat or
other observation types. MENU_STATE is offered before the native tick:
if a barrier occurs mid-poll, the four offers cannot all match its
tuple. Wait for an actual later matching set, never assemble one from
adjacent polls.

For a consumer requiring a post-gap BASE-only recovery:

1. Independently validate exact approved producer/configuration, game
   process/TCP peer and connection, session/run scope, native sequence
   and generation opening. Process native data through the existing
   validator and retain each actual budget barrier; revoke prior context
   and keep native-domain loss sticky. An unmatched marker is not a
   barrier receipt. Reject native source discontinuity, malformed rows,
   close, reconnect, ambiguous lifecycle and other unresolved SOURCE_GAPs.
2. After the latest validated budget barrier, discard old cached BASE
   data and fence receiver ingress by its actual monotonic arrival/frame
   watermark. Require distinct accepted message IDs and exactly one of
   each of the four genuine rows, in MENU_STATE, ACTIVE_OBJECTIVE,
   ACTIVE_QUEST, COMBAT_STATE order, matching the same session, generation,
   barrier_sequence and strictly new poll_sequence. Refuse duplicates,
   missing/wrong marker, skipped/changed generation, older barrier,
   mixed polls/peers, backlog, loading, menu, invalid Journal or transport
   boundary. Require all four to be fresh under the consumer's existing
   tighter age/receive-order/source-age gates; no TTL extension, no
   treating second-resolution timestamps as causal order.
3. Recheck current peer/lifecycle, latest observed barrier and freshness
   before any use. A new gap/close, loss of identity, stale/partial set
   or other invalidating boundary revokes the scope. Only BASE facts
   in the fresh set are supported. This is not native READY, restoration
   of lost events, proof of death/resurrection/mission completion or
   entitlement to an advice/action. Leave native-dependent correlations,
   learning and terminal inference UNKNOWN until their own evidence.
   A consumer may choose to remain silent. No cross-stream authenticity
   or lossless capture guarantee is claimed.

The legacy reference receiver accepts the additional provenance object
but does not implement this stronger recovery policy. Consumers must
opt in deliberately and test it. The original source-only follower
retains ordinary rotation and integrity limits. No capture or gameplay
data is uploaded by these tools.

## Optional world clock contract 0.1

`world_time_0_1` defaults to false. It requires the enabled CP2.5/2.51
producer, schema 0.03 and the existing nominal 0.5 s poll. It is independent
of the expanded native budget, works in both baseline and expanded
profiles, and does not change the four-signal BASE recovery fence.
**Old TCP consumers do not admit WORLD_TIME.** Enable only with a
compatible reviewed consumer; the default preserves the prior producer
behavior. The new reference receiver admits the optional type.

The source reads one current `Game.GetTimeSystem():GetGameTime()` value.
`GameTime.GetSeconds`, `Hours`, `Minutes` and `Days` are native
APIs; checked components must agree with the scalar when both exist.
If seconds are unavailable, a valid hour/minute pair is sufficient.
The independent optional `EngineTime.ToFloat(Game.GetPlaythroughTime())`
counter is retained separately. All these fields were received in the
158 observed clock rows in the final exact-runtime trial. This establishes
scoped availability/transport, not independent absolute clock accuracy,
playthrough persistence or cause of a clock change.

One genuine positive reading per nominal one second of existing poll
time, first eligible reading immediately, no catch-up bursts. No clock
reads in menu, load, detached/unverified world or disconnected producer.
Unavailability emits a bounded negative row on reason changes and
revokes the current clock. It never modifies a game clock or save.

Example payload (synthetic, not a captured player record):

```json
{"contract_version":"0.1","sample_seq":1,"availability":"OBSERVED","day":42,"hour":17,"minute":35,"minute_of_day":1055,"second":0,"world_seconds":3692100,"precision":"SECOND","playthrough_seconds":7200,"continuity":"INITIAL","clock_change":"NO_COMPARISON","skip_finish_callback_seen":false}
```

- `hour` 0..23, `minute` 0..59, `minute_of_day=hour*60+minute`.
- Optional `day` is the native day index, not a real date or days played
  since the start of the human's campaign. Zero is valid. When the
  native total is available, `world_seconds=day*86400+minute_of_day*60+second`
  (second 0..59), precision SECOND. Otherwise precision MINUTE;
  `second` and `world_seconds` are absent, day may also be absent.
  The total is the absolute world/story clock, including any initial
  offset and jumps. It is NOT elapsed real playtime.
- Optional `playthrough_seconds` is the distinct engine playthrough
  counter, represented to millisecond resolution; its persistence and
  pause/load/sleep semantics require physical qualification. Omission
  is unavailability, not zero. The numeric range of counters in this
  contract is 0..2147483647.
- `sample_seq` increases for every WORLD_TIME offer in the existing
  TCP session, with no wrap/reuse. It resets only for a new TCP epoch.
  Current positives require an independently verified world/UI state.
- `continuity`: INITIAL, ADJACENT, AFTER_MENU, AFTER_WORLD_BOUNDARY,
  AFTER_READ_GAP, AFTER_POLL_GAP. ADJACENT means adjacent sampled
  readings, not proof of uninterrupted natural time. A poll interval
  over 2.5 s is marked AFTER_POLL_GAP; menu resumes are explicitly
  noncontinuous. Loading/tracker detach/read failure discard the old
  comparison; never accumulate through another loaded world or epoch.
- `delta_world_seconds` is an optional signed difference of consecutive
  observed absolute clocks in the same eligible comparison scope.
  Midnight with a valid day transition is ordinary forward motion.
  `clock_change`: NO_COMPARISON, UNCHANGED, FORWARD, BACKWARD,
  LARGE_FORWARD (delta >= 300 seconds). This is a size threshold,
  not proof of normal progression, sleep, time dilation, scripted
  waiting or reload. A backward jump alone is not a reload witness.
- `skip_finish_callback_seen` records receipt of the optional
  `gameuiInGameMenuGameController.OnTimeSkipFinishEvent` observer
  between readings, with a bounded ten-second update-time witness
  lifetime. It does not establish exclusive causation, duration or
  completeness. False does not prove no skip occurred. The observer
  is independently fallible; it has no control side effects. No
  universal sleep-completion witness has been qualified, and no
  sleep attribution is invented. Loading and tracker detach are
  observed lifecycle boundaries, not a unique save-reload identity.
- A negative row is exactly contract_version, sample_seq,
  availability=UNAVAILABLE and reason=menu/loading/session_boundary/
  read_error. It is not a positive fact. No old world clock survives it.

The reference receiver validates structure, ranges, arithmetic,
session/sequence and raw delta consistency, revokes WORLD_TIME on menu,
loading, explicit unavailability or close, and expires clock facts
after at most two seconds of receipt time. Heartbeat never refreshes a
clock. A production consumer additionally needs exact producer/config
admission, peer identity, receiver order, source freshness, current
lifecycle and backlog checks; no inference from UTC or wall-clock
conversion. Match the active objective's time window (including
midnight), not a stale or different quest. Time within a documented
window is not evidence that a door is actually open or a quest can
currently advance.

### Optional fractional source UTC (1.2.0)

`source_utc_fractional_0_1` is false by default. When enabled, the
producer uses the existing CET per-mod SQLite handle for the constant scalar
query `SELECT strftime('%Y-%m-%dT%H:%M:%fZ','now')`. SQLite obtains UTC
from its VFS clock. No table data is read, written, attached or exported.
No new dependency, database creation by this mod, native module or network
call is needed. A fresh prepared statement is finalized on every query.
The three fractional digits represent the source clock's reported value,
not guaranteed millisecond accuracy.

For MENU_STATE, the Journal pair, COMBAT_STATE and observed WORLD_TIME,
take UTC before the actual native read. Never derive it from world time,
elapsed updates, CPU time, receiver arrival or cached samples. The source
validates the result's canonical shape and the surrounding whole-second
UTC readings. A genuine second rollover is allowed. On missing/failed
provider, inconsistent clock or statement failure, log a single sanitized
notice and use original whole-second UTC for the remainder of that mod
load. Other types, heartbeat and negative WORLD_TIME retain prior behavior.
No new cadence, burst, ACK/native budget or TTL change. WORLD_TIME stays
nominal 1 s and renewed BASE nominal 0.5 s.

The existing timestamp field accepts YYYY-MM-DDTHH:MM:SSZ and, with this
option, YYYY-MM-DDTHH:MM:SS.sssZ. Old consumers with a fixed-width parser
must review compatibility before opt-in. The fractional value is a
conservative pre-read source time, not a receiver-ingress or peer-identity
receipt. Consumers must preserve it and continue enforcing source UTC,
monotonic ingress, lifecycle and freshness independently. Do not retime
old captures or treat fractional format as proof of clock precision or
low latency. The source path has Windows SQLite/LuaJIT offline fixture evidence and
scoped actual CET binding/transport evidence (README). No universal timing
or FPS guarantee follows. Preserve all freshness gates.

## Expanded profile · local diagnostic log independent of the optional TCP handoff

Both profiles were physically tested on the documented runtime pairing. Expanded is opt-in; see README for scope, evidence and configuration.

With native_candidate_25 enabled and native_candidate_profile=expanded, the
producer writes separate CET log records prefixed
`[DeepBideTelemetry] READY_CANDIDATE_CONTRACT=cp25-native-candidate/0.3` and
`[DeepBideTelemetry] CANDIDATE_JSON=` followed by one JSON object. Baseline
profile uses only TCP. Do not route these rows into the base TCP receiver.

Diagnostic envelope: contract, producer_session (UUID), generation (positive
integer), sequence (positive integer), elapsed_ms (nonnegative integer),
kind, source, availability, data; reason is present for UNKNOWN/UNAVAILABLE.
OBSERVED describes a scoped native witness; ABSENT is explicit absence within
that read. UNKNOWN and UNAVAILABLE are not ABSENT. Nested field availability
is independent. A numeric enum or raw callback is not a gameplay conclusion.
A fresh generation opens with SESSION data.ready=true, sequence=1,
elapsed_ms=0; close with data.ready=false and reason/dropped_events as
applicable. Require contiguous sequence and nondecreasing elapsed time.
Missing closes, real gaps, dropped events, unoffered references, incomplete
stash snapshots and source discontinuity prevent completeness claims.
A new opening can rearm diagnostics but cannot erase prior missing evidence.
After rotation, do not certify bytes already present as a new live session.
A registration marker is not process identity.

### Optional external CET follower (1.2.0)

The source-only Python example offers bounded, opt-in `--follow` and an
importable `follow_cet` callback API. It begins at the witnessed EOF and
requires a future valid SESSION opening. A pre-opening file replacement
rebases at EOF and requires a future registration/opening. Native rows
are validated through the existing expanded contract and replay; no new
wire type, sensor, runtime writer or transport is introduced.

A normal post-opening rotation can bridge only the immediate `scripting.1.log`
with the same old file identity, full consumed-prefix SHA-256 and matching
tail, stable retained file boundary and complete archived lines. The unread
archive suffix is validated before accepting the successor. Its first native
row must continue the current generation's exact next sequence, or start
an admissible new generation after the prior explicit close. Missing,
ambiguous or overwritten archives, incomplete cross-file rows, skipped
rotations and invalid successor order fail closed. No automatic replay of
historical files, hidden resynchronization, or merging of unverified bytes.

Receipt fields:

- `source_continuity`: `APPEND_SCOPE`, `ROTATION_VERIFIED_SCOPE`,
  `LOST_AFTER_OPEN`, `UNVERIFIED_BEFORE_OPEN` or `WAITING_FOR_FRESH_OPEN`.
- `source_rotations_observed` counts detected changes; `source_rotations_verified`
  counts only boundaries with a validated successor native row.
- `source_rotation_recovered_rows` counts validated rows recovered from
  archived tails; `source_continuity_error` reports a bounded reason or null.
- `current_producer_attested` is always false. `capture_integrity` describes
  the observed scope, not complete field semantics. `CLOSED_NO_RECORDED_LOSS`
  does not erase UNKNOWN/UNAVAILABLE or interrupted stash snapshots.

The follower caps each raw source file at 64 MiB, newly scanned bytes at
128 MiB, lines at 65536 bytes and accepted rows at 200000; the native row
byte/shape budgets still apply. It reads the log only; there are no writes,
network calls or external services. Default duration 900 seconds, explicit
1..3600 seconds or supervised until-stop with the same caps; poll 0.05..2
seconds (default 0.5). A missing current file after opening is allowed a
bounded retry (max of 1 second or three polls), then stops incomplete.
A stop with a pending boundary or partial line is incomplete. The consumer
must revoke context on invalidation or continuity loss and enforce its own
process identity, freshness and lifecycle gates. The cursor is designed
for ordinary CET rotation, not authentication against malicious log edits.
The summary covers only observed input up to stop, not an exhaustive EOF
attestation or empirical FPS claim.

Families and kind names (read the accompanying modules for
the exact data fields and native source names):

- SESSION, SOURCE_GAP and STATIC_RECORD_REFERENCES.
- SCANNED_TARGET, SCANNER_STATE, SCANNED_TYPE, QUICKHACK_OPTIONS,
  QUICKHACK_SELECTED, QUICKHACK_REQUEST, DEVICE_COMPLETION, DEVICE_READBACK.
- DIALOGUE_ATTEMPT, DIALOGUE_HUBS, DIALOGUE_SELECTED_INDEX,
  INTERACTION_CONTEXT, INTERACTION_WITNESS, JOURNAL_WITNESS,
  TRACKED_ROOT_STATE, ROOT_JOURNAL_READBACK, JOURNAL_VISIT.
- SELECTED_MAPPIN, MANUAL_MAPPIN, SHARD_STATE, SHARD_POPUP,
  RELIC_DEVICE_WITNESS, RELIC_PROGRESS, TAROT_WITNESS, TAROT_COLLECTION.
- PLAYER_DEATH, PLAYER_RESURRECT, STATUS_EFFECT_WITNESS, STATUS_EFFECTS,
  FAST_TRAVEL_REQUEST, FAST_TRAVEL_LOAD.
- BRAINDANCE_ACTIVE, BRAINDANCE_LAYER, BRAINDANCE_DIRECTION, BRAINDANCE_SPEED,
  BRAINDANCE_FPP, BRAINDANCE_END, BRAINDANCE_PROGRESS_RAW, BRAINDANCE_TIME_RAW,
  BRAINDANCE_CLUES.
- EQUIPMENT_AREA, EQUIPMENT_ITEM, STASH_SNAPSHOT, STASH_SNAPSHOT_CHUNK,
  POLICE_PHASE, PROXIMITY, PROGRESSION, VEHICLE_NATIVE.

Rows are limited to 32768 encoded bytes; budgets are explicit in the Lua.
Correlate DEVICE_READBACK only with its completion in the same generation
and bounded readback window. ROOT_JOURNAL_READBACK requires its prior active
root witness. Dropped events revoke pending correlations. STASH_SNAPSHOT
headers and ordered contiguous chunks describe one scoped snapshot, not all
storage; require final chunk and count agreement. Progression complete covers
perks; attributes_complete is separate, and points/skills have independent
availability. Static record references may be unresolved; no static value
certifies dynamic instance properties or mod overrides. The base TCP example does not parse these rows. The included expanded reader
validates and replays bounded, chronological JSONL or CET log captures,
reassembles stash snapshots and reports gaps, offers and interrupted snapshots.
It does not include a static metadata catalog or prove live process identity.
A CLOSED_NO_RECORDED_LOSS report is scoped to stream closure and reported loss;
inspect interrupted stash counts and field availability separately. No exhaustive
semantic guarantee is implied for every field or gameplay state.

## Local development example

The source-review archive contains examples/receiver.py (Python 3.11 or
later, standard library only) and examples/test_receiver.py. Run the tests
without the game:

```sh
python examples/test_receiver.py
python examples/receiver.py --help
```

For a separately approved, compatible installation only, start the receiver
with the matching configured port (e.g. --port 20770). The example opens
127.0.0.1, accepts one connection at a time and only prints aggregate counts.
Stop with Ctrl+C. Configure idle-timeout above the producer heartbeat period.
Use newly generated local UUIDs; do not paste existing personal config into
reports. This is a review package, not an instruction to activate it now.

## Experimental native handoff 0.1

This **experimental, disabled-by-default** extension of the *same* TCP 0.03 Observation stream bridges the already-existing 0.3 native candidate rows. It is not a new game sensor, a new port, or a consumer policy. The original CANDIDATE_JSON CET diagnostic rows remain unchanged; Consumers must never treat the CET log as a current product source.

Enable only with a compatible receiver and `native_product_handoff_0_1=true`, `native_candidate_25=true`, `native_candidate_profile="expanded"`, `context_renewal_0_1=true`, `native_budget_fence_0_1=true`, `source_utc_fractional_0_1=true`, `poll_interval_seconds=0.5`, schema 0.03 and declared game version 2.5/2.51. Missing/false = no new frames.

Additional observation_type: `NATIVE_CANDIDATE_HANDOFF`, emitted to the **existing** 127.0.0.1:20770 TCP receiver, with ordinary source/identity/message UUID/ACK window and immutable producer TCP epoch. Payload keys: `contract_version:"0.1"`, `row` (unchanged exact `cp25-native-candidate/0.3` validated shape), `emitted_utc` (must equal outer timestamp), `source_time_basis` (`PRE_READ_LOWER_BOUND` or `UNQUALIFIED`), optional `source_sample_utc` (required only for PRE_READ). Provenance `native_handoff` has exact `version:"0.1"`, `candidate_contract:"cp25-native-candidate/0.3"`, `producer_session`, `generation`, `sequence`, `source_time_basis`, `product_admission:"REVIEW_ONLY"`. Outer source is unchanged `chumpilot.cet`. No new service, receiver port, credentials, or TCP schema version. Ordinary exact message_id ACK/timeout/reset is reused: it proves *receipt of a frame*, not semantic accuracy or physical peer identity.

A conservative **source-time lower bound**, captured immediately *before* a synchronous native scheduled getter, is available for seven exact row kinds: EQUIPMENT_AREA, STATUS_EFFECTS, POLICE_PHASE, PROGRESSION, TAROT_COLLECTION, RELIC_PROGRESS, PROXIMITY. The source clock is requested once before that existing poll step, never retrospectively applied to queued callback events, earlier equipment item work, stash chunks, item references, dialogue/quickhack/braindance events, scanner events, or world/Journal callbacks. When the clock is unavailable/nonfractional or the row is not a direct getter, source time is **UNQUALIFIED**. `emitted_utc` is never evidence of when the native value was originally obtained. No source stamp is manufactured from elapsed_ms or host receive time. A direct stamp before the native read proves only a conservative lower bound (not exact getter completion UTC or a content identity).

The optional reference consumer `examples/receiver.py --game-version 2.51 --native-handoff` reuses `expanded_contract.validate_candidate` and `CandidateReplay`: exact 0.3 status/reason/source/payload rules, native producer session/generation/contiguous sequence/elapsed_ms, completion linkage, root linkage and negative/gap. It cross-checks the TCP session, exact handoff metadata, source UTC <= emitted UTC <= receiver UTC, and **both** source/ingress ages <6 s; rejects stale, future, mismatched and malformed rows. SOURCE_GAP marks the review evidence incomplete until a new explicit generation starts. Unknown/absent/unavailable are **not positive facts**. The receiver reports only aggregate counts and bounded last receipt metadata, never stores/promotes raw values to current facts. It rejects the additional type by default; the product Core receiver must explicitly implement its own reviewed acceptance, OS peer/transport binding and scoped RunState projection. No alias to BASE, NCPD, private SQLite or application UX. Existing Base/Inventory/NCPD/WorldTime contracts and cadence remain unchanged when disabled.

The 0.3 progression data exposes attributes, points, skills and bounded modern perks with independent availability/completeness; **character level is not established by this reader**. `complete` is perk-surface completeness, not total character completeness. Equipment and stats contain nested field availability and static reference limitations. Dialogue choices/index, scanner/quickhacks, braindance, map/Journal, proximity and other row families retain their existing typed raw/UNKNOWN semantics. Buffered stash header + ordered chunk atomicity must be reconstructed by the existing expanded host before use, not inferred from receiving a single header. A review-only ACK does not license advice, task execution, generic entity completion, product Beta, or all 22 families as fresh.

## Source witnesses 0.2

The previously accepted opt-in `native_product_handoff_0_1`, Observation TCP schema `0.03`, native row contract `cp25-native-candidate/0.3`, diagnostics and source identity remain backward compatible. The new `native_product_witness_0_2` flag defaults **false** and is accepted only when `native_product_handoff_0_1=true` with its existing expanded, renewal, budget-fence and fractional source UTC requirements. No new port, socket, sensor, DLL, cache, save access, native getter or increased native poll cadence. The existing native 24-row/s budget still applies. The 0.2 producer emits the SAME `NATIVE_CANDIDATE_HANDOFF` observation type but sets `payload.contract_version="0.2"` and `provenance.native_handoff.version="0.2"`; a 0.1-only consumer MUST reject it, never silently reinterpret it as 0.1. Exact row fields/status/reason/generation/sequence remain 0.3. Every new handoff still uses the existing per-message ACK and disconnect/reconnect epoch; ACK means frame receipt, not source truth.

**Witness classes, with mutually exclusive fields and semantics:**

| source_time_basis | Timestamp field | Eligible source | What it proves / must not imply |
| --- | --- | --- | --- |
| `PRE_READ_LOWER_BOUND` | `source_sample_utc` | Seven 0.1 direct scheduled getters plus new fresh `EQUIPMENT_ITEM` item readback, `TRACKED_ROOT_STATE` and `ROOT_JOURNAL_READBACK` native root read, `MANUAL_MAPPIN` scheduled read and `VEHICLE_NATIVE` mount/driver/speed read | UTC sampled **before the corresponding actual native getter**. Only this narrow row/readback can be tested for source-age <6 s; nested availability and identity still govern each field. No generic current state. |
| `CALLBACK_AFTER_EVENT_UPPER_BOUND` | `callback_observed_utc` | Existing ObserveAfter scanner, quickhack, dialogue, choice/index, BD, Journal, shard, effects, life, interactions, device, selected map, travel and collection callbacks | UTC sampled at callback handler entry **after** the native event. An **upper bound** on the event occurrence, NOT a pre-event lower bound, native event creation UTC, current-state refresh, completion or causality. Event history only; receiver never sets `source_fresh` for it. |
| `SNAPSHOT_SOURCE_LOWER_BOUND` | `source_sample_utc` | Stash header and all its chunks from one actual `readInventoryState` / `GetItemList` call | UTC sampled before the original scoped inventory read. Original timestamp and snapshot_id propagate unchanged through deferred chunks, **never retimed** at later sends. May be older than 6 s at final chunk: preserve historical accounting, but **not current**. Require matching header, ID, same generation/source UTC, exact contiguous starts, final flag and count; reject orphan/mixed/partial as atomic current state. One header alone is never a full inventory. |
| `UNQUALIFIED` | None | Clock unavailable/nonfractional, queued static references, pending device readbacks, other unqualified/native-unknown rows, and any source without independent bound | No timestamp invented from emitter time, receiver time, game `elapsed_ms`, saved item cache, CET log, or callback. Preserve typed values/UNKNOWN for review only. |

The old seven direct kinds are `EQUIPMENT_AREA`, `STATUS_EFFECTS`, `POLICE_PHASE`, `PROGRESSION`, `TAROT_COLLECTION`, `RELIC_PROGRESS`, `PROXIMITY`. The new direct readbacks are `EQUIPMENT_ITEM`, `TRACKED_ROOT_STATE`, `ROOT_JOURNAL_READBACK`, `MANUAL_MAPPIN`, `VEHICLE_NATIVE`. A native root status is only a typed raw readback; NCPD engagement, completion and narrative outcomes remain UNKNOWN without independent evidence. `VEHICLE_NATIVE.speed_native` has unqualified units; `driver` has per-field availability. `EQUIPMENT_ITEM` retains exact area/index/identity/readback and its independently bounded stats/parts; some nested dynamic properties and instance mods may still be UNKNOWN. Existing selected-map callback data is event-only. Do not equate STATIC_RECORD_REFERENCES with acquisition or possession, STASH presence with player-inventory location, or inventory deltas with causal provenance.

**Field coverage and limits (22-family product plan):** This delta does not declare 22 families fully refreshed. Progression contains attributes, points, skills, perks and independent complete/availability fields; its `complete` flag means modern perk coverage, **not character level or whole-character completeness**. No accredited current character-level getter was found in the reused 0.3 reader; do not infer from perks or claimed game API names. Equipment and static quality are distinct; dialogue selection/choices, scanner, quickhack, braindance, Journal events/visits, interactions, shards, tarot trigger, relic device trigger, NPC/quest link, death/resurrection and travel offer typed historical witnesses where observed, **not continually renewable current states**. Nearby proximity remains bounded to the existing native 10 m candidate scope (not world census). T20 NPC-to-quest relation remains positive only with exact native identity/link; T22 never treats correlated inventory deltas as proof of where an item came from. For each undecidable field, Core must keep UNKNOWN and not promote summaries or absent markers to positives.

**Receiver contract:** `examples/receiver.py --game-version 2.51 --native-handoff --native-witness` is a standalone *review* receiver; it supports both 0.1 and 0.2 explicitly. Missing `--native-witness` rejects 0.2. It validates strict payload/provenance keys, matching TCP producer session, 0.3 row validation and replay (generation, contiguous sequence, elapsed, cross-event links, source gaps, negative statuses), `source<=emitted<=ingress` and <6 s *ingress* bound. Current direct 0.2 sources also require source-age <6 s. Deferred stash chunks may carry older source UTC without disconnect; their source-age at final assembly determines review freshness (not product admission). Event timestamps are **only upper bounds** and can never count as source-fresh state. Only bounded metadata/counters, no raw candidate values, are retained by this example. The exact preexisting NativeStreamHost/StashReplay remains the place for any richer atomic consumer. Core independently owns its ObservationTCPServer, OS peer/transport binding, admission, RunState, expiry/revocation, semantics and advice; the producer does not grant LIVE status.

**Renewal and cost:** nominal 0.5 s main poll does NOT mean 0.5 s per equipment item, progression, manual map, Journal root, selected map, event callback, or stash. Item readback cycles pre-existing equipment slots; progression rotates among scheduled jobs; stash is read at its pre-existing >=30 s cadence then chunked. Source-age <6 s is a *necessary* freshness test, NOT a guarantee that every field is available continuously. The delta only adds optional UTC sampling before existing direct reads / at callback entry / before one stash read, without any native getters, additional streaming service, or raised 24-row/s budget. Extra timestamp overhead and source ABI/quality/FPS remain physically **UNVERIFIED**. New native 2.51 integrated evidence, OS-peer composition, Core 0.2 intake and product completeness require separately authorized integrated validation.

**Offline regressions:** `py -3.11 -B -m unittest discover -s . -p 'test_*.py' -q` under `examples`, including `test_native_witness.py` with LuaJIT2.1 `lupa.luajit21` source execution, exact 0.1 receiver regression, mixed-version and timestamp forgery rejection, callback upper bound, item source read bound, stash atomicity and deliberate deferred-source expiry. No physical game file or private data is part of the packages.

## Native handoff 0.3

0.3 is **opt-in review only**. Default files do not activate it. Enable `native_product_witness_0_3` only with the existing `native_product_witness_0_2` and `native_product_handoff_0_1` qualified profile; its existing requirements still apply. The selected `NATIVE_CANDIDATE_HANDOFF` envelope and its provenance both declare `0.3`. TCP, peer ownership, row budget, and independent Core admission remain separate. The sealed 0.1 and 0.2 envelopes remain valid for their original inputs; 0.1 or 0.2 alone must reject 0.3 instead of interpreting its additional payload.

### Progression and source time

The existing `cp25-native-candidate/0.3` row schema and diagnostic stream are not supplanted. For `PROGRESSION` in the envelope 0.3, the separately typed `progression_stats` identifies `gameStatsSystem.GetStatValue` and carries two independent availability fields `level` and `street_cred`. Each is either `{"availability":"UNKNOWN"}` or `{"availability":"OBSERVED","value":N}`, with exact integer domains 1–100 and 0–100 respectively. Missing, invalid, nonintegral or unbounded values stay unknown. Legacy perk completeness does not attest or invalidate an otherwise qualified independent stat. The pre-read UTC bound covers the actual read, never queue drain or callback time. No XP inference, setters, or general claims about character progression.

Use `python examples/receiver.py --game-version 2.51 --native-handoff --native-witness --native-witness-03`
to try the reference receiver. Signature and fixture checks do not certify every in-game field.

## Experimental native handoff 0.4

Cumulative opt-in, OFF by default. Outer handoff/provenance version is `0.4`, inner row and BASE/TCP are unchanged. No live mode switch. Peer binding, semantic expiry and product admission still belong to the consumer. This producer and the reference receiver do not make product facts.

`residual_witness` is a sibling of `row`, not a new observation type. Its exact routes and data are checked in `examples/residual_*.py` (source ZIP). The common exact fields are `kind, source, status, data`, one fractional UTC witness, and a reason only for a typed nonpositive result. A fresh synchronous read shares the carrier's pre-read UTC; a deferred camera read carries its own lower bound and exact completion link. For a qualified scan the separate read is at or after the callback bound. A shard event carries the same upper bound as the original callback, never a state-read time. Missing/unavailable/partial cannot be promoted. The reference receiver validates these as review metadata only, without adding facts.

| Carrier | Residual witness |
| --- | --- |
| PROGRESSION | V_STATS |
| TAROT_COLLECTION | ACTIVE_QUEST_CENSUS (independent active-only GetQuests) |
| POLICE_PHASE | POLICE_LOCATION_KNOWLEDGE (raw unaware Boolean) |
| STATUS_EFFECTS | PLAYER_BURNING (only if the ordinary list is unavailable/incomplete) |
| SCANNED_TARGET / DEVICE_READBACK | CAMERA_ID_STATE_READBACK |
| SHARD_STATE | SHARD_ANIMATION_EVENT |

Forward hints can prioritize fresh reads of existing sources under the same budget; never resend an old cached value as a fresh read. Existing ring, budget barriers, time basis, BASE fence, loss accounting and independent consumer policy still apply.

See [INSTALL.md](INSTALL.md) for matching producer and receiver options and
[RELEASE.md](RELEASE.md) for the limits of the in-game evidence.

## Optional progression renewal

The optional progression_renewal_0_1 switch defaults to false when omitted. Set it only for a compatible 2.51 producer and native wrapper 0.4. The row contract remains cp25-native-candidate/0.3 and the TCP schema stays 0.03. Unchanged values can now be offered on a new sample. Check both fields independently and validate timestamps, gaps, session and menu state. Every additional report consumes row budget. Under pressure a gap can occur. No fixed latency is guaranteed. To disable renewal, omit the key or set it to false before startup.
