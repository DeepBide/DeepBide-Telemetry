# DeepBide-Telemetry for Cyberpunk 2077

**v1.3.0-rc.1 experimental prerelease · MIT · Windows x64**

Historical v1.2.0 qualification prepared on 28 November 2026. The new
1.3.0 inventory parent has scoped physical transport evidence; this further
NCPD nearby-only delta has scoped native contract receipt on 2.51; positive nearby semantics were not recorded. See [RELEASE.md](RELEASE.md)
for the cumulative changes and exact evidence scope; publication status is
shown on the official GitHub Releases page.

Read-only, opt-in game-state observations for local applications. Build your
own tools, companion applications, experiments or integrations using a
documented TCP JSONL protocol. No particular assistant, account, cloud
service, database or HUD is required.

## What it provides

The baseline profile observes position, life/health, combat, menu/loading,
active quest and tracked objective, current weapon, vehicle, district,
targeted entity, and player inventory snapshots/deltas. These are scoped
native reads, not a complete model of the game or proof of action causality.
Unchanged values may be deduplicated; silence does not imply absence.
See [PROTOCOL.md](PROTOCOL.md) for the exact schema 0.03, ACK contract and
freshness rules.

Both profiles are supported, opt-in and functional. Baseline is the default
when intentionally enabled. Expanded additionally observes scanning,
quickhacks, dialogues, interactions, Journal, map, shards, Relic, tarot,
status effects, fast travel, braindance, equipment, stash, police,
proximity, progression and vehicle witnesses. These rows are a separate
local CET log stream; they are not additional TCP observations. Optional
Journal and live-target TCP contracts are also supported. Version 1.2.0 includes
an opt-in current-context renewal contract for consumers that need fresh
unchanged gameplay readings. See PROTOCOL.md for scoped meaning, explicit
availability and freshness rules. Optional world time, fractional source UTC,
BASE recovery provenance and the rotation-aware source-only reader are included.
This mod does not play the game, write saves, give advice or display a HUD.

## CP2.51 experimental pairing (12 December 2026)

Use the explicit 2.51 diagnostic profile only with the separately prepared DeepBide-RedSocket 0.5.3-rc.1 candidate, CET 1.39.0 and RED4ext f4e4ea7 GitHub Actions artifact. Exact hashes are in dependency_profiles["2.51"] of the manifest. The CET wrapper API remains 0.5.2-rc.3 because its code and contract are unchanged; this is not the native DLL version or an attestation. Do not mix the 2.5 DLL. One scoped native 2.51 session validated startup, transport and shutdown. The following table and legacy dependency fields refer to the 2.5 parent only.

## Requirements — exact tested historical combination (2.5)

