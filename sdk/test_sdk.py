"""Consumer smoke tests. No game or socket required."""
import json
import unittest
from deepbide_telemetry import prepare


class IntegrationTests(unittest.TestCase):
    def test_existing(self):
        c = prepare(port=21337).producer
        raw = json.dumps(c).encode()
        self.assertEqual(prepare(existing=raw).producer, c)
        with self.assertRaises(ValueError):
            prepare(existing=raw, port=20770)

    def test_renewal(self):
        c = prepare("progression").producer
        self.assertFalse(c.get("progression_renewal_0_1"))
        c["progression_renewal_0_1"] = True
        self.assertEqual(prepare(existing=json.dumps(c).encode()).producer, c)
        c["native_product_witness_0_4"] = False
        with self.assertRaises(ValueError):
            prepare(existing=json.dumps(c).encode())

    def test_heartbeat(self):
        c = dict(prepare().producer, heartbeat_interval_seconds=12)
        args = prepare(existing=json.dumps(c).encode()).receiver_args
        self.assertEqual(float(args[args.index("--idle-timeout")+1]), 24)

    def test_port(self):
        c = dict(prepare().producer, port=20770.0)
        with self.assertRaises(ValueError):
            prepare(existing=json.dumps(c).encode())
