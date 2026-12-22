# DeepBide Telemetry 2.0.0

Local telemetry for Cyberpunk 2077 2.51 on Windows x64. Keep your existing configuration and receiver when upgrading from 1.3.0.

- **DeepBide-Telemetry-2.0.0-mod.zip** contains the game files. Copy only the bin subtree. Collection stays off until configured.
- **DeepBide-Telemetry-2.0.0-sdk.zip** is optional for Python 3.11 developers. Applications can prepare settings, select event families and buffer slow consumers. Keep the SDK outside the game.
- **DeepBide-Telemetry-2.0.0-source.zip** includes both, the reference receiver, offline tests and build tools. Check the named downloads against SHA256SUMS.txt.

Install [RedSocket 0.5.3](https://github.com/DeepBide/DeepBide-RedSocket/releases/tag/v0.5.3), [CET 1.39.2](https://github.com/maximegmd/CyberEngineTweaks/releases/tag/v1.39.2), [RED4ext 1.32.1](https://github.com/WopsS/RED4ext/releases/tag/v1.32.1) and [redscript 0.5.32](https://github.com/jac3km4/redscript/releases/tag/v0.5.32) separately. Follow [installation and migration](https://github.com/DeepBide/DeepBide-Telemetry/blob/v2.0.0/INSTALL.md). For Cyberpunk 2.5 keep Telemetry 1.2.0 with RedSocket 0.5.2.

The optional progression renewal flag supplies newly sampled level and street cred even when values stay unchanged. It requires the complete native 0.4 profile on 2.51. TCP 0.03 and the inner cp25-native-candidate/0.3 contract remain unchanged. Review [the protocol](https://github.com/DeepBide/DeepBide-Telemetry/blob/v2.0.0/PROTOCOL.md) before enabling advanced features.

## Validation and limits

An attended GOG 2.51 session with the same Lua and SDK code accepted 1,753 messages, including 16 paired level and street cred samples with 15 renewals. Separate offline tests compared 4,026 frames across four existing profiles and exercised local TCP reconnects and simulated producer callbacks. Physical reconnection and frame-rate impact remain unverified. No minimum reporting frequency is guaranteed. Native handoff remains experimental. Use trusted loopback clients only and protect local diagnostic logs.
