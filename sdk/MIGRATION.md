# DeepBide Telemetry 2.0.0

Windows x64, Cyberpunk 2077 2.51. Back up 1.3.0 before upgrading. Existing consumers can keep their settings. No installer, UI, online service or new wire handshake. The Python SDK is optional. Existing clients can continue with their current protocol and configuration.

## Install and recover

1. Close the game and launcher. Install the official dependencies separately, including the Microsoft Visual C++ v14 x64 runtime. Use DeepBide-RedSocket 0.5.3 (its CET API identifies as 0.5.2-rc.3), CET 1.39.2, RED4ext 1.32.1 and redscript 0.5.32. Run one producer and one listener.
2. Check the SHA256SUMS.txt file against the archives, then inspect the extracted members against the embedded release-manifest.json for the mod or source, or SHA256SUMS for the SDK. Checksums detect corruption. Obtain both from a trusted source.
3. Back up the entire existing DeepBideTelemetry folder outside the game, including local configuration and logs. Back up your receiver separately. Extract the mod ZIP to a temporary directory. Copy only its bin subtree into the game root. The six managed files belong in bin/x64/plugins/cyber_engine_tweaks/mods/DeepBideTelemetry/. Keep license and documentation outside the game. Stop on unknown modifications or linked paths. Preserve local files and config.json byte for byte. Never install a second copy.
4. For a new installation the consumer provisions config.json before game startup. If configuring manually, use fresh lowercase UUIDs for user_id and run_id, set game_version to "2.51" at both ends, select the baseline profile and enable native_candidate_25 only with explicit user consent. With the reference receiver use --game-version 2.51. The supplied config.example.json remains disabled with the historical 2.5 placeholder. Do not activate that template as-is for 2.51. Obtain user consent before enabling collection. The SDK creates a 2.51 plan by default. Keep IDs, port and diagnostic logs private. Native profiles can log detailed game data.
5. On rollback close the game and launcher, set aside the candidate folder and restore the exact original backup and receiver. On a clean install remove only the files you installed after backing up any newly generated data. Never copy a new opt-in configuration back to 1.3.0.

## For developers

Use Python 3.11. Extract the SDK into your application environment outside the game. Keep its README and license. No third-party Python packages are required. The host can provision once at installation, with no end-user settings screen.

~~~python
from deepbide_telemetry import prepare
import json

# Fresh installation only. Use this plan, or request the families below.
base = prepare()
plan = prepare("inventory", "equipment", "progression", inventory_ack=True)
cfg = dict(plan.producer)
# Optional on this release with the complete 0.4 chain and CP 2.51.
cfg["progression_renewal_0_1"] = True
raw = json.dumps(cfg).encode("utf-8")
plan = prepare("inventory", "equipment", "progression", existing=raw)
# The host may now save raw once, with exclusive creation of config.json.
~~~

For an existing installation use prepare(existing=original_bytes) with the original file bytes. Request only compatible families. Do not regenerate IDs, edit flags or retry with defaults after a conflict. An unknown extension can fail SDK validation even if a legacy client accepts it. For example, Lua accepts the JSON number 20770.0 as a port but the SDK requires the integer 20770. Preserve that file and legacy client. Never silently normalize a port or overwrite the original. Validate the plan and match the receiver profile before activation. Bind only to 127.0.0.1. Use one new session per connection. Use the SDK README timeout recipe for both synchronous and buffered windows. A 12-second heartbeat needs a longer idle timeout than the default 10 seconds.

The optional progression_renewal_0_1 switch defaults to false when omitted. Set it only for a compatible 2.51 producer and native wrapper 0.4. The row contract remains cp25-native-candidate/0.3 and the TCP schema stays 0.03. Unchanged values can now be offered on a new sample. Check both fields independently and validate timestamps, gaps, session and menu state. Every additional report consumes row budget. Under pressure a gap can occur. No fixed latency is guaranteed. To disable renewal, omit the key or set it to false before startup.

## Evidence and limits

A scoped 2.51 session exercised the same producer and Python code. Reconnection was checked in separate local TCP and simulated game tests. Physical reconnect, frame-rate impact, arbitrary third-party clients and automatic migration of custom setups remain unqualified. The SDK retains historical source references to 1.3.0 for compatibility. Archive versions are identified by the release manifest.

## Existing profile reference

The following profile details are retained from 1.3.0. Use the 2.0.0 instructions above for new deployments.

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
