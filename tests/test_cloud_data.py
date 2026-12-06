import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from walking import cloud_data


class CloudDataTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        self.local = root / "local"
        self.archive = root / "data.zip"
        with ZipFile(self.archive, "w") as bundle:
            for name in (*cloud_data.FILES, "DATA-LICENSE.txt"):
                bundle.writestr(name, name)
        self.manifest = root / "manifest.json"
        self.metadata = {
            "url": self.archive.as_uri(),
            "sha256": hashlib.sha256(self.archive.read_bytes()).hexdigest(),
            "bytes": self.archive.stat().st_size,
        }
        self.manifest.write_text(json.dumps(self.metadata), encoding="utf-8")
        patcher = patch.object(cloud_data, "MANIFEST_PATH", self.manifest)
        patcher.start()
        self.addCleanup(patcher.stop)
        environment = patch.dict("os.environ", {}, clear=True)
        environment.start()
        self.addCleanup(environment.stop)

    def test_cold_install_reuse_and_repair(self):
        installed = cloud_data.dataset_directory(self.local, install=True)
        self.assertTrue(cloud_data.complete(installed))
        with patch.object(cloud_data, "urlopen", side_effect=AssertionError("Cache should be reused")):
            self.assertEqual(installed, cloud_data.dataset_directory(self.local, install=True))
        (installed / "districts.geojson").unlink()
        self.assertEqual(installed, cloud_data.dataset_directory(self.local, install=True))
        self.assertTrue(cloud_data.complete(installed))

    def test_bad_sha_does_not_publish_cache(self):
        self.metadata["sha256"] = "0" * 64
        self.manifest.write_text(json.dumps(self.metadata), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            cloud_data.dataset_directory(self.local, install=True)
        self.assertEqual(list(self.local.iterdir()), [])
