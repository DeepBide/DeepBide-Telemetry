# DeepBide Telemetry SDK 2.0.0

Optional developer package. Python 3.11, standard library only. MIT license. This archive contains the Python consumer and configuration generator. A live session requires a compatible, separately installed DeepBide Telemetry producer. Never copy this archive into the game directory.

## Quick start

Extract into an empty application directory. Run `py -3.11 -B example.py` from that directory to print a local capability descriptor. The example creates no files and starts no listener. Import the package from the application.

```python
from deepbide_telemetry import prepare

plan = prepare()  # new CP 2.51 BASE integration
# Alternative for a new native consumer
native = prepare("inventory", "equipment", "progression", inventory_ack=True)
```

Choose one plan. The application owns the lifecycle. Use plan.producer as the JSON object for a new installation before startup. Every new plan generates fresh UUIDs unless user_id and run_id are supplied. Persist the original bytes privately. Keep the same IDs across reconnects. For an existing installation use prepare(existing=original_bytes), optionally naming the desired families. This preserves CP 2.5/2.51, port, identifiers, omitted options and disabled state. It never writes a configuration. Treat ValueError as a conflict and leave the existing setup intact. Do not retry with a new identity.

plan.receiver_args supplies arguments for the included reference receiver. Use the same game version and port. The bare receiver defaults to 2.5. Use loopback only. An inventory ACK must match the producer. Do not open a second listener. A peer can declare its exact session profile via peer=plan.profile before connection. This is a local agreement, never a TCP probe or process attestation.

## Frame handling

Use one plan.session() per connection. For the reference transport, use this adapter with an already accepted local connection and a fast, nonblocking event sink.

```python
from deepbide_telemetry import TransportWindow, receiver
hb = plan.producer.get("heartbeat_interval_seconds", 2)
idle = 2 * hb if hb >= 10 else 10
receiver.serve_connection(conn, TransportWindow(plan.session(), on_event), idle_timeout=idle)
```

Use the same idle_timeout with BufferedWindow. The host supplies conn and on_event. The callback runs before the ACK. Hand events to a bounded queue and invalidate the stream on overflow. A slow handler delays acknowledgments. Never pass the bare session to serve_connection because its two-part return value is for application use only. For a custom reader, follow the instructions below. In a bounded JSONL reader following receiver.serve_connection, call ack, event = session.accept(frame) on every decoded frame. Return the original ACK promptly even when event is None. Call session.expire() while idle and session.close() on disconnect or error. Reject duplicate keys, non-finite numbers, oversized or malformed frames and retire invalid sessions. Discard cached facts on expiry, menu/loading transitions, gaps or session changes. No ACK proves current game state.

GROUPS lists available filters. Native groups enable expanded diagnostic logging and native review data on new configurations. The default native wrapper is 0.4. The internal row stays cp25-native-candidate/0.3. Progression statistics require 0.3 or later. Do not infer simultaneous availability from one observed field. Check both availability values, timestamps and context. Event selection is local after validation. It does not reduce producer polling or prevent other fields from being transmitted. Lifecycle and gap events can cross filters. Do not replay a filtered stream as a complete history.

## Scope

The six receiver modules derive from DeepBide-Telemetry faa321e8 with package-relative imports. Advanced native observations remain experimental. The example does not install or activate anything. This SDK does not implement a game mod, a new handshake, multi-client routing or a telemetry service. No live performance or compatibility guarantee. SHA256SUMS covers every other archive member and detects accidental corruption only.

## Slow consumers (optional)

For slow event handlers use BufferedWindow instead of TransportWindow. Pass BufferedWindow(plan.session()) directly to receiver.serve_connection on the receiving thread. Retain the window object for one consumer thread. Call poll() from that consumer at short intervals. It returns UTF-8 JSON bytes or None when empty. Decode and handle each event outside the receiving thread. Never assume that the host has acted on an ACK.

The defaults are 128 queued events, 1 MiB of serialized payload and 1 second of backlog. These independent limits apply only to this adapter. On overflow, expiry of the oldest queued entry or invalid input it retires the session, clears queued data and rejects new work. status() gives count, serialized bytes and retirement reason. poll() raises ValueError after retirement. Stop the worker, invalidate application state including any events already taken, and start with a fresh connection, session and baseline. The transport must close on errors. Invalidations and session changes must also be processed in order. Never use a queued event as proof of freshness. Use a host generation token checked under the same lock as retirement at delivery. Discard events taken before retirement if the generation has changed. Filtering does not redact other fields of a selected row. The queue is single-consumer and does not limit total process memory or speed up a slow network. The original synchronous adapter remains available.

## Sensor scope

An inventory-only plan keeps the native reader disabled on new BASE configurations. It still sends the ordinary BASE families. For new native plans, 0.3 and 0.4 differ in available witnesses and event-triggered sampling. Do not silently downgrade for performance. ACTIVE_QUEST_CENSUS travels with TAROT_COLLECTION in 0.4. Include tarot if the application needs this review row. Disabling a category in the application does not turn off its source. Preserve existing settings on migration.