| Component | Version |
| --- | --- |
| Cyberpunk 2077, Windows x64 | 2.5 (file version 3.0.88.46235) |
| [Cyber Engine Tweaks](https://github.com/maximegmd/CyberEngineTweaks/releases/tag/v1.38.1) | 1.38.1 |
| [RED4ext](https://github.com/WopsS/RED4ext/releases/tag/v1.31.1) | 1.31.1 |
| [redscript](https://github.com/jac3km4/redscript/releases/tag/v0.5.32) | 0.5.32 |
| [DeepBide-RedSocket](https://github.com/DeepBide/DeepBide-RedSocket/releases/tag/v0.5.2) | 0.5.2 (RC3 runtime build) |
| [Microsoft Visual C++ v14 x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) | compatible runtime for the transport |
| [Python](https://www.python.org/) | 3.11+ only for the optional example and packer |

Install dependencies separately. This release does not bundle them.
Use the stable 0.5.2 transport mod ZIP (SHA-256
3ff795b8ab8e0e3d56912955349c07a47e7112e056be6128f22e8a15c4e4fbb3). It contains the same four runtime files as 0.5.2-rc.3.
Its tested DLL SHA-256 is
40c76ec43cf56f16ca40d7441e8bdd108d1794b4d52cca00110b57328ec9a245.
Verify all four transport runtime files against its release manifest.
The original RedSocket and arbitrary other versions are not interchangeable.
A matching wrapper version string is not proof of DLL identity.

## Install and run locally

1. Close the game and launcher. Back up your existing mod files/configuration
   and follow the RedSocket release instructions. Never load two versions of
   the same transport or two competing telemetry producers at once.
2. Extract the mod ZIP separately and copy its **bin/** tree into the game
   root. The target is
   `bin/x64/plugins/cyber_engine_tweaks/mods/DeepBideTelemetry/`.
   Keep the release manifest and documents outside the game directory.
   Do not overwrite unrelated files. The example receiver is in the
   separate source archive, not in the installable mod ZIP.
3. Choose an unused IPv4 loopback port (default 20770). Extract the source
   ZIP and start the included local example from its root:
   `python examples/receiver.py --port 20770 --game-version 2.51`.
   It listens on 127.0.0.1 only, accepts a single connection at a time, keeps
   temporary state in memory and prints aggregate counts when a connection
   ends. Stop it with Ctrl+C. If the port is in use, use another port and set
   the same value in the configuration; never stop an unrelated service.
4. In the installed mod directory, copy config.example.json to config.json.
   Set game_version to "2.51" for this pairing (the template defaults to 2.5). The template is disabled by default. Replace both UUID placeholders with
   valid canonical lowercase UUIDs; choose a persistent local user label and
   a logical run label (PowerShell: `[guid]::NewGuid().ToString()`, twice).
   These are local correlation IDs, not credentials. Keep host 127.0.0.1,
   native_candidate_profile "baseline" and optional flags false for the
    baseline profile. For the advanced profile, set native_candidate_profile
    to "expanded". The final attended advanced test also set
    journal_verification_0_1 and target_live_contract_0_1 to true and
    target_renewal_seconds to 1.0. Keep the remaining timing defaults. Set
   native_candidate_25 to true only when ready to share observations with
   your trusted local receiver. No active config.json is shipped.
5. Start Cyberpunk normally and load a game. The example acknowledges valid
   frames. It is a developer demonstration, not a dashboard or certified
   consumer. Its default receive-age TTL is ten seconds, independently of
   the sender's poll interval; an unchanged fact can legitimately expire.
   See PROTOCOL.md to build your own consumer. Use port values 1-65535 and
   supported optional timing values 0.1-300 seconds. Arbitrary settings
   have not been physically qualified.

To disable, close the game and set native_candidate_25 to false (or remove
the active configuration). To uninstall, close the game and launcher,
stop only your own receiver, remove only the DeepBideTelemetry directory,
and restore your prior backups if needed. Remove RedSocket separately only
if no other installed mod needs it, following its own instructions.

### Optional nearby NCPD marker (1.3.0 candidate)

Enable `ncpd_poi_nearby_0_2=true` only with the expanded current-context
profile and a reviewed compatible consumer (`--ncpd-nearby` in the reference
example). A nonzero discovered POI identity is independent of an optional
quest root. At most one bounded World marker array every four seconds; no
Map fallback, no extra service. NEARBY is not CURRENT or completed.
See PROTOCOL.md for limits and expiry. Default false. Native contract receipt verified; positive nearby semantics not independently observed.

### Optional acknowledged inventory renewal (1.3.0 candidate)

Set `inventory_current_0_1=true` only with a consumer that implements the
new atomic inventory ACK contract. It reuses the existing 2-second native
inventory read, sends the initial/recovery full snapshot and normal deltas,
and sends a compact equality witness at nominal 10-second intervals if
unchanged. No additional native list read, full-state hash or periodic full
snapshot. Invalid reads revoke the scope, not imply missing possessions.
The new reference receiver supports `--inventory-current`; older consumers
must keep the flag false. See PROTOCOL.md for chain and expiry details.
The 2.51 trial validated 28 inventory acknowledgements; no new FPS or endurance qualification.

### Opt-in current-context renewal (1.2.0)

For a consumer that expires unchanged context quickly, configure the following
in the active config.json, keeping the required local identity, game/schema,
host/port and other settings from the template:

```json
{
  "native_candidate_25": true,
  "native_candidate_profile": "expanded",
  "poll_interval_seconds": 0.5,
  "context_renewal_0_1": true,
  "native_budget_fence_0_1": true,
  "world_time_0_1": true,
  "source_utc_fractional_0_1": true,
  "journal_verification_0_1": false,
  "target_live_contract_0_1": false
}
```

This is the optional expanded configuration fragment exercised in the final
attended trial, not a complete configuration file. Each new flag is false
by default; omission is equivalent to false. Enable only the features your
consumer explicitly supports. WORLD_TIME is a new optional TCP type; older
consumers must not enable it without admission. Fractional UTC requires a
compatible timestamp parser. The budget fence requires context renewal.
See [INSTALL.md](INSTALL.md) for safe upgrade, profile and verification steps. The enabled option
requires expanded and a 0.5-second poll (omitting the poll uses 0.5).
Invalid combinations are rejected before socket creation or registration.
Keep Journal and target-live options at your consumer's supported settings;
the existing Journal verification contract can also coexist with renewal.

During positively witnessed gameplay, the option renews MENU_STATE,
COMBAT_STATE, ACTIVE_QUEST and ACTIVE_OBJECTIVE from genuine current reads,
even when the values are unchanged, at a nominal 0.5-second cadence. It
does not relabel cached values, change schema 0.03, expand a consumer's TTL,
or claim a maximum delivery interval. At most one renewal per type per
eligible poll (nominally up to eight observations/s across these four).
Normal changes, other observations and heartbeat retain their own behavior.
No catch-up burst after a stall. Unknown or failed reads are not refreshed;
ordinary menus, loading and disconnected epochs do not receive the new
periodic gameplay renewal. Combat=true is still a real observation, not
permission to intervene. See [PROTOCOL.md](PROTOCOL.md#opt-in-current-context-renewal-01)
for the safety boundaries and receiver responsibilities.

## Privacy and security

When enabled, baseline sends game-state observations to the configured
IPv4 loopback receiver; non-loopback destinations are refused. Observations
can contain game text, quest/objective hashes, item/entity identifiers,
inventory, world coordinates, timestamps and local UUIDs. The included
example does not transmit them elsewhere or persist raw frames. It retains
bounded in-memory state; another receiver can have different behavior.
There is no TLS or peer authentication. Any local process may impersonate
a peer; do not expose, tunnel or forward the port to untrusted parties.
Do not use for sensitive personal data or security-critical decisions.

CET and its dependencies can create ordinary logs and local framework files.
The expanded profile writes additional CANDIDATE_JSON rows to
local CET logs and may expose detailed gameplay information. Do not publish
raw logs, configs, identifiers, saves, screenshots or game data. Do not
interpret a heartbeat as proof of fresh world state. UNKNOWN/UNAVAILABLE
are not ABSENT. The producer has no built-in remote analytics service,
updater or game-control command interface.

## Evidence and limitations

### Development and validation history

This release is the culmination of months of iterative development and
validation, not the result of a single short gameplay test. Throughout
development we performed hundreds of automated test-case executions and
regression checks, including repeated runs against successive revisions,
as well as hands-on in-game investigations, integration tests, controlled
connection failures, independent source reviews, and corrections followed
by targeted retesting. For example, selected earlier regression runs
recorded 144/144, 101/101 and 135/135 passing checks. These counts describe
test executions, not a count of unique test cases or gameplay sessions.

Earlier in-game investigation covered selected scenarios in 20 families
of telemetry observations, with two further advanced investigations closed
within their defined scope. The final release qualification runs described
below are representative checks of the exact v1.0.0 runtime files,
building on that longer body of evidence. Earlier tests covered the
revisions and scenarios exercised at the time; they do not imply universal
coverage of every game state.

### v1.0.0 final release qualification (historical evidence)

On 26 November 2026, the exact four Lua files in v1.0.0 were tested
in a short, attended real gameplay session with the above transport/runtime
and enabled baseline configuration (local trial UUIDs). A receiver using
the included reference consumer accepted 673 frames: 518 observations and
155 heartbeats, zero rejections/invalid frames/transport errors. A controlled
EOF recovered in 5 seconds with a new producer epoch and complete inventory
baseline while a separate HUD connection remained bound. An ordinary save
reload changed transport epochs, revoked old world facts and recovered a
fresh world/inventory baseline. Normal shutdown unloaded the transport;
test installation was restored. The trial used a 300-second consumer TTL,
not the example default. This is scoped protocol/lifecycle evidence, not an
independent audit of every native value, HUD pixel proof, or an FPS/soak test.

The same four Lua files and the same RedSocket runtime were also tested
in an approximately 13-minute attended gameplay session on 26 November,
with expanded enabled and the optional Journal/target contracts active.
The bounded receiver accepted 1,682 frames (1,329 observations, 353
heartbeats), with no invalid frames, rejections or transport errors during
reception. Controlled EOF recovered in 5.032 seconds; ordinary reload
revoked the old world state and recovered inventory and Journal baselines
in fresh connection epochs. The separate HUD route answered five binding
challenges (not visual HUD verification). Ordinary terminal cleanup and
loader unload were observed after the receiver's bounded window ended;
eight subsequent connection-failure warnings were expected with no receiver.

The two protected capture segments and retained rotated CET logs were
reconciled after exit: 1,545 native records, three opened and closed
generations, no missing sequence numbers or conflicting duplicates. The
standalone reader and original replay accepted those records; 40 complete
93-perk reads and 11 complete stash snapshots were observed. Seven
unoffered references were explicitly reported on the controlled disconnect;
two stash snapshots were interrupted at lifecycle boundaries. The overall
reader correctly reports an incomplete capture when source loss is present;
later generations closed without reported loss. This does not establish
continuous live capture, lossless delivery, or the correctness of every
possible native value.

Existing ingame family validation and independent source review with
remediation were retained. Nine focused LuaJIT integration cases and the
standalone base/expanded tests support this release. An earlier attended
75-second-per-profile A/B on a prior revision observed 144.49 vs 146.78
mean displayed FPS (baseline vs expanded). One comparison does not establish
a general performance effect. The final build's new FPS capture did not
run because of measurement-tool errors; no final-build FPS or soak claim
is made. Other game versions, arbitrary dependency combinations and
non-Windows systems are outside the tested scope. No acquisition causality,
exact weapon-wall binding or universal consumer/advice guarantee.

### v1.2.0 cumulative qualification (scoped)

Version 1.2.0 collects the previously unpublished 1.1.0 work, the world
clock and fractional UTC in one distribution. The final six runtime
members (five Lua files and the disabled template) are byte-identical
to the producer used in the attended 28 November 2026 final trial,
commit `82a5ea5bb9fbb9995f1f8b0a1633e1d421c60b24`.

| Capability | Evidence and limits |
| --- | --- |
| Baseline/expanded, Journal and live-target | Historical v1.0.0 attended evidence above; not every optional combination re-exercised in 1.2.0 |
| Current context renewal and native budget fence | Earlier integrated trial of the cumulative budget-fence runtime: 4/4 requests completed, 3 BASE recoveries, 6 real barriers and 43 reported loss indicators; 96/99 complete assemblies. Native capture remained incomplete; no claim of recovered lost events |
| Native WORLD_TIME and fractional UTC | Final attended trial: 1,478 accepted TCP observations, 0 rejected, one connection opened and closed; 163 clock rows (158 observed with fractional UTC, 5 unavailable). Day, hour, minute, second, absolute world seconds and playthrough counter present in all 158 positives. No sequence gaps reported |
| Expanded stream in final trial | 232 rows accepted by the standalone reader on readback, one opened/closed generation, GAMEPLAY_END, no SOURCE_GAP or reported dropped events; 15 UNKNOWN rows preserved |
| Source-only CET rotation follower | Offline filesystem tests and reconstruction of 449 previously recorded rows across a synthetic 5 MiB rotation; one unread archive row recovered, no rejects, 16 UNKNOWN and interrupted stash preserved. Earlier integrated private collector observed a verified rotation; not a physical certification of the public Python follower |
| World clock interpretation | Signed changes, rollover, invalidation and optional skip callback tested offline. No independent HUD clock comparison, sleep/skip causal proof, playthrough persistence/semantics or unique save-reload attribution established |
| Freshness | Final observed clock source-to-capture median 0.341 s, p95 0.604 s, max 0.715 s; 0/157 adjacent observed pairs expired before the next capture under the 2 s source deadline. Earlier whole-second trial: 188/408. Non-controlled comparison, not a universal latency bound or pure network latency |

The final trial used the documented expanded opt-in configuration with
Journal and live-target extensions disabled. The independent application
successfully used the clock in a time-window hint; this does not certify
any application, door state, mission completion or advice policy.
No new FPS, frame-time or soak measurements were made for 1.2.0.
Preserve the earlier performance evidence only for its tested revisions.
No other game version, platform or dependency combination is certified.

Historical offline regression evidence includes 20 LuaJIT executions for
the budget-fence work, 12 clock-specific and 9 fractional-UTC checks
against exact producer revisions, and a synthetic TCP check of fractional
timestamps with the integration receiver. These are test executions,
not unique cases or additional physical sessions. All previously qualified
runtime behaviors, opt-in defaults and failure boundaries are retained.
See [RELEASE.md](RELEASE.md) for the package scope and outstanding limits.

### Optional world clock

WORLD_TIME provides current hour/minute, native day, absolute world
seconds when available and a separate optional playthrough counter.
It uses existing UI/world/connection lifecycle and TCP ACK path, at a
nominal 1 s cadence, without modifying game clocks or saves. The world
counter includes initial offsets and jumps; it is not elapsed playtime.
The optional skip-finish callback is a witness, never cause attribution.
Missing, unavailable or stale values must not be treated as current.
See PROTOCOL.md for exact ranges, continuity and negative observations.

### Optional fractional source UTC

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
scoped actual CET evidence from the final attended trial above. No
universal timing, accuracy, FPS or cancellation-free guarantee follows.

## Verify and reproduce

The source ZIP contains canonical editable Lua, the Python reference
receiver, expanded reader with CET follow, tests, documentation and a
standard-library packer. The source and
mod manifests pin file hashes, the runtime tree and the five Lua file hashes.
This repository's main-branch README may receive documentation-only updates
after a release. For exact verification and reproduction, use the canonical
source ZIP from the matching release or its frozen version tag, not a later
main-branch checkout. Repository-only branding assets are not part of the
canonical source or mod manifest.
From the extracted source root:

- `python -B examples/test_receiver.py` — base synthetic tests.
- `python -B examples/test_expanded_reader.py` — expanded synthetic tests.
- `python -B examples/test_cet_follow.py` — rotation, privacy and continuity tests.
- `python -B examples/test_world_time.py` — optional world clock, ranges, sequence, invalidation and TTL.
- `python -B -m unittest discover -s examples -p "test_*.py"` — all standalone tests.
- `python -B tools/pack.py` — verify exact release source.
- `python -B tools/pack.py --output path/to/new-mod.zip` — reproduce
  the exact mod-layout ZIP (output must not already exist).

The packer rejects changed/noncanonical bytes rather than silently fixing
them. Modified source requires its own manifest/version. GitHub-generated
ZIPs have different archive metadata; compare the provided release ZIP
checksums. This is not a cryptographic signature or malware certification.

## Independent expanded reader

The expanded profile emits the documented local structured stream. The
source archive includes `examples/expanded_reader.py`,
`examples/expanded_contract.py` and `examples/cet_follow.py`, using the
existing native validation/replay, stash reassembly and verified rotation
cursor, with no private cache or assistant dependency. Python 3.11+,
standard library only; these tools run outside the game and are not
installed with the mod ZIP.

Read a completed capture:

```shell
python -B examples/expanded_reader.py capture.jsonl
python -B examples/expanded_reader.py "path/to/scripting.log" --format cet
```

Follow future expanded-profile observations, including normal CET log
rotation (new in 1.2.0):

```shell
python -B examples/expanded_reader.py "path/to/scripting.log" --follow --max-seconds 900
python -B examples/expanded_reader.py "path/to/scripting.log" --follow --until-stop
```

Choose one command. The second follows until Ctrl+C; input, row and line
limits remain active. The first defaults to 900 seconds, configurable
from 1 to 3600. Polling defaults to 0.5 seconds (0.05 to 2 seconds).
Start before a fresh SESSION opening, preferably with the CET log already
present. Existing bytes are not imported. A replacement before opening
rebases at the observed EOF and requires a subsequent registration and
fresh opening; restart/rearm if no such opening occurs. Never alter the
game or log files merely to force the reader to accept a session.

The optional mode recovers the unread tail of the immediately preceding
`scripting.1.log` only when its file identity, consumed prefix hash,
tail and stable boundary match. It accepts the successor only under the
existing sequence/generation rules. No stitching across partial files,
guessing across missed rotations, or accepting copied history as live facts.
If continuity cannot be verified, the follower stops and reports
`LOST_AFTER_OPEN` (or `UNVERIFIED_BEFORE_OPEN`); the consumer must revoke
its derived context. A verified rotation is `ROTATION_VERIFIED_SCOPE`.
See PROTOCOL.md for exact limits.

Both CLI modes print only aggregate JSON; no capture writes or network
calls. Exit 0 indicates a closed capture with no recorded integrity loss
within the observed scope; exit 2 indicates incomplete/unverified input.
The importable `ExpandedReader.accept` / `accept_json` API remains
available for offline data. For an application following CET, import
`follow_cet` from `expanded_reader` (with the examples directory on
the Python import path) and supply `on_row`:

```python
from expanded_reader import follow_cet

def consume(row):
    # Application-owned handling of a validated observation.
    # UNKNOWN/UNAVAILABLE and lifecycle/gap rows retain their meaning.
    pass

summary = follow_cet("path/to/scripting.log", on_row=consume,
                     max_seconds=900)
```

A caller can also pass a cooperative `stop_requested` callable; an
explicit `max_seconds=None` supports supervised until-stop. The reader
does not persist or publish raw rows, and callers own retention/privacy.
It verifies bounded continuity at the observed file/contract level, not
the identity of a running game or resistance to deliberate log tampering.
Do not interpret a closed capture or validated callback as product-level
facts, a complete set of sensors, or a universal freshness guarantee.
Reference offers, UNKNOWN/UNAVAILABLE, explicit loss indicators and
interrupted stash snapshots remain separate. Keep each capture in its
own chronological scope; never concatenate unrelated or rotated logs
and present a post-exit replay as a continuous live witness.

## License and acknowledgments

MIT for our original code and documentation; see [LICENSE](LICENSE).
Third-party dependencies are installed separately and retain their own
licenses. See [THIRD_PARTY.md](THIRD_PARTY.md) for the pinned dependency
inventory, scope and references.

Our sincere thanks to Louis Poirier (rayshader), yamashi and the CET
community, Octavian Dima and RED4ext/SDK contributors, jac3km4 and the
redscript team, NativeDB, Pavel Siberx and the RedLib/cet-kit community,
Christopher Kohlhoff and Asio, Daniil Goncharov and nameof, the AMD D3D12
Memory Allocator contributors, rxi, Python, LuaJIT, Lupa, Microsoft,
SQLite, Tiago Dionizio and Doug Currie (LuaSQLite3),
CD Projekt Red and the wider Cyberpunk modding community. Their work made
this independent project possible. No affiliation or endorsement is implied.

Development and documentation involved substantial generative AI assistance
under human-led design, review and testing. This mod is the result of months
of sustained human effort, careful engineering and close supervision
throughout the development process. Its maintainer defined the requirements
and scope, guided the technical decisions, reviewed the work at each stage,
carried out hands-on in-game tests, assessed the evidence, and made the final
acceptance decisions.

AI was a valuable collaborator in implementation, analysis and documentation,
not a substitute for that human responsibility. DeepBide-Telemetry was not
created from a single prompt: it grew through repeated investigation,
iteration, correction and verification until the result met the intended
requirements within the documented scope.
