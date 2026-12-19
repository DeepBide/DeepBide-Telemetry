# Install, upgrade and remove DeepBide-Telemetry 1.3.0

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

See [RELEASE.md](RELEASE.md) for checks and limits.
The 2.51 dependency hashes are under `dependency_profiles["2.51"]` in release-manifest.json.
The RedSocket **mod ZIP** SHA-256 is `89ebad1e2ecefd2d7b1d8def5ec2df12a6870a69e904699c52ecd91da8e6d6e2`.

For NCPD development keep the new flag false unless the consumer is
explicitly compatible with the nearby-only 0.2 contract (`--ncpd-nearby`
in the reference example). It cannot assert current engagement or terminal
state. Do not mix with legacy 0.1 diagnostics.

## Installation and upgrade

1. Close Cyberpunk and its launcher. Back up the existing mod directory,
   configuration, and any local logs you intend to retain. Keep your
   official dependency installations and their original notices.
2. Obtain the intended version's canonical mod ZIP and source ZIP from
   the official distribution on GitHub. Verify SHA-256 against
   the maintainer's release checksums; on Windows use PowerShell
   `Get-FileHash -Algorithm SHA256 -LiteralPath <archive>`. The GitHub
   automatically generated source archive is not the canonical ZIP.

3. Extract into a temporary directory. Compare member hashes against
   release-manifest.json. Use the 2.51 dependency profile. Never load parallel transport
   versions or telemetry producers.
4. Replace only the DeepBideTelemetry mod files under
   `bin/x64/plugins/cyber_engine_tweaks/mods/DeepBideTelemetry/` in
   the game root. Preserve a backup rather than merging old runtime files
   into the new version. Keep docs and manifest outside the game.
   The ZIP contains a disabled config.example.json, never an active
   config.json, user UUID, game save, capture or dependency installer.
5. Review your old active config.json against the new template. New
   flags are optional and absent/false is the original behavior.
   For a clean start copy the template to config.json, replace both
   UUID placeholders with valid local canonical lowercase UUIDs
   (PowerShell `[guid]::NewGuid().ToString()`), set the receiver's
   loopback port and enable only reviewed features. Keep host
   127.0.0.1. Never paste another user's active config.
6. From the extracted source root start your own compatible local
   receiver, e.g. `python -B examples/receiver.py --port 20770 --game-version 2.51`.
   The optional Python examples require Python 3.11+ standard library
   only; no Python installation is required by the mod runtime itself.
   Use an unused port, not an unrelated service's listener. Then launch
   the game normally. The reference consumer acknowledges accepted
   frames and prints aggregate counts when the connection ends.

## Profile selection

The following table describes keys, not separate complete configs.
Set the game version and local UUIDs as above. Keep the template schema and loopback address. All optional features remain off by default.

| Key | Default | Scope when enabled |
| --- | --- | --- |
| native_candidate_25 | false | Explicit producer enablement |
| native_candidate_profile | baseline | expanded adds local diagnostic CET rows |
| context_renewal_0_1 | false | Expanded, nominal 0.5 s poll, genuine four current BASE reads |
| native_budget_fence_0_1 | false | Requires expanded + renewal + 0.5 s poll |
| world_time_0_1 | false | Requires enabled producer + schema 0.03 + 0.5 s poll; nominal 1 s clock sampling |
| source_utc_fractional_0_1 | false | Requires enabled producer + schema 0.03; canonical fractional source UTC before critical reads |
| ncpd_poi_nearby_0_2 | false | Offline nearby-only candidate; expanded/context renewal, nominal 4 s World scan; reviewed receiver required |
| inventory_current_0_1 | false | Optional acknowledged inventory chain; existing 0.5/2 s polls; nominal 10 s unchanged witness |
| journal_verification_0_1 | false | Existing optional Journal verification contract |
| target_live_contract_0_1 | false | Existing optional live-target contract; target_renewal_seconds=1.0 in earlier tested configuration |
| native_product_handoff_0_1 | false | Experimental native rows over TCP. Requires expanded, context renewal, budget fence, fractional UTC and 0.5 s polling |
| native_product_witness_0_2 | false | Requires handoff 0.1. Adds source-time evidence |
| native_product_witness_0_3 | false | Requires 0.2. Adds scoped progression and legacy data |
| native_product_witness_0_4 | false | Requires 0.3. Adds optional residual observations on the same connection |

For experimental 0.4, enable the complete chain and run the matching example with
`python examples/receiver.py --game-version 2.51 --native-handoff --native-witness --native-witness-03 --native-witness-04`.
Keep these options disabled for an older consumer. The optional inventory and NCPD switches are separate.

For legacy schema-0.03 consumers, start with baseline and all optional
flags false. An old consumer may reject WORLD_TIME or fractional
timestamps: update and review its parser/admission before opting in.
The public reference receiver supports both timestamp formats and the
optional world clock. For the new inventory contract enable its explicit
`--inventory-current` option and enable the producer flag together; do not
mix legacy/raw acceptance ACKs with the tagged chain. Keep the new flag
false for all older consumers. It is a bounded demonstration, not a trusted
peer attestation or production freshness gate.

The final attended 1.2.0 validation used the following config fragment:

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

Do not interpret this profile as a recommendation to enable all features
for every application. No increase in the producer's native or ACK
budgets, no catch-up burst and no receiver-side retimestamping. A consumer
must independently gate source age, ingress, order, peer, lifecycle and
availability. The clock reference TTL is at most 2 s of receipt age;
applications requiring current context also enforce source age and
monotonic ingress (the final integration used 2 s for both).

For expanded diagnostic log analysis, use the separate source archive's
`examples/expanded_reader.py` as documented in README.md and PROTOCOL.md.
It never writes the game's logs. No public capture or private integration
tool is required.

## Disable / rollback

Close the game and set native_candidate_25=false or remove the active
configuration. For uninstall close the game and launcher, stop only
your own receiver, remove only DeepBideTelemetry, restore your own
backup if required, and leave unrelated mods intact. Remove RedSocket
only if no other installed mod needs it. Do not delete or modify saves
to uninstall the mod. Do not share raw logs, UUIDs or saved games.

See THIRD_PARTY.md and LICENSE for attribution and license scope.
