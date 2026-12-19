# Offline timing fixtures

Run `python -B examples/test_c26_cadence.py --report` or
`python -B examples/test_c26_selective.py --report` with Python 3.11 and Lupa 2.8.
The reports use synthetic data, a simulated game clock and scripted acknowledgements.
The 0.5 second base poll does not guarantee delivery within that interval.
Different jobs rotate, some native fields are event-driven and some may be unavailable.
A blocked receiver, menu or exhausted budget can invalidate a previously observed value.
These measurements do not measure in-game FPS or end-to-end latency.
See [protocol](PROTOCOL.md) and [mapping](CONTINUITY.md).
