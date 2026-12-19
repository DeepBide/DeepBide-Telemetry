# Observation coverage in 1.3.0

The public matrix in `examples/capability_continuity.json` maps 22 observation families to
producer hooks, fields, profiles and limits. It includes the eight legacy witnesses, 13 base
mappings and seven optional 0.4 routes. IDs and test anchors are stable. Historical results
refer to the older game and are not a certification of these families on 2.51.
The public matrix omits private evidence links and deployment records. Its two content
digests cover the public baseline and the cumulative mapping including 0.4.

Run `python -B examples/test_capability_continuity.py` from the source root to check the
mapping against the source, then add `--bind-package` to check the release hashes.
The negative tests exercise removed, renamed and incorrectly promoted records.
For actual game checks and their limits see [RELEASE.md](RELEASE.md).
