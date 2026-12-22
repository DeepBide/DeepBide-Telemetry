# 2.0.0 (2026-12-22)

- Separate optional Python 3.11 SDK with programmatic configuration, validated family selection and bounded buffering.
- Optional renewal for progression on CP 2.51 with wrapper 0.4. Disabled by default.
- Same wire schema and disabled example configuration as 1.3.0.

# DeepBide-Telemetry changelog

## 1.3.0 · 19 December 2026

- Added an explicit 2.51 profile for both endpoints and pinned RedSocket 0.5.3 with official dependencies.
- Added optional native handoff versions 0.1 through 0.4 on the existing local connection.
  Version 0.4 remains experimental. The embedded row contract stays at cp25-native-candidate/0.3.
- Added source-time bounds, progression and selective native observations with explicit availability.
- Added scoped in-game checks on 2.51 and expanded the reference receiver and regression tests.
- Optional NCPD nearby-only 0.2: independent nonzero POI identity with
  optional/absent root, bounded World poll and explicit invalidation;
  no current-activity or completion claim. Default false; offline only.
- Retain parent inventory scoped physical transport evidence, without
  treating it as validation of the new NCPD runtime.

- Optional acknowledged INVENTORY_UNCHANGED / INVENTORY_UNAVAILABLE,
  complete player multiset root and atomic delta chain, no repeated full
  snapshot or additional native list poll. Default false.
- Dedicated inventory ACK receipt after reconstruction; bounded source
  and receipt age, fail-closed lifecycle/recovery and strict compatibility.
- New standalone consumer tests and focused synthetic cost evidence.

## v1.2.0 — final candidate prepared 2026-11-28

- Optional fractional UTC source timestamps for renewed BASE and WORLD_TIME;
  use CET's existing SQLite VFS clock before the native read, default off,
  conservative fallback to whole seconds. No cadence, TTL, budget or wire
  shape change. Actual fractional timestamps received in the final
  attended trial; non-controlled latency comparison only.
- Optional WORLD_TIME 0.1: fresh world-clock hour/minute, native day,
  absolute seconds when available, independent optional playthrough
  counter; explicit unavailability and signed time changes.
- Bounded nominal one-second polling; reuse existing UI/game/transport
  readiness and reset boundaries. No setters or save access.
- Optional UI time-skip finish callback witness, no claimed sleep
  causality or unique save-reload identity. Existing 1.1.0 candidate
  and its runtime qualification evidence remain unchanged.
- Extend reference receiver with bounded validation, sequence,
  arithmetic, menu/loading revocation and 2 s maximum clock TTL.
  Old receivers need explicit admission before the producer flag is
  enabled. Final attended trial: 1,478 accepted TCP observations,
  163 WORLD_TIME (158 observed fractional, 5 unavailable), zero rejects,
  232 native rows with no recorded loss, one normal connection close.
  No independent H:M comparison or sleep/skip causality/FPS claim.

### Additional changes since v1.0.0 (unpublished 1.1.0 development)

- Add optional `context_renewal_0_1` for genuine current menu, combat, quest
  and objective readings at a nominal 0.5-second cadence in verified
  expanded-profile gameplay. Default false; schema 0.03 and other behavior
  unchanged with the option off.
- Preserve native equipment/stash modules, base TCP receiver and RedSocket
  0.5.2 dependency byte-for-byte; no new network destination or data family.
- Optional native budget fence 0.1 on genuine four-signal renewal; matching
  generation/barrier/poll provenance, no budget increase, no native loss
  erasure. Default false; existing wire and expanded row schemas retained.
- Add an optional standalone expanded CET log follower (`--follow`,
  `follow_cet`) with witnessed archive/sequence continuity, explicit
  loss reporting, bounded reads and no network or log writes. Existing
  offline capture API remains supported. Source archive only; no extra
  runtime file or Python installation needed for players.
- Focused offline delta validation: retained renewal tests, explicit
  configuration/default-off and Journal interoperability checks, plus
  receiver/replay crosscheck, rotation-specific Windows filesystem tests
  and 449-row offline reproduction. Prior physical evidence is retained; no
  universal performance claim. All these changes are delivered in 1.2.0;
  no separate 1.1.0 release was created. See README and PROTOCOL.

## v1.0.0 — 2026-11-26 (stable, historical)

- Official baseline and expanded profiles, with optional Journal and live-target contracts.
- Exact four Lua files and disabled template from v0.1.0-rc.1, no runtime changes.
- Standalone expanded reader, validator, replay and tests; no private database or assistant dependency.
- Attended physical validation of expanded + optional contracts, controlled EOF,
  reload, progression, stash, reference-gap accounting and ordinary shutdown.
- Requires the stable 0.5.2 RedSocket distribution (unchanged RC3 runtime).
- Earlier A/B evidence retained, no FPS claim for the final revision. See README
  for scoped evidence and limits. The historical pre-release entry follows.

## v0.1.0-rc.1 — 2026-11-26

First standalone pre-release candidate for Cyberpunk 2077 2.5.

- Read-only baseline observations, loopback TCP schema 0.03, correlated
  ACKs, bounded outstanding frames, inventory snapshot/delta recovery and
  explicit loading/disconnect invalidation.
- Exact DeepBide-RedSocket 0.5.2-rc.3 integration, individual socket
  ownership, bounded rebind after retirement and explicit send refusal.
- Standalone reference receiver, protocol guide, tests and reproducible
  source-to-mod packaging.
- Default configuration remains disabled; select baseline rather than
  expanded when intentionally enabling. No active local identities.
- All four Lua files are byte-identical to the physical baseline pairing
  tested on 26 November 2026. The template and documentation/package
  metadata changed, not the Lua implementation.
- Expanded diagnostics and optional stronger Journal/target extensions
  remain experimental; no extended soak, comparative FPS or other runtime
  compatibility guarantee. See README for evidence and privacy limits.
