"""Verify canonical DeepBideTelemetry source and reproduce its stable mod ZIP.

Python 3.11+ standard library; creates only an explicitly requested new ZIP.
No game access, dependency installation, network, or publication.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import stat
import zipfile

SOURCE_PREFIX = "mod/DeepBideTelemetry/"
MOD_PREFIX = "bin/x64/plugins/cyber_engine_tweaks/mods/DeepBideTelemetry/"
RUNTIME_NAMES = ("init.lua", "config.example.json", "native_candidate_25.lua",
                 "native_equipment_25.lua", "native_stash_25.lua", "world_time.lua")
COMMON_NAMES = ("README.md", "LICENSE", "PROTOCOL.md", "THIRD_PARTY.md", "CHANGELOG.md", "INSTALL.md", "RELEASE.md")
SDK_NAMES = ('LICENSE', 'MIGRATION.md', 'README.md', 'SHA256SUMS', 'THIRD_PARTY.md', 'deepbide_telemetry/__init__.py', 'deepbide_telemetry/config.py', 'deepbide_telemetry/expanded_contract.py', 'deepbide_telemetry/legacy_witness.py', 'deepbide_telemetry/receiver.py', 'deepbide_telemetry/residual_camera_shard.py', 'deepbide_telemetry/residual_police_effect.py', 'deepbide_telemetry/residual_stats_quests.py', 'example.py')
SOURCE_EXTRAS = tuple("sdk/" + k for k in SDK_NAMES) + (
    "sdk/test_sdk.py",
    ".gitattributes",
    ".gitignore",
    "CADENCE.md",
    "CONTINUITY.md",
    "examples/capability_continuity.json",
    "examples/cet_follow.py",
    "examples/expanded_contract.py",
    "examples/expanded_reader.py",
    "examples/legacy_witness.py",
    "examples/receiver.py",
    "examples/residual_camera_shard.py",
    "examples/residual_police_effect.py",
    "examples/residual_stats_quests.py",
    "examples/test_c26_cadence.py",
    "examples/test_c26_product_boundary.py",
    "examples/test_c26_selective.py",
    "examples/test_capability_continuity.py",
    "examples/test_cet_follow.py",
    "examples/test_expanded_reader.py",
    "examples/test_inventory_current.py",
    "examples/test_legacy_witness.py",
    "examples/test_native_handoff.py",
    "examples/test_native_historico.py",
    "examples/test_native_recovery_03.py",
    "examples/test_native_version03.py",
    "examples/test_native_version04.py",
    "examples/test_native_witness.py",
    "examples/test_ncpd_nearby.py",
    "examples/test_receiver.py",
    "examples/test_residual_camera_shard.py",
    "examples/test_residual_police_effect.py",
    "examples/test_residual_stats_quests.py",
    "examples/test_world_time.py",
    "tools/pack.py",
)
MANIFEST = "release-manifest.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(doc):
    return (json.dumps(doc, sort_keys=True, indent=2, ensure_ascii=True) + "\n").encode("utf-8")


def expected_names(source):
    prefix = SOURCE_PREFIX if source else MOD_PREFIX
    return set(COMMON_NAMES) | {prefix + n for n in RUNTIME_NAMES} | (set(SOURCE_EXTRAS) if source else set())


def canonical(raw):
    # Repack exact canonical bytes, rather than silently changing a source
    # whose reviewed hash was invalidated by checkout filters or edits.
    if raw.startswith(b"\xef\xbb\xbf") or b"\r" in raw:
        raise ValueError("NONCANONICAL_TEXT")
    raw.decode("utf-8")
    return raw


def manifest(files):
    if set(files) == expected_names(True):
        prefix = SOURCE_PREFIX
    elif set(files) == expected_names(False):
        prefix = MOD_PREFIX
    else:
        raise ValueError("PACKAGE_ALLOWLIST_MISMATCH")
    hashes = {n: sha(canonical(raw)) for n, raw in sorted(files.items())}
    runtime = {n: hashes[prefix+n] for n in RUNTIME_NAMES}
    return {"product": "DeepBide-Telemetry", "version": "2.0.0",
            "scope": "STABLE_CP251_WINDOWS_X64", "qualification_prepared_date": "2026-12-22", "license": "MIT",
            "runtime_build": "2.0.0",
            "license_scope": "ORIGINAL_DEEPBIDETELEMETRY_CODE_AND_DOCUMENTATION",
            "provenance_review": "SCOPED_SOURCE_HISTORY_REVIEW",
            "qualification": "GOG_CP251_ONE_ATTENDED_SESSION_SCOPED",
            "progression_renewal_contract": {"config_key":"progression_renewal_0_1","default":False,"requires":"native_product_witness_0_4","game_version":"2.51"},
            "native_04_contract": {
                "version": "0.4", "config_key": "native_product_witness_0_4",
                "default": False, "requires": "native_product_witness_0_3",
                "row_contract": "cp25-native-candidate/0.3", "product_admission": "REVIEW_ONLY",
                "new_port": False, "native_budget_rows_per_window": 24,
                "physical_qualification": "EXPERIMENTAL_NOT_FULLY_QUALIFIED"},
            "native_03_contract": {
                "version": "0.3", "config_key": "native_product_witness_0_3",
                "default": False, "requires": "native_product_witness_0_2",
                "product_admission": "REVIEW_ONLY", "new_port": False,
                "physical_qualification": "EXPERIMENTAL_NOT_FULLY_QUALIFIED",
                "consumer_policy": "INDEPENDENT"},
            "native_witness_contract": {"version":"0.2","config_key":"native_product_witness_0_2",
                "default":False,"requires":"native_product_handoff_0_1",
                "basis":["PRE_READ_LOWER_BOUND","CALLBACK_AFTER_EVENT_UPPER_BOUND","SNAPSHOT_SOURCE_LOWER_BOUND","UNQUALIFIED"],
                "source_and_ingress_ttl_seconds":6,"no_new_sensor_or_port":True,
                "physical_qualification": "EXPERIMENTAL_NOT_FULLY_QUALIFIED","consumer_policy": "INDEPENDENT"},
            "native_handoff_contract": {"version":"0.1","config_key":"native_product_handoff_0_1",
                "default":False,"observation_type":"NATIVE_CANDIDATE_HANDOFF","row_contract":"cp25-native-candidate/0.3",
                "product_admission":"REVIEW_ONLY","source_and_ingress_ttl_seconds":6,
                "physical_qualification": "EXPERIMENTAL_NOT_FULLY_QUALIFIED","consumer_policy": "INDEPENDENT"},
            "game_version_profile": {"default":"2.5","explicit_candidates":["2.5","2.51"],
                                     "schema":"0.03","native_2_51_qualification":"ATTENDED_SCOPED"},
            "physical_revision": "CP251_GOG_ONE_SESSION_2026_12_22",
            "physical_runtime_tree_sha256": "eaaa302266850f15acd55238993e7d60e6804cc28c01a7832fcea2821c353660",
            "performance_qualification": "SYNTHETIC_OFFLINE_COST_SAMPLE_ONLY_NO_NEW_FPS_OR_SOAK",
            "ncpd_nearby_contract": {"version":"0.2","config_key":"ncpd_poi_nearby_0_2",
                                     "default":False,"scope":"NEARBY_ONLY","nominal_poll_seconds":4,
                                     "max_mappins":512,"max_candidates":8,"soft_os_clock_budget_ms":5,
                                     "source_and_ingress_ttl_seconds":6,"menu_ttl_seconds":2,
                                     "physical_qualification":"NEARBY_ONLY_NO_CP251_SEMANTIC_QUALIFICATION"},
            "inventory_current_contract": {"version": "0.1", "config_key": "inventory_current_0_1",
                                           "default": False, "nominal_poll_seconds": 2.0,
                                           "nominal_unchanged_seconds": 10.0, "max_witness_bytes": 1024,
                                           "source_and_ingress_ttl_seconds": 30,
                                           "physical_qualification": "CP251_SCOPED_SNAPSHOTS_AND_UNCHANGED_NOT_ALL_ACKS"},
            "context_renewal_contract": {"version": "0.1", "config_key": "context_renewal_0_1",
                                         "default": False, "profile": "expanded",
                                         "nominal_poll_seconds": 0.5},
            "native_budget_fence_contract": {"version": "0.1", "config_key": "native_budget_fence_0_1",
                                             "default": False, "scope": "BASE_ONLY_POST_BUDGET_BARRIER"},
            "fractional_source_utc": {"config_key": "source_utc_fractional_0_1", "default": False,
                                      "source": "CET_SQLITE_VFS_UTC", "fallback": "WHOLE_SECONDS",
                                      "physical_qualification": "HISTORICAL_1_2_0_SCOPED"},
            "world_time_contract": {"version": "0.1", "config_key": "world_time_0_1",
                                    "default": False, "nominal_sample_seconds": 1.0,
                                    "physical_qualification": "HISTORICAL_1_2_0_SCOPED"},
            "cet_follow_contract": {"version": "0.1", "opt_in": True,
                                    "distribution": "SOURCE_ARCHIVE_ONLY",
                                    "current_producer_attested": False},
            "frozen_lua": {n: h for n,h in runtime.items() if n.endswith(".lua")},
            "dependency_version": "DeepBide-RedSocket 0.5.2",
            "dependency_mod_sha256": "3ff795b8ab8e0e3d56912955349c07a47e7112e056be6128f22e8a15c4e4fbb3",
            "legacy_dependency_fields_scope": "2.5_ONLY",
            "dependency_profiles": {
                "2.5": {"redsocket_version":"0.5.2","mod_sha256":"3ff795b8ab8e0e3d56912955349c07a47e7112e056be6128f22e8a15c4e4fbb3","dll_sha256":"40c76ec43cf56f16ca40d7441e8bdd108d1794b4d52cca00110b57328ec9a245","cet_api":"0.5.2-rc.3"},
                "2.51": {"cet_api": "0.5.2-rc.3", "cet_version": "1.39.2", "cet_zip_sha256": "0c2de43a02221e77c5ba80b07cd016ec42d9c59f5e4fdb21b391b03a777fb471", "dll_sha256": "fe5e8a848e92fd53bd2233e87183bb87cea2021b86cdc3ee1024bfe6271a73da", "mod_sha256": "89ebad1e2ecefd2d7b1d8def5ec2df12a6870a69e904699c52ecd91da8e6d6e2", "native_qualification": "ATTENDED_SCOPED", "red4ext_artifact_sha256": "899e307ba775cfd4a4b58e60d187159ec3060a7375387b07caca8dede8c622c1", "red4ext_commit": "01c0260692f869b1934c78e5243b4c1628132e7e", "red4ext_version": "1.32.1", "redscript_version": "0.5.32", "redscript_zip_sha256": "882c57a80b07e453bc8a34cd8430f460aceed789581de8743638e19dcfb7936f", "redsocket_version": "0.5.3", "redsocket_build": "0.5.3-rc.2", "scope": "STABLE_CP251_WINDOWS_X64"}},
            "source_format": "UTF8_LF_CANONICAL_LUA", "zip_creator_system": 3,
            "runtime_tree_sha256": sha(json_bytes(runtime)), "files": hashes}


def archive(files):
    info = manifest(files)
    all_files = {**files, MANIFEST: json_bytes(info)}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as z:
        for name, raw in sorted(all_files.items()):
            entry = zipfile.ZipInfo(name, (2026, 12, 22, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, raw)
    raw = out.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if z.testzip() is not None or set(z.namelist()) != set(all_files) or any(
                z.read(n) != b for n, b in all_files.items()):
            raise ValueError("PACKAGE_READBACK")
    return raw, info


def regular(root, name):
    """Reject links/reparse points within the source tree and nonregular files."""
    path = root
    parts = name.split("/")
    for part in parts:
        path = path / part
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
            raise ValueError("NONREGULAR_SOURCE")
    if not path.is_file():
        raise ValueError("NONREGULAR_SOURCE")
    return path.read_bytes()


def verified_source(root):
    root = Path(root)
    st = root.lstat()
    if not root.is_dir() or root.is_symlink() or getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
        raise ValueError("NONREGULAR_SOURCE_ROOT")
    files = {n: canonical(regular(root, n)) for n in sorted(expected_names(True))}
    info = manifest(files)
    if canonical(regular(root, MANIFEST)) != json_bytes(info):
        raise ValueError("SOURCE_MANIFEST_MISMATCH")
    return files, info


def mod_from_source(root):
    files, source_info = verified_source(root)
    mod = {n: files[n] for n in COMMON_NAMES}
    mod.update({MOD_PREFIX+n: files[SOURCE_PREFIX+n] for n in RUNTIME_NAMES})
    raw, info = archive(mod)
    if info["runtime_tree_sha256"] != source_info["runtime_tree_sha256"]:
        raise ValueError("RUNTIME_TREE_MISMATCH")
    return raw, info


def sdk_from_source(root):
    files, _ = verified_source(root)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name in SDK_NAMES:
            info = zipfile.ZipInfo(name, (2026, 12, 22, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, files["sdk/" + name])
    return out.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, help="new mod-layout release ZIP; omit for verification only")
    parser.add_argument("--sdk-output", type=Path, help="new SDK ZIP")
    args = parser.parse_args()
    if args.sdk_output:
        if args.sdk_output.suffix.lower() != ".zip":
            parser.error("output must be a new SDK ZIP")
        sdk = sdk_from_source(args.source)
        with args.sdk_output.open("xb") as f:
            f.write(sdk)
        if args.sdk_output.read_bytes() != sdk:
            raise ValueError("SDK_DISK_READBACK")
        print("SDK", sha(sdk))
    raw, info = mod_from_source(args.source)
    if args.output:
        if args.output.suffix.lower() != ".zip":
            parser.error("output must be a new ZIP")
        with args.output.open("xb") as f:
            f.write(raw)
        if args.output.read_bytes() != raw:
            raise ValueError("ZIP_DISK_READBACK")
    print(json.dumps({"status": "VERIFIED_RELEASE_SOURCE", "runtime_tree_sha256": info["runtime_tree_sha256"],
                      "mod_zip_sha256": sha(raw), "mod_zip_bytes": len(raw)}, sort_keys=True))


if __name__ == "__main__":
    main()
