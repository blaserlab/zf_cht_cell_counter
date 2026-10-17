"""Explicit, verified Zenodo dataset downloads and safe extraction."""

import argparse
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import zipfile
from http.client import IncompleteRead
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlparse

from .config import DATASET_DOI, DATASETS, SPLITS, MANIFEST_FILENAME
from .package import sha256

CHUNK = 1024 * 1024


def open_url(url, headers=None):
    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError("Only HTTP(S) file links are supported")
    return urlopen(Request(url, headers=headers or {}), timeout=60)


def published_files():
    # Reserved Zenodo DOIs identify their record, not guessed archive URLs.
    record_id = DATASET_DOI.rsplit(".", 1)[-1]
    try:
        with open_url(f"https://zenodo.org/api/records/{record_id}") as response:
            record = json.load(response)
    except HTTPError as e:
        if e.code in (401, 403, 404):
            raise ValueError(
                f"Dataset record {DATASET_DOI} is unpublished, private, or unavailable. "
                "The maintainer must upload the ZIPs and manifest and publish the record."
            ) from e
        raise
    files = record.get("files") or []
    if not files:
        raise ValueError(f"Dataset record {DATASET_DOI} has no published files yet.")
    result = {}
    for f in files:
        name = f.get("key")
        link = f.get("links", {}).get("self") or f.get("links", {}).get("content")
        if name in result:
            raise ValueError(f"Duplicate published filename: {name}")
        if name and link:
            result[name] = link
    if MANIFEST_FILENAME not in result:
        raise ValueError(
            f"{MANIFEST_FILENAME} is unavailable in {DATASET_DOI}; upload it alongside the archives."
        )
    return result


def safe_path(name):
    if not isinstance(name, str):
        raise ValueError("Archive paths must be strings")
    p = PurePosixPath(name)
    if (
        not name
        or "\\" in name
        or ":" in name
        or p.is_absolute()
        or ".." in p.parts
        or str(p) != name
    ):
        raise ValueError(f"Unsafe archive path: {name!r}")
    return p


def validate_manifest(manifest):
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be a JSON object")
    if manifest.get("schema_version") != 1 or manifest.get("doi") != DATASET_DOI:
        raise ValueError("Unsupported manifest version or unexpected dataset DOI")
    entries = manifest.get("archives")
    if not isinstance(entries, list) or not entries:
        raise ValueError("Manifest contains no archives")
    names, paths = set(), set()
    examples = []
    for entry in entries:
        required = {"filename", "classification", "dataset", "splits", "bytes", "sha256", "extraction_root", "members"}
        if (
            not isinstance(entry, dict)
            or not required <= entry.keys()
            or not isinstance(entry.get("members"), list)
        ):
            raise ValueError("Invalid archive entry or member list")
        name = entry["filename"]
        if (
            safe_path(name).name != name
            or not name.endswith(".zip")
            or name.casefold() in names
        ):
            raise ValueError(f"Invalid/duplicate archive filename: {name}")
        names.add(name.casefold())
        if (
            entry["classification"] not in ("example", "full")
            or entry["dataset"] not in DATASETS
        ):
            raise ValueError("Invalid archive classification/dataset")
        prefix = "examples" if entry["classification"] == "example" else "images"
        if (
            entry.get("extraction_root") != prefix
            or not isinstance(entry["splits"], list)
            or any(not isinstance(s, str) or s not in SPLITS for s in entry["splits"])
            or len(entry["splits"]) != len(set(entry["splits"]))
        ):
            raise ValueError("Invalid extraction layout/splits")
        if entry["classification"] == "example":
            examples.append(entry["dataset"])
        for item in [entry] + entry["members"]:
            if (
                not isinstance(item, dict)
                or not {"bytes", "sha256"} <= item.keys()
                or type(item["bytes"]) is not int
                or item["bytes"] < 0
                or not isinstance(item["sha256"], str)
                or not re.fullmatch("[a-f0-9]{64}", item["sha256"])
            ):
                raise ValueError("Invalid size/checksum")
        for member in entry["members"]:
            parts = safe_path(member.get("path")).parts
            if (
                len(parts) != 4
                or parts[:2] != (prefix, entry["dataset"])
                or parts[2] not in entry["splits"]
            ):
                raise ValueError(f"Unexpected extraction layout: {member['path']}")
            key = member["path"].casefold()
            if key in paths:
                raise ValueError(f"Conflicting manifest destination: {member['path']}")
            paths.add(key)
    if sorted(examples) != sorted(DATASETS):
        raise ValueError(
            "Manifest must contain exactly one example archive per dataset"
        )
    if {e["dataset"] for e in entries if e["classification"] == "full"} != set(
        DATASETS
    ):
        raise ValueError("Manifest must contain full archives for all three datasets")
    return entries


