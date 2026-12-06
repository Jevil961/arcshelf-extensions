"""The public publisher tools reject tampering, incomplete artifacts and identity changes."""
from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import plugin_repository_tool as repository


def descriptor() -> dict:
    return {"api_version": 1, "package_name": "com.example.readerplugin", "name": "示例小说",
            "author": "Example", "description": "分页与完整性测试", "min_host_build": 66,
            "service": "com.example.readerplugin.ReaderService", "sources": [{
                "id": "example", "name": "测试来源", "content_type": "novel",
                "base_url": "https://example.com", "allowed_hosts": ["example.com"],
                "capabilities": ["search", "work", "chapter"], "discover_views": []}]}


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.key = Ed25519PrivateKey.generate()
        seed = self.key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
        self.environment = patch.dict(os.environ, {"ARCSHELF_REPOSITORY_SEED": base64.b64encode(seed).decode()})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.args = argparse.Namespace(directory=str(self.root), key_dpapi=None, create_key=False, sequence=1)
        self.write("repository.json", {"repository_version": 1, "name": "Test repository",
                   "homepage": "https://example.com", "key_id": "test", "public_key": "",
                   "indexes": {host: f"https://example.com/{repository.INDEX_FILES[host]}" for host in repository.HOSTS}})
        for name in repository.INDEX_FILES.values():
            self.write(name, {"sequence": 0, "plugins": []})

    def write(self, name, value):
        (self.root / name).write_text(json.dumps(value, ensure_ascii=False), "utf-8")

    def signed(self):
        return repository.sign_repository(self.args)

    def apk(self, version=1, signer="a" * 64):
        path = self.root / f"Example-1.0+{version}.apk"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("assets/arcshelf-plugin.json", json.dumps(descriptor()))
        payload = path.read_bytes()
        proof = Path(str(path) + ".json")
        proof.write_text(json.dumps({"package_name": descriptor()["package_name"], "version_code": version,
                                    "version_name": "1.0", "signer_sha256": signer,
                                    "apk_sha256": hashlib.sha256(payload).hexdigest(), "apk_size": len(payload),
                                    "api_ranges": ["24-27", "28-32", "33-36"]}), "utf-8")
        return argparse.Namespace(directory=str(self.root), apk=str(path), proof=str(proof),
                                  download_url=f"https://example.com/releases/{path.name}")

    def test_signed_unicode_roundtrip_all_hosts_and_monotonic_sequence(self):
        self.assertEqual(self.signed()["indexes"], 4)
        self.assertEqual(repository.verify_repository(self.root)["packages"], [])
        with self.assertRaisesRegex(ValueError, "must increase"):
            self.signed()
        self.args.sequence = None
        self.signed()
        self.assertGreater(repository.load_json(self.root / "index.preview.json")["sequence"], 1)

    def test_community_sidecar_preserves_legacy_descriptor_and_binds_each_host(self):
        original = repository.load_json(self.root / "repository.json")
        legacy = {host: url for host, url in original["indexes"].items() if host in repository.HOSTS[:2]}
        community = {host: url for host, url in original["indexes"].items() if host in repository.HOSTS[2:]}
        self.write("repository.json", {**original, "indexes": legacy})
        self.write("repository.community.json", {**original, "indexes": community})
        self.assertEqual(self.signed()["indexes"], 4)
        self.assertEqual(repository.load_json(self.root / "repository.json")["indexes"], legacy)
        sidecar = repository.load_json(self.root / "repository.community.json")
        self.assertEqual(sidecar["indexes"], community)
        for host, filename in repository.INDEX_FILES.items():
            index = repository.load_json(self.root / filename)
            self.assertEqual(index["host_package"], host)
            repository.validate_index(index, host, repository.repository_descriptor(self.root))
        swapped = repository.load_json(self.root / "index.community-debug.json")
        self.write("index.community.json", swapped)
        with self.assertRaises(ValueError):
            repository.verify_repository(self.root)

    def test_sidecar_cannot_replace_publisher_or_shadow_a_host(self):
        original = repository.load_json(self.root / "repository.json")
        for sidecar in ({**original, "key_id": "other"}, original):
            with self.subTest(sidecar=sidecar), self.assertRaises(ValueError):
                self.write("repository.community.json", sidecar)
                self.signed()

    def test_payload_tampering_and_cross_host_substitution_fail(self):
        self.signed()
        path = self.root / "index.preview.json"
        original = repository.load_json(path)
        for change in ({"sequence": 9}, {"host_package": "com.arcshelf.arcshelfapp"},
                       {"signature_alg": "none"}, {"key_id": "other"}):
            with self.subTest(change=change), self.assertRaises(Exception):
                self.write(path.name, {**original, **change})
                repository.verify_repository(self.root)
        self.write(path.name, original)

    def test_key_cannot_be_silently_replaced(self):
        self.signed()
        self.args.sequence = 2
        with patch.dict(os.environ, {"ARCSHELF_REPOSITORY_SEED": base64.b64encode(os.urandom(32)).decode()}):
            with self.assertRaisesRegex(ValueError, "Publisher key changed"):
                self.signed()

    def test_missing_secret_and_repository_local_key_fail(self):
        with patch.dict(os.environ, {"ARCSHELF_REPOSITORY_SEED": ""}):
            with self.assertRaisesRegex(ValueError, "dedicated repository"):
                self.signed()
        self.args.key_dpapi = str(self.root / "publisher.dpapi")
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            self.signed()

    def test_expired_future_and_excessively_long_envelopes_fail(self):
        self.signed()
        public = repository.load_json(self.root / "repository.json")
        original = repository.load_json(self.root / "index.preview.json")
        now = int(time.time())
        for change in ({"expires_at": now - 1}, {"issued_at": now + 301},
                       {"expires_at": original["issued_at"] + 90 * 86400 + 1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                repository.validate_index({**original, **change}, repository.HOSTS[0], public, signed=False)

    def test_unsafe_urls_and_duplicate_json_fail(self):
        for url in ("http://example.com/a.apk", "https://user:password@example.com/a.apk", "https://127.0.0.1/a.apk",
                    "https://example.local/a.apk", "https://example.com:8000/a.apk", "https://example.com/a.apk#fragment"):
            with self.subTest(url=url):
                self.assertFalse(repository.https_url(url))
        with self.assertRaises(ValueError):
            repository.artifact_name("https://example.com/%2e%2e%2fsecret.apk")
        (self.root / "duplicate.json").write_text('{"version":1,"version":2}', "utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            repository.load_json(self.root / "duplicate.json")

    def test_stage_requires_signing_then_verifies_exact_artifact(self):
        self.signed()
        args = self.apk()
        repository.stage_apk(args)
        with self.assertRaises(Exception):
            repository.verify_repository(self.root)
        self.args.sequence = 2
        self.signed()
        result = repository.verify_repository(self.root, require_assets=True)
        self.assertEqual(result["packages"], [descriptor()["package_name"]])
        target = self.root / "release-assets" / Path(args.apk).name
        target.write_bytes(target.read_bytes() + b"tamper")
        with self.assertRaisesRegex(ValueError, "size/hash"):
            repository.verify_repository(self.root)

    def test_missing_release_file_fails_required_asset_check(self):
        self.signed()
        args = self.apk()
        repository.stage_apk(args)
        self.args.sequence = 2
        self.signed()
        (self.root / "release-assets" / Path(args.apk).name).unlink()
        with self.assertRaisesRegex(ValueError, "Missing release"):
            repository.verify_repository(self.root, require_assets=True)

    def test_update_preserves_author_and_rejects_replay(self):
        self.signed()
        repository.stage_apk(self.apk())
        self.args.sequence = 2
        self.signed()
        with self.assertRaisesRegex(ValueError, "preserve the author"):
            repository.stage_apk(self.apk())
        with self.assertRaisesRegex(ValueError, "preserve the author"):
            repository.stage_apk(self.apk(version=2, signer="b" * 64))
        repository.stage_apk(self.apk(version=2))
        self.args.sequence = 3
        self.signed()
        self.assertEqual(repository.load_json(self.root / "index.preview.json")["plugins"][0]["version_code"], 2)

    def test_stage_rejects_incomplete_android_signature_proof(self):
        self.signed()
        args = self.apk()
        proof = repository.load_json(Path(args.proof))
        proof["api_ranges"] = ["33-36"]
        Path(args.proof).write_text(json.dumps(proof), "utf-8")
        with self.assertRaisesRegex(ValueError, "three Android API"):
            repository.stage_apk(args)

    def test_revoke_requires_new_signature_without_deleting_asset(self):
        self.signed()
        args = self.apk()
        repository.stage_apk(args)
        self.args.sequence = 2
        self.signed()
        repository.set_status(argparse.Namespace(directory=str(self.root), package=descriptor()["package_name"], status="revoked"))
        self.assertTrue((self.root / "release-assets" / Path(args.apk).name).exists())
        with self.assertRaises(Exception):
            repository.verify_repository(self.root)
        self.args.sequence = 3
        self.signed()
        repository.verify_repository(self.root, require_assets=True)

    def test_invalid_source_and_duplicate_packages_fail_before_signing(self):
        self.signed()
        args = self.apk()
        entry = repository.apk_entry(Path(args.apk), Path(args.proof), args.download_url)
        for change in ({"content_type": "javascript"}, {"base_url": "https://other.com"},
                       {"allowed_hosts": ["localhost"]}, {"cookie": "not allowed"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                bad = copy.deepcopy(entry)
                bad["descriptor"]["sources"][0].update(change)
                repository.validate_entry(bad)
        index = repository.load_json(self.root / "index.preview.json")
        index["plugins"] = [entry, entry]
        self.write("index.preview.json", index)
        self.args.sequence = 2
        with self.assertRaisesRegex(ValueError, "Duplicate package"):
            self.signed()

    def test_unknown_metadata_fields_cannot_carry_secrets(self):
        self.signed()
        args = self.apk()
        entry = repository.apk_entry(Path(args.apk), Path(args.proof), args.download_url)
        with self.assertRaisesRegex(ValueError, "Unknown plugin metadata"):
            repository.validate_entry({**entry, "cookie": "not permitted"})
        data = repository.load_json(self.root / "repository.json")
        with self.assertRaisesRegex(ValueError, "Invalid repository descriptor"):
            repository.validate_repository_descriptor({**data, "token": "not permitted"})


if __name__ == "__main__":
    unittest.main()
