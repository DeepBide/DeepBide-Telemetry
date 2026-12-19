# DeepBide-Telemetry 1.3.0 · 19 December 2026

## 1.3.0 stable · Cyberpunk 2077 2.51 on Windows x64

Use **[DeepBide-RedSocket 0.5.3](https://github.com/DeepBide/DeepBide-RedSocket/releases/tag/v0.5.3)** with the official
[CET 1.39.2](https://github.com/maximegmd/CyberEngineTweaks/releases/tag/v1.39.2),
[RED4ext 1.32.1](https://github.com/WopsS/RED4ext/releases/tag/v1.32.1) and
[redscript 0.5.32](https://github.com/jac3km4/redscript/releases/tag/v0.5.32) downloads.
Install dependencies separately. The transport requires a compatible Microsoft Visual C++ v14 x64 runtime.

**Set `"game_version": "2.51"` in your local config.json and start the example receiver with
`--game-version 2.51`.** The disabled template and receiver both default to 2.5.
For the older game use [Telemetry 1.2.0](https://github.com/DeepBide/DeepBide-Telemetry/releases/tag/v1.2.0)
and [RedSocket 0.5.2](https://github.com/DeepBide/DeepBide-RedSocket/releases/tag/v0.5.2).

## What changed

The local producer supports inventory snapshots, acknowledged deltas and compact unchanged
or unavailable reports. The optional NCPD observation describes a nearby marker only.
TCP schema 0.03 and the existing diagnostic log remain compatible within their documented profiles.
The experimental 0.4 handoff includes the earlier 0.1–0.3 options and carries
`cp25-native-candidate/0.3` rows. All advanced features default to off.
See [installation](INSTALL.md), [wire format](PROTOCOL.md) and [changes](CHANGELOG.md).

## In-game evidence and limits

The five Lua files and disabled template match the 1.3.0-rc.2 package used in two attended
Cyberpunk 2077 2.51 sessions on GOG Windows x64 (3.0.88.65183) on 19 December 2026.
The local diagnostic reader reconstructed the following results from the two separate sessions.

| Session | Valid native rows | Reported loss indicators | Capture |
| --- | ---: | ---: | --- |
| First | 976 | 2 | Incomplete, repeated reconnects |
| Second | 1,234 | 0 | One opening and one closing, no recorded loss |

The second capture included 15 completed stash snapshots and 31 completed perk reads.
The receiver saw inventory snapshots and unchanged reports. The record does not verify each
acknowledgement or every optional TCP frame. An initial timeout and an incomplete receiver
shutdown diagnostic are separate from diagnostic row integrity. The two sessions used different
receiver revisions. These results do not establish performance, zero loss, every 0.4 case or
all 22 observation families on 2.51. Consumers must independently check session, age and availability.

## Verify the release

Download the named mod and source ZIPs and SHA256SUMS.txt. The mod contains no active configuration.
From the unpacked canonical source run `python -B tools/pack.py` with Python 3.11+ to check the manifest.
Use `--output rebuilt.zip` with an unused path to reproduce the installable ZIP.
For offline regression tests use Python 3.11 with Lupa 2.8 and LuaJIT 2.1, then run
`python -B -m unittest discover -s examples` and
`python -B examples/test_capability_continuity.py --bind-package`.
The example receiver needs only the Python standard library. See [notices](THIRD_PARTY.md).

Runtime tree SHA-256 (recipe in tools/pack.py)

`7a4412bbfaa072b0cfba1591f25d4d1388811f57cf430d2933545ca87565580f`