def download_file(url, destination, size, checksum):
    """Keep verified ZIPs; resume a .part only when a valid byte range is returned."""
    destination = Path(destination)
    if destination.is_symlink():
        raise ValueError(f"Symlink cache destination: {destination}")
    if destination.exists():
        if destination.stat().st_size == size and sha256(destination) == checksum:
            return
        raise ValueError(
            f"Conflicting cached file: {destination}; move/remove it explicitly"
        )
    partial = destination.with_name(destination.name + ".part")
    if partial.is_symlink():
        raise ValueError(f"Symlink partial destination: {partial}")
    offset = partial.stat().st_size if partial.exists() else 0
    if offset == size and partial.exists():
        if sha256(partial) == checksum:
            partial.rename(destination)
            return
        partial.unlink()
        offset = 0
    if offset > size:
        partial.unlink()
        offset = 0
    try:
        response = open_url(
            url,
            {"Range": f"bytes={offset}-", "Accept-Encoding": "identity"}
            if offset
            else {"Accept-Encoding": "identity"},
        )
    except HTTPError as e:
        if offset and e.code == 416:
            partial.unlink()
            return download_file(url, destination, size, checksum)
        raise
    with response:
        if response.status == 206:
            content_range = response.headers.get("Content-Range", "")
            match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", content_range)
            if (
                not match
                or int(match[1]) != offset
                or int(match[3]) != size
                or not offset <= int(match[2]) < size
            ):
                raise ValueError("Server returned an inconsistent resume range")
        elif response.status == 200:
            offset = 0  # Server ignored Range: restart instead of appending.
        else:
            raise ValueError(f"Unexpected download status: {response.status}")
        written = offset
        with partial.open("ab" if offset else "wb") as stream:
            for block in iter(lambda: response.read(CHUNK), b""):
                written += len(block)
                if written > size:
                    raise ValueError("Download exceeds manifest byte size")
                stream.write(block)
    if partial.stat().st_size != size:
        raise ValueError(f"Incomplete download retained for resume: {partial}")
    if sha256(partial) != checksum:
        partial.unlink()
        raise ValueError(
            f"SHA-256 mismatch for {destination.name}; corrupt partial removed"
        )
    partial.rename(destination)


def destination_path(root, name):
    parts = safe_path(name).parts
    dest = root.joinpath(*parts)
    for path in [dest, *dest.parents]:
        if path.is_symlink():
            raise ValueError(f"Symlink extraction path: {path}")
    return dest


