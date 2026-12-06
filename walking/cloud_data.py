"""Install the pinned public walking dataset into a versioned local cache."""

import hashlib
from http.client import HTTPException
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.request import urlopen
from zipfile import ZipFile

FILES = ("walking.graphml", "scenery_edges.json", "districts.geojson", "scenery_features.geojson")
MANIFEST_PATH = Path(__file__).with_name("cloud_data_manifest.json")
_install_lock = Lock()


def complete(directory):
    return all((directory / name).is_file() for name in FILES)


def dataset_directory(local, *, install=False):
    if complete(local):
        return local
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    cache = local / f"release-{manifest['sha256']}"
    if not install or complete(cache):
        return cache
    # Serialize cold starts across Streamlit sessions in this process.
    with _install_lock:
        if not complete(cache):
            try:
                _install(cache, manifest)
            except HTTPException as error:
                raise OSError("보행 데이터 전송이 중단되었습니다.") from error
    return cache


def _install(cache, manifest):
    cache.parent.mkdir(parents=True, exist_ok=True)
    url = os.environ.get("WALKING_DATA_URL", manifest["url"])
    digest = hashlib.sha256()
    size = 0
    with TemporaryDirectory(dir=cache.parent) as scratch:
        scratch = Path(scratch)
        archive = scratch / "walking.zip"
        with urlopen(url, timeout=25) as response, archive.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                size += len(chunk)
                if size > manifest["bytes"]:
                    raise ValueError("보행 데이터 압축 파일 크기가 예상과 다릅니다.")
                digest.update(chunk)
                output.write(chunk)
        if size != manifest["bytes"] or digest.hexdigest() != manifest["sha256"]:
            raise ValueError("보행 데이터의 SHA-256 검증에 실패했습니다.")

        prepared = scratch / "dataset"
        prepared.mkdir()
        with ZipFile(archive) as bundle:
            for name in (*FILES, "DATA-LICENSE.txt"):
                with bundle.open(name) as source, (prepared / name).open("wb") as output:
                    shutil.copyfileobj(source, output)
        # Readers only see the release directory after all files are present.
        if cache.exists() and not complete(cache):
            cache.rename(scratch / "incomplete")
        try:
            prepared.rename(cache)
        except OSError:
            if not complete(cache):
                raise
