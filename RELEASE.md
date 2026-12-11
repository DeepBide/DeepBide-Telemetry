# DeepBide-Telemetry 1.3.0-rc.1 — experimental prerelease notes

New opt-in acknowledged inventory renewal/unavailability; initial/recovery
full snapshot, existing delta, compact unchanged receipt and bounded
atomic chain. Default off, same native poll and no periodic full snapshot.
The acknowledged inventory parent has scoped physical transport evidence
(25/25 reconciled inventory operations on 30 November 2026). The new
nearby-only NCPD 0.2 delta has scoped native receipt on 2.51, not independent positive nearby qualification.
It reuses the historical independently identified POI with root zero;
no current activity or terminal inference. Default false, no additional
service, dependency, save access or broad Journal enumeration. The following 1.2.0 notes are historical retained
evidence for that exact parent, not certification of this candidate.

## CP2.51 native qualification (12 December 2026)

Cumulative 1.3.0 candidate retains the exact 8f693799 runtime and all contracts. Manifest now pins a separate CP2.51 experimental pairing (RedSocket 0.5.3-rc.1, CET 1.39.0, RED4ext f4e4ea7). Wrapper API unchanged. Exact GOG 2.51 session: 2,030 accepted observations, 165 heartbeats, 28 inventory ACK (4 snapshots, 13 deltas, 11 unchanged), 8 NCPD contract frames, no recorded frame rejection, normal plugin cleanup and unload. Positive NCPD proximity, participation and completion not independently verified. Two other socket connection warnings while a second receiver was absent, exact attribution unrecorded. No FPS/soak or full application qualification. Historical 2.5 evidence retained. No private data or host cache bundled.

## Retained v1.2.0 release notes

Qualification prepared on 28 November 2026. The source branch and
reproducible packages are not by themselves a published release;
distribution status is determined by the official GitHub Releases page.

## What changes since 1.0.0

- Optional genuine current-context renewal of menu, objective, quest
  and combat at nominal 0.5 s in expanded gameplay.
- Optional causal BASE provenance after a native budget-loss barrier;
  recovery of current context is separate from the lost native history.
- Source-only Python reader with a bounded, rotation-aware CET follow
  mode, using existing native validation and explicit loss accounting.
- Optional WORLD_TIME: world hour/minute/day, absolute native world
  seconds and independent optional playthrough counter, signed changes
  and explicit invalidation.
- Optional fractional source UTC from CET's existing SQLite VFS clock
  before genuine critical reads, with conservative whole-second fallback.
- Updated standalone receiver, tests, protocol, install and reproducible
  package manifests; unchanged schema 0.03 and RedSocket 0.5.2 dependency.

These are the cumulative, reviewed developments of the unpublished
1.1.0 and subsequent 1.2.0 branches. No separate 1.1.0 release is needed.
The old version remains available. Defaults stay disabled; see INSTALL.md
for configuration and compatibility. No HUD, assistant, cloud, game
control, new third-party binary or private database is required.

## Qualification

The five Lua files and disabled config template are byte-identical to
the exact physically exercised runtime commit
`82a5ea5bb9fbb9995f1f8b0a1633e1d421c60b24`. Its runtime-tree SHA-256 is
`91c7e3da30bc6d3ac0f1757182e0bde388e274dc5b08599508401d92d8a35d73`.

The final attended trial received 1,478 TCP observations without
rejection, 163 WORLD_TIME (158 observed with fractional timestamps and
5 unavailable), one opened and closed TCP connection, and 232 native
rows with a recorded normal lifecycle close and no recorded source
gap or dropped-event indicator. 15 native rows retained UNKNOWN.
All 158 observed clock rows included day, hour/minute/second, world
seconds and the optional native playthrough counter. Scoped transport
and availability are established, not independent verification of
every native value or its meaning in all gameplay states. A time-window
hint in the consuming application completed normally.

Clock source-to-capture ages in this trial: median 0.341 s, p95 0.604 s,
maximum 0.715 s; zero of 157 consecutive observed pairs exceeded the
2 s source deadline before the next capture (earlier whole-second
trial: 188/408 adjacent observed pairs). This comparison is not a
controlled benchmark, a guarantee of latency or an attribution of all
delay to the producer. No new FPS or soak test was performed.

Earlier integrated context recovery, v1.0.0 baseline/expanded,
Journal/live-target, reconnect/reload and native observation family
evidence are retained at their tested scopes. The public rotation
follower has filesystem and previously recorded-row offline
qualification; physical verification of a private collector does not
prove that public reader path. Earlier and current synthetic tests
cover defaults, invalid config, loss handling, world boundaries,
timestamp fallback and consumer behavior. See README.md for details.

Not certified: independent clock HUD comparison, time-skip/sleep
cause, exact playthrough counter semantics or persistence, universal
save reload identity, every optional combination, acquisition/mission
causality, universal lossless delivery, FPS, other game/dependency
versions and non-Windows platforms. Unknown remains unknown. No
consumer application or HUD/voice feature is a dependency or implied
by this mod's qualification.

## Installable and source archives

Use the matching canonical mod and source ZIPs and their maintainer-
provided SHA-256 checksums. Source-only Python examples/tests are not
installed with the mod. Original dependency/license notices remain
in their separately installed official distributions; LICENSE and
THIRD_PARTY.md are included in both archives. Repository-only branding
images are intentionally excluded from the archive allowlists.

From the extracted canonical source, run:

```shell
python -B -m unittest discover -s examples -p "test_*.py"
python -B tools/pack.py
python -B tools/pack.py --output new-mod.zip
```

To reproduce the canonical source archive, from its extracted root:

```shell
python -B -c "from pathlib import Path; from tools import pack; files,_=pack.verified_source(Path('.')); raw,_=pack.archive(files); f=Path('new-source.zip'); f.open('xb').write(raw)"
```

Both output paths must be new. Compare hashes and the runtime tree;
automatic GitHub archive metadata differs. Do not use a later mutable
main checkout as the canonical artifact identity.

## Acknowledgments

Sincere thanks to Louis Poirier (rayshader) and the RedSocket community,
yamashi and CET contributors, Octavian Dima and RED4ext/SDK maintainers,
jac3km4 and the redscript team, NativeDB/REDmodding, Pavel Siberx and
RedLib/cet-kit contributors, Christopher Kohlhoff and Asio, Daniil
Goncharov and nameof, AMD D3D12 Memory Allocator contributors, rxi,
SQLite contributors, Tiago Dionizio and Doug Currie (LuaSQLite3),
Lua/LuaJIT, Python, Lupa, Microsoft's toolchain team, CD Projekt Red,
and the wider modding community. See THIRD_PARTY.md for official sources
and license scope. We do not imply their endorsement or affiliation.
This is human-led development with substantial AI assistance.