def extract_archive(path, entry, destination):
    """Preflight all members/conflicts, stage and verify, then exclusively create files."""
    root = Path(destination).absolute()
    expected = {m["path"]: m for m in entry["members"]}
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        actual = [i.filename for i in infos]
        if len(actual) != len(set(actual)) or set(actual) != set(expected):
            raise ValueError("ZIP members differ from manifest or contain duplicates")
        for info in infos:
            member = expected[info.filename]
            mode = info.external_attr >> 16
            if (
                info.is_dir()
                or (stat.S_IFMT(mode) not in (0, stat.S_IFREG))
                or info.flag_bits & 1
            ):
                raise ValueError(f"Unsupported ZIP member: {info.filename}")
            if info.file_size != member["bytes"]:
                raise ValueError(f"ZIP size mismatch: {info.filename}")
            dest = destination_path(root, info.filename)
            if dest.exists() and (
                not dest.is_file()
                or dest.stat().st_size != member["bytes"]
                or sha256(dest) != member["sha256"]
            ):
                raise ValueError(
                    f"Conflicting destination: {dest}; existing files were preserved"
                )
            for parent in dest.parents:
                if parent.exists() and not parent.is_dir():
                    raise ValueError(f"Extraction parent is a file: {parent}")
                if parent == root:
                    break
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".zf-extract-", dir=root) as staging:
            for index, info in enumerate(infos):
                member = expected[info.filename]
                tmp = Path(staging) / str(index)
                with archive.open(info) as source, tmp.open("wb") as target:
                    shutil.copyfileobj(source, target, CHUNK)
                if sha256(tmp) != member["sha256"]:
                    raise ValueError(f"Extracted checksum mismatch: {info.filename}")
            for index, info in enumerate(infos):
                dest = destination_path(root, info.filename)
                dest.parent.mkdir(parents=True, exist_ok=True)
                try:
                    # Atomic exclusive publication on the staging filesystem.
                    os.link(Path(staging) / str(index), dest)
                except FileExistsError:
                    member = expected[info.filename]
                    if (
                        dest.is_symlink()
                        or not dest.is_file()
                        or sha256(dest) != member["sha256"]
                    ):
                        raise ValueError(
                            f"Conflicting destination: {dest}; existing files were preserved"
                        )


def fetch(mode, destination, cache, *, yes=False, manifest=None, links=None):
    if mode not in ("examples", "all"):
        raise ValueError("Download mode must be examples or all")
    if manifest is None:
        links = published_files()
        with open_url(links[MANIFEST_FILENAME]) as response:
            # A malformed/unbounded response must not consume arbitrary memory.
            raw = response.read(64 * 1024**2 + 1)
        if len(raw) > 64 * 1024**2:
            raise ValueError("Manifest exceeds 64 MiB")
        manifest = json.loads(raw)
    entries = validate_manifest(manifest)
    selected = [
        e
        for e in entries
        if e["classification"] == ("example" if mode == "examples" else "full")
    ]
    size = sum(e["bytes"] for e in selected)
    unpacked = sum(m["bytes"] for e in selected for m in e["members"])
    print(
        f"{mode}: {len(selected)} archives, {size:,} bytes ({size / 1024**2:.2f} MiB) compressed; "
        f"{unpacked:,} bytes extracted. Verified cached archives are reused.",
        flush=True,
    )
    if not yes:
        if not sys.stdin.isatty():
            raise ValueError(
                "Download requires confirmation; use --yes after reviewing the displayed size"
            )
        if input("Download and extract? [y/N] ").strip().lower() not in ("y", "yes"):
            return
    cache = Path(cache).expanduser().absolute()
    if cache.is_symlink() or any(p.is_symlink() for p in cache.parents):
        raise ValueError("Cache path cannot contain symlinks")
    cache.mkdir(parents=True, exist_ok=True)
    for entry in selected:
        if not links or entry["filename"] not in links:
            raise ValueError(
                f"Published file unavailable: {entry['filename']}; finish uploading this release"
            )
    for entry in selected:
        path = cache / entry["filename"]
        download_file(links[entry["filename"]], path, entry["bytes"], entry["sha256"])
        extract_archive(path, entry, destination)
        print(f"Verified and extracted {entry['filename']}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode",
        choices=["examples", "all"],
        help="Three example ZIPs or all full-dataset ZIPs",
    )
    parser.add_argument(
        "--destination",
        type=Path,
        default=Path("."),
        help="Parent of examples/ or images/ (default: current directory)",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path(".zf-data-cache"),
        help="Keep verified ZIPs and resumable partials here",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Confirm download noninteractively; size is still printed",
    )
    args = parser.parse_args(argv)
    try:
        fetch(args.mode, args.destination, args.cache_dir, yes=args.yes)
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        URLError,
        zipfile.BadZipFile,
        IncompleteRead,
    ) as e:
        parser.exit(1, f"Dataset download failed: {e}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
