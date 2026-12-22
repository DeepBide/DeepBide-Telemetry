# DeepBide Telemetry 2.0.0

Local telemetry for Cyberpunk 2077 2.51 on Windows x64. Keep your existing configuration and receiver when upgrading from 1.3.0.

- **DeepBide-Telemetry-2.0.0-mod.zip** contains the game files. Copy only the bin subtree. Collection stays off until configured.
- **DeepBide-Telemetry-2.0.0-sdk.zip** is optional for Python 3.11 developers. Applications can prepare settings, select event families and buffer slow consumers. Keep the SDK outside the game.
- **DeepBide-Telemetry-2.0.0-source.zip** includes both, the reference receiver, offline tests and build tools. Check the named downloads against SHA256SUMS.txt.

Install [RedSocket 0.5.3](https://github.com/DeepBide/DeepBide-RedSocket/releases/tag/v0.5.3), [CET 1.39.2](https://github.com/maximegmd/CyberEngineTweaks/releases/tag/v1.39.2), [RED4ext 1.32.1](https://github.com/WopsS/RED4ext/releases/tag/v1.32.1) and [redscript 0.5.32](https://github.com/jac3km4/redscript/releases/tag/v0.5.32) separately. Follow [installation and migration](https://github.com/DeepBide/DeepBide-Telemetry/blob/v2.0.0/INSTALL.md). For Cyberpunk 2.5 keep Telemetry 1.2.0 with RedSocket 0.5.2.

The optional progression renewal flag supplies newly sampled level and street cred even when values stay unchanged. It requires the complete native 0.4 profile on 2.51. TCP 0.03 and the inner cp25-native-candidate/0.3 contract remain unchanged. Review [the protocol](https://github.com/DeepBide/DeepBide-Telemetry/blob/v2.0.0/PROTOCOL.md) before enabling advanced features.

## Validation and limits

An attended GOG 2.51 session with the same Lua and SDK code accepted 1,753 messages, including 16 paired level and street cred samples with 15 renewals. Separate offline tests compared 4,026 frames across four existing profiles and exercised local TCP reconnects and simulated producer callbacks. Physical reconnection and frame-rate impact remain unverified. No minimum reporting frequency is guaranteed. Native handoff remains experimental. Use trusted loopback clients only and protect local diagnostic logs.

## Developer resources

[SDK guide](sdk/README.md) · [Wire format](PROTOCOL.md) · [Changes](CHANGELOG.md) · [Credits and third-party notices](THIRD_PARTY.md) · [MIT license](LICENSE)

From the source root, run python -B -m unittest discover -s examples and python -B -m unittest discover -s sdk. Some producer tests require Lupa with LuaJIT. Use python -B tools/pack.py --output mod.zip to reproduce the game archive and python -B tools/pack.py --sdk-output sdk.zip for the SDK. Use new output paths. The canonical source ZIP excludes repository automation.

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

## Reference for existing 1.3.0 consumers

The following overview and reader documentation describe the original profiles. For the new SDK, renewal, packaging and evidence use the 2.0.0 guides above. [Archived 1.3.0 guide](https://github.com/DeepBide/DeepBide-Telemetry/tree/v1.3.0)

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
local CET log stream. An experimental native handoff can also carry them over TCP when explicitly enabled. Optional
Journal and live-target TCP contracts are also supported. Version 1.2.0 includes
an opt-in current-context renewal contract for consumers that need fresh
unchanged gameplay readings. See PROTOCOL.md for scoped meaning, explicit
availability and freshness rules. Optional world time, fractional source UTC,
BASE recovery provenance and the rotation-aware source-only reader are included.
This mod does not play the game, write saves, give advice or display a HUD.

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
