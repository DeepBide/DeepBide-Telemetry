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
SOURCE_EXTRAS = (".gitignore", ".gitattributes", "examples/receiver.py",
                 "examples/test_receiver.py", "tools/pack.py",
                 "examples/expanded_contract.py", "examples/expanded_reader.py", "examples/test_expanded_reader.py",
                 "examples/cet_follow.py", "examples/test_cet_follow.py", "examples/test_world_time.py",
                 "examples/test_inventory_current.py", "examples/test_ncpd_nearby.py")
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
    return {"product": "DeepBide-Telemetry", "version": "1.3.0",
            "scope": "DEVELOPMENT_CANDIDATE_NOT_RELEASED", "qualification_prepared_date": "2026-12-08", "license": "MIT",
            "license_scope": "ORIGINAL_DEEPBIDETELEMETRY_CODE_AND_DOCUMENTATION",
            "provenance_review": "SCOPED_SOURCE_HISTORY_REVIEW",
            "qualification": "CP251_DECLARATION_AND_CONTRACT_OFFLINE_ONLY_NATIVE_UNVERIFIED",
            "game_version_profile": {"default":"2.5","explicit_candidates":["2.5","2.51"],"schema":"0.03","native_2_51_qualification":"UNVERIFIED","parent_commit":"73e43525e4bb2f5aea02ed8e1d54ebbfba369e8f"},
            "physical_revision": "PARENT_V1_2_0_ATTEMPT13_AND_AE8443D_INVENTORY_TRANSPORT_ONLY_NEW_RUNTIME_NOT_PHYSICALLY_VERIFIED",
            "physical_producer_commit": "82a5ea5bb9fbb9995f1f8b0a1633e1d421c60b24",
            "physical_runtime_tree_sha256": "91c7e3da30bc6d3ac0f1757182e0bde388e274dc5b08599508401d92d8a35d73",
            "performance_qualification": "SYNTHETIC_OFFLINE_COST_SAMPLE_ONLY_NO_NEW_FPS_OR_SOAK",
            "inventory_as_tested_parent_commit": "ae8443d9da7932acf27bc273ce47956648fbe343",
            "inventory_as_tested_parent_runtime": "4d8dc19b360bbe5159bffa9b27edb00b2803982e61a9f1ccc52e322a78a711b4",
            "ncpd_nearby_contract": {"version":"0.2","config_key":"ncpd_poi_nearby_0_2",
                                     "default":False,"scope":"NEARBY_ONLY","nominal_poll_seconds":4,
                                     "max_mappins":512,"max_candidates":8,"soft_os_clock_budget_ms":5,
                                     "source_and_ingress_ttl_seconds":6,"menu_ttl_seconds":2,
                                     "physical_qualification":"HISTORICAL_MARKER_IDENTITY_ONLY_NEW_RUNTIME_NOT_VERIFIED"},
            "inventory_current_contract": {"version": "0.1", "config_key": "inventory_current_0_1",
                                           "default": False, "nominal_poll_seconds": 2.0,
                                           "nominal_unchanged_seconds": 10.0, "max_witness_bytes": 1024,
                                           "source_and_ingress_ttl_seconds": 30,
                                           "physical_qualification": "PARENT_AE8443D_SCOPED_TRANSPORT_NEW_RUNTIME_NOT_VERIFIED"},
            "context_renewal_contract": {"version": "0.1", "config_key": "context_renewal_0_1",
                                         "default": False, "profile": "expanded",
                                         "nominal_poll_seconds": 0.5},
            "native_budget_fence_contract": {"version": "0.1", "config_key": "native_budget_fence_0_1",
                                             "default": False, "scope": "BASE_ONLY_POST_BUDGET_BARRIER"},
            "fractional_source_utc": {"config_key": "source_utc_fractional_0_1", "default": False,
                                      "source": "CET_SQLITE_VFS_UTC", "fallback": "WHOLE_SECONDS",
                                      "physical_qualification": "ATTEMPT13_RECEIVED_SCOPED"},
            "world_time_contract": {"version": "0.1", "config_key": "world_time_0_1",
                                    "default": False, "nominal_sample_seconds": 1.0,
                                    "physical_qualification": "ATTEMPT13_RECEIVED_SCOPED"},
            "cet_follow_contract": {"version": "0.1", "opt_in": True,
                                    "distribution": "SOURCE_ARCHIVE_ONLY",
                                    "current_producer_attested": False},
            "frozen_lua": {n: h for n,h in runtime.items() if n.endswith(".lua")},
            "dependency_version": "DeepBide-RedSocket 0.5.2",
            "dependency_mod_sha256": "3ff795b8ab8e0e3d56912955349c07a47e7112e056be6128f22e8a15c4e4fbb3",
            "legacy_dependency_fields_scope": "2.5_ONLY",
            "dependency_profiles": {
                "2.5": {"redsocket_version":"0.5.2","mod_sha256":"3ff795b8ab8e0e3d56912955349c07a47e7112e056be6128f22e8a15c4e4fbb3","dll_sha256":"40c76ec43cf56f16ca40d7441e8bdd108d1794b4d52cca00110b57328ec9a245","cet_api":"0.5.2-rc.3"},
                "2.51": {"redsocket_version":"0.5.3-rc.1","mod_sha256":"bb7cd2d7d94df24c0fbf88d2f2d16bf09b978df36c14998973332061fd43d3b6","dll_sha256":"9dda899ea3239c4ff89a16992f3f22c23dc6a88fbc5f6eedd56cafb178675406","cet_api":"0.5.2-rc.3","cet_zip_sha256":"8b7e7b6c2524c17eb4feddfe7a5af48f76fd153b1a7a2fe7a0aca77cf74e2445","red4ext_artifact_sha256":"511aa90b2ee652856e8657471f75f0be24b0f5aa82c4a95692e522a789744c17","native_qualification":"UNVERIFIED","scope":"LOCAL_EXPERIMENTAL_PAIRING"}},
            "source_format": "UTF8_LF_CANONICAL_LUA", "zip_creator_system": 3,
            "runtime_tree_sha256": sha(json_bytes(runtime)), "files": hashes}


def archive(files):
    info = manifest(files)
    all_files = {**files, MANIFEST: json_bytes(info)}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as z:
        for name, raw in sorted(all_files.items()):
            entry = zipfile.ZipInfo(name, (2026, 12, 2, 0, 0, 0))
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, help="new mod-layout release ZIP; omit for verification only")
    args = parser.parse_args()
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
