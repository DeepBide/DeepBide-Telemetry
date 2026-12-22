"""Run from the root with py -3.11 -B example.py. No I/O except stdout."""
from deepbide_telemetry import prepare


def build(existing=None):
    """The host owns storage. Pass the original bytes back on subsequent starts."""
    plan = prepare("inventory", "equipment", "progression", existing=existing)
    return plan.producer, plan.receiver_args, plan.manifest()


if __name__ == "__main__":
    import json
    producer, args, manifest = build()
    previous = json.dumps(producer).encode()
    assert build(previous) == (producer, args, manifest)
    print(json.dumps(manifest, indent=2))
