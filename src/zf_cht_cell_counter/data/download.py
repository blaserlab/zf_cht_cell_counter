"""Download and extract examples or full data from the published Zenodo record."""

import argparse
import json
import shutil
import stat
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

from .config import MANIFEST_FILENAME, dataset_doi
from .package import sha256


def open_url(url):
    if not url.startswith(("https://", "http://")):
        raise ValueError("Only HTTP(S) download links are supported")
    return urlopen(url, timeout=60)


def published_files():
    doi = dataset_doi()
    if doi is None:
        raise ValueError("No dataset DOI is configured. Set ZF_CHT_DATASET_DOI to the published dataset DOI.")
    record_id = doi.rsplit(".", 1)[-1]
    try:
        with open_url(f"https://zenodo.org/api/records/{record_id}") as response:
            record = json.load(response)
    except HTTPError as error:
        if error.code in (401, 403, 404):
            raise ValueError(f"Zenodo record {doi} is unpublished, private, or unavailable") from error
        raise
    links = {f["key"]: f["links"].get("content") or f["links"].get("self")
             for f in record.get("files", [])}
    if not links.get(MANIFEST_FILENAME):
        raise ValueError("Published record has no dataset-manifest.json; publish the release first")
    return links


def safe_path(name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name or str(path) != name:
        raise ValueError(f"Unsafe archive path: {name!r}")
    return path


def download_file(url, destination, size, checksum):
    destination = Path(destination)
    if destination.is_symlink():
        raise ValueError(f"Symlink cache file: {destination}")
    if destination.is_file() and destination.stat().st_size == size and sha256(destination) == checksum:
        return
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
        partial = Path(stream.name)
        try:
            with open_url(url) as response:
                shutil.copyfileobj(response, stream, 1024 * 1024)
            stream.close()
            if partial.stat().st_size != size or sha256(partial) != checksum:
                raise ValueError(f"Download byte size or SHA-256 mismatch: {destination.name}")
            partial.replace(destination)
        finally:
            partial.unlink(missing_ok=True)


def extract_archive(path, destination):
    root = Path(destination).resolve()
    root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as archive, tempfile.TemporaryDirectory(dir=root) as staging:
        targets = []
        for index, info in enumerate(archive.infolist()):
            relative = safe_path(info.filename)
            target = root.joinpath(*relative.parts)
            if not target.resolve().is_relative_to(root):
                raise ValueError(f"Unsafe extraction destination: {target}")
            if any(p.is_symlink() for p in [target, *target.parents]):
                raise ValueError(f"Symlink extraction destination: {target}")
            mode = stat.S_IFMT(info.external_attr >> 16)
            if mode not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise ValueError(f"Unsupported ZIP member: {info.filename}")
            if info.is_dir():
                continue
            staged = Path(staging) / str(index)
            with archive.open(info) as source, staged.open("wb") as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
            if target.exists() and (not target.is_file() or sha256(target) != sha256(staged)):
                raise ValueError(f"Refusing to overwrite different file: {target}")
            targets.append((staged, target))
        for staged, target in targets:
            target.parent.mkdir(parents=True, exist_ok=True)
            # Exclusive creation also protects a file created since preflight.
            try:
                with target.open("xb") as output, staged.open("rb") as source:
                    shutil.copyfileobj(source, output, 1024 * 1024)
            except FileExistsError:
                if not target.is_file() or target.is_symlink() or sha256(target) != sha256(staged):
                    raise ValueError(f"Refusing to overwrite different file: {target}")


def fetch(mode, destination, cache, *, yes=False):
    links = published_files()
    with open_url(links[MANIFEST_FILENAME]) as response:
        manifest = json.load(response)
    if manifest.get("schema_version") != 1:
        raise ValueError("Unsupported manifest schema version")
    kind = {"examples": "examples", "all": "data"}[mode]
    entries = [e for e in manifest["archives"] if e["classification"] == kind]
    if not entries:
        raise ValueError(f"No {kind} archives in manifest")
    for entry in entries:
        name = entry["filename"]
        if safe_path(name).name != name or not name.endswith(".zip") or not links.get(name):
            raise ValueError(f"Invalid or unavailable archive: {name}")
    print(f"{mode}: {len(entries)} ZIPs, {sum(e['bytes'] for e in entries):,} compressed bytes. Valid cached ZIPs are reused.", flush=True)
    if not yes and input("Download and extract? [y/N] ").strip().lower() not in ("y", "yes"):
        return
    cache = Path(cache).expanduser()
    cache.mkdir(parents=True, exist_ok=True)
    for entry in entries:
        path = cache / entry["filename"]
        download_file(links[entry["filename"]], path, entry["bytes"], entry["sha256"])
        extract_archive(path, destination)
        print(f"Verified and extracted {entry['filename']}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["examples", "all"])
    parser.add_argument("--destination", type=Path, default=Path("."))
    parser.add_argument("--cache-dir", type=Path, default=Path(".zf-data-cache"))
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    try:
        fetch(args.mode, args.destination, args.cache_dir, yes=args.yes)
    except (ValueError, KeyError, OSError, EOFError, URLError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Dataset download failed: {error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
