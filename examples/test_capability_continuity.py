"""Static contract continuity, not an engine or Core acceptance test."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

from expanded_contract import DATA_KEYS, SOURCES, CONTRACT


ROOT = Path(__file__).resolve().parents[1]
MOD = "mod/DeepBideTelemetry/"
DB = json.loads((ROOT / "examples/capability_continuity.json").read_text(encoding="utf-8-sig"))
PIN_02C = "cff3fbb54bdabef371f08e74dd5b927812ef77345f094e9a0ca779f12ed1f45c"
PIN = "46da86b3085522a362cef243a036ebdb3c88b7bc6fa0a8959dd98f5c3f53776a"
IDS = [f"T{x:02d}" for x in range(1, 23)]
BATCH = set(("VISIBLE_TARGET_SET DIALOGUE_CHOICES_STATE DIALOGUE_SELECTED_INDEX "
             "TRACKED_JOURNAL_ENTRY_STATE EQUIPPED_LOADOUT PLAYER_PROGRESSION_SNAPSHOT "
             "STATUS_EFFECT_SNAPSHOT WANTED_LEVEL").split())


def source(path):
    return (ROOT / path).read_text(encoding="utf-8-sig")


def active(path):
    return "\n".join(line.partition("--")[0] for line in source(path).splitlines())


def guard(doc):
    records = doc["families"]
    if [r["id"] for r in records] != IDS:
        raise ValueError("family deletion, duplicate, rename or reorder")
    if len(doc["legacy"]) != 8 or {x["id"] for x in doc["legacy"]} != BATCH:
        raise ValueError("legacy omission or duplicate")
    if (doc["product_admission"] is not False or doc["physical_certification"] is not False
            or any(r["scope"] != "REVIEW_ONLY" for r in records)):
        raise ValueError("unsupported promotion")
    def fingerprint(obj):
        raw = json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()
        return sha256(raw).hexdigest()
    prior = {k:v for k,v in doc.items() if k != "residual_02d"}
    if fingerprint(prior) != PIN_02C:
        raise ValueError("the complete public 0.3 baseline must survive unchanged")
    if fingerprint(doc) != PIN:
        raise ValueError("mapping changed: require reviewed evidence and a new pin")


def one(r, code):
    for anchor in r["anchors"]:
        if anchor not in code:
            raise ValueError(f"{r['id']}: missing getter/hook {anchor}")
    for kind in r["native"] + r["base"]:
        if '"' + kind + '"' not in code:
            raise ValueError(f"{r['id']}: missing producer symbol {kind}")


def bind_package():
    """Run separately after repacking. Never infer a new archive hash from a previous manifest."""
    m = json.loads(source("release-manifest.json"))
    paths = {p for r in DB["families"] for p in r["code"]}
    paths.update({"examples/capability_continuity.json", "examples/test_capability_continuity.py",
                  "examples/expanded_contract.py", "examples/legacy_witness.py", "examples/receiver.py",
                  "examples/test_legacy_witness.py", "CONTINUITY.md", MOD + "config.example.json",
                  MOD + "world_time.lua"})
    paths.update(DB["residual_02d"]["review_validators"])
    paths.update({"examples/test_native_version04.py", "examples/test_c26_selective.py"})
    for p in sorted(paths):
        if sha256(source(p).encode("utf-8")).hexdigest() != m["files"][p].lower():
            raise ValueError(f"unbound package file {p}")
    runtime = {p[len(MOD):]: v for p, v in m["files"].items() if p.startswith(MOD)}
    if not runtime or len(m["runtime_tree_sha256"]) != 64:
        raise ValueError("missing runtime manifest")
    # tools/pack.py is authoritative for the runtime-tree recipe.
    print("Continuity inputs bound to manifest:", m["runtime_tree_sha256"], len(paths), "files")


class Continuity(unittest.TestCase):
    def test_exact_complete_registry(self):
        guard(DB)
        self.assertEqual(len(DB["base_history"]), 13)
        for old in DB["legacy"]:
            family = DB["families"][IDS.index(old["family"])]
            self.assertIn(old["carrier"], family["native"])
            self.assertIn(old["source"], DB["sources"])
        for x in DB["base_history"]:
            self.assertIn(x["getter"], active(x["code"]))
            self.assertIn('"' + x["carrier"] + '"', active(x["code"]))

    def test_complete_source_and_field_surfaces(self):
        c = DB["contracts"]["HANDOFF_03"]
        self.assertEqual(c["diagnostic"], CONTRACT)
        stream = {k for r in DB["families"] for k in r["native"]}
        self.assertEqual(len(stream), 50)
        self.assertEqual(stream, set(SOURCES) - {"SOURCE_GAP"})
        self.assertEqual(stream, set(c["expected_sources"]))
        self.assertEqual(stream, set(c["expected_fields"]))
        for k in stream:
            self.assertEqual(set(c["expected_sources"][k]), SOURCES[k], k)
            self.assertEqual(set(c["expected_fields"][k]), DATA_KEYS[k], k)
        self.assertIn("Producer.budget", SOURCES["SOURCE_GAP"])

    def test_off_by_default_and_no_diagnostic_retyping(self):
        init = active(MOD + "init.lua")
        cfg = json.loads(source(MOD + "config.example.json"))
        for profile in DB["configuration"].values():
            for key, value in profile.items():
                self.assertIn(key, cfg)
                self.assertIn(key, init)
                if value is True:
                    self.assertIs(cfg[key], False)
        for name in ("progression_stats", "legacy_witness"):
            self.assertIn(name, init)
            self.assertIn(name, source("examples/receiver.py"))
            self.assertNotIn(name, DATA_KEYS["PROGRESSION"])
        self.assertIn("M.read_visible(player,pollSourceBound()", active(MOD + "native_candidate_25.lua"))
        self.assertIn("M.read_tracked(j,entry,self.rootReadUtc)", active(MOD + "native_candidate_25.lua"))

    def test_residual_registry_is_only_opt_in_review(self):
        delta = DB["residual_02d"]
        cfg = json.loads(source(MOD + "config.example.json"))
        self.assertIs(cfg[delta["switch"]], False)
        self.assertIs(delta["default"], False)
        self.assertIs(delta["core_admission"], False)
        self.assertIs(delta["physical_certification"], False)
        self.assertIs(delta["review_only"], True)
        self.assertEqual(set(delta["routes"]), {"T03","T06","T08","T09","T13","T15","T17"})
        native = active(MOD + "native_candidate_25.lua")
        for r in delta["routes"].values():
            self.assertIn(r["carrier"], SOURCES)
            self.assertIn(r["kind"], native)
            self.assertNotIn("residual_witness", DATA_KEYS[r["carrier"]])
        removed=deepcopy(DB)
        del removed["residual_02d"]["routes"]["T13"]
        with self.assertRaises(ValueError):
            guard(removed)

    def test_negative_mutations(self):
        for mutation in (lambda d: d["families"].pop(9),
                         lambda d: d["families"].__setitem__(1, d["families"][0]),
                         lambda d: d["legacy"].pop(),
                         lambda d: d["families"][15]["anchors"].pop(),
                         lambda d: d["families"][20].update(scope="PRODUCT"),
                         lambda d: d.update(physical_certification=True)):
            copy = deepcopy(DB)
            mutation(copy)
            with self.assertRaises(ValueError):
                guard(copy)
        r = DB["families"][9]
        text = "\n".join(active(p) for p in r["code"])
        with self.assertRaises(ValueError):
            one(r, text.replace("gameTargetingSet.Visible", "gameTargetingSet.Complete"))


def _family(i):
    def case(self):
        r = DB["families"][i]
        self.assertEqual(r["id"], IDS[i])
        self.assertEqual(r["historical"]["state"], "OBSERVED_SCOPED" if i < 20 else "CLOSED_SCOPED_ADVANCED_OPTIONAL")
        for field in ("anchors", "native", "code", "configuration", "limit", "consumer_scope"):
            self.assertTrue(r[field])
        self.assertTrue(all(x in DB["configuration"] for x in r["configuration"]))
        self.assertIn(r["artifact"], DB["artifacts"])
        self.assertIn(r["contract"], DB["contracts"])
        self.assertTrue(r["historical"]["evidence"] and r["historical"]["remaining"])
        one(r, "\n".join(active(f) for f in r["code"]))
    return case


for i, family in enumerate(IDS):
    setattr(Continuity, "test_" + family, _family(i))


if __name__ == "__main__":
    if sys.argv[1:] == ["--bind-package"]:
        guard(DB)
        bind_package()
    else:
        unittest.main()
