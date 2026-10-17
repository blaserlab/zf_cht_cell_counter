import contextlib
import hashlib
import io
import json
import tempfile
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from zf_cht_cell_counter.data.config import (
    DATASETS,
    SPLITS,
    MANIFEST_FILENAME,
)
from zf_cht_cell_counter.data.package import inventory, package, sha256
from zf_cht_cell_counter.data.download import (
    download_file,
    extract_archive,
    fetch,
    published_files,
    validate_manifest,
)
from zf_cht_cell_counter.utils.input_rules import BLOCKED_IMAGE_SUFFIXES


class DataTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.sources = {
            d: {s: [str(self.root / d / s)] for s in SPLITS} for d in DATASETS
        }
        self.sources["chem_screen_large_files"] = {s: [] for s in SPLITS}
        for d in DATASETS:
            for s in SPLITS:
                folder = Path(self.sources[d][s][0])
                folder.mkdir(parents=True)
                for index in range(3):
                    self.sample(folder, f"sample{index}")

    def sample(self, folder, stem):
        # Packaging copies bytes without loading potentially pickled annotations.
        (folder / f"{stem}.png").write_bytes(b"original image " + stem.encode())
        (folder / f"{stem}.json").write_text(
            '{"shapes": [{"label": "tail", "points": [[0,0],[2,0],[0,2]]}]}'
        )
        (folder / f"{stem}_seg.npy").write_bytes(b"annotation fixture")

    def release(self, target=2048):
        out = self.root / "release"
        package(self.sources, out, target_bytes=target)
        return out, json.loads((out / MANIFEST_FILENAME).read_text())

    def test_shared_exclusions_and_pairing(self):
        folder = Path(self.sources["keyence"]["train"][0])
        for suffix in BLOCKED_IMAGE_SUFFIXES:
            (folder / ("derived" + suffix)).write_bytes(b"excluded")
        (folder / "notes.txt").write_text("unrelated")
        (folder / "orphan.json").write_text("{}")
        (folder / "orphan_seg.npy").write_bytes(b"no image")
        (folder / "missing.tiff").write_bytes(b"image without annotations")
        samples, report = inventory(self.sources)
        selected = samples["keyence"]["train"]
        self.assertEqual(len(selected), 4)
        self.assertEqual(len(selected[1]["files"]), 3)
        self.assertTrue(
            any("missing.json" in x["missing"] for x in report["missing_annotations"])
        )
        self.assertTrue(
            any("orphan_seg.npy" in x for x in report["orphan_annotations"])
        )
        self.assertFalse(report["errors"])

    def test_ambiguous_images_annotations_and_destination_conflicts(self):
        folder = Path(self.sources["keyence"]["train"][0])
        (folder / "sample0.tif").write_bytes(b"ambiguous")
        _, report = inventory(self.sources)
        self.assertTrue(any("Ambiguous image" in x for x in report["errors"]))
        (folder / "sample0.tif").unlink()
        (folder / "sample0.JSON").write_text("{}")
        _, report = inventory(self.sources)
        self.assertTrue(any("annotation" in x for x in report["errors"]))
        large = self.root / "large_files" / "train"
        large.mkdir(parents=True)
        self.sample(large, "sample0")
        self.sources["chem_screen_large_files"]["train"] = [str(large)]
        with self.assertRaisesRegex(ValueError, "Packaging blocked"):
            self.release()
        self.assertFalse(list((self.root / "release").glob("*.zip")))

    def test_layout_manifest_sharding_examples_and_source_preservation(self):
        large = self.root / "large_files" / "train"
        large.mkdir(parents=True)
        self.sample(large, "large_sample")
        self.sources["chem_screen_large_files"]["train"] = [str(large)]
        before = {p: sha256(p) for p in self.root.rglob("*") if p.is_file()}
        out, manifest = self.release(target=1)
        entries = validate_manifest(manifest)
        report = json.loads((out / "packaging-report.json").read_text())
        self.assertIn(
            {"group": "chem_screen_large_files", "dataset": "chem_screen",
             "split": "train", "path": str(large)}, report["source_folders"]
        )
        self.assertEqual(
            len([e for e in entries if e["classification"] == "example"]), 3
        )
        for entry in entries:
            self.assertEqual((out / entry["filename"]).stat().st_size, entry["bytes"])
            self.assertEqual(sha256(out / entry["filename"]), entry["sha256"])
            with zipfile.ZipFile(out / entry["filename"]) as archive:
                self.assertEqual(
                    set(archive.namelist()), {m["path"] for m in entry["members"]}
                )
                if entry["classification"] == "example":
                    self.assertEqual(len(archive.namelist()), 18)
                else:
                    self.assertEqual(
                        len(archive.namelist()), 3
                    )  # A whole sample per shard.
        names = [m["path"] for e in entries for m in e["members"]]
        self.assertIn("images/chem_screen/train/large_sample.png", names)
        self.assertFalse(any("/large_files/" in n for n in names))
        self.assertTrue(all(sha256(p) == h for p, h in before.items()))
        second = self.root / "release2"
        package(self.sources, second, target_bytes=1)
        again = json.loads((second / MANIFEST_FILENAME).read_text())
        self.assertEqual(
            [e["members"] for e in entries], [e["members"] for e in again["archives"]]
        )

    def test_missing_split_and_short_examples_are_reported(self):
        self.sources["uw_images"]["validation"] = []
        folder = Path(self.sources["keyence"]["test"][0])
        for p in folder.glob("sample[12]*"):
            p.unlink()
        _, report = inventory(self.sources)
        self.assertIn(
            "uw_images/validation: 0/2 complete examples available",
            report["short_examples"],
        )
        self.assertIn(
            "keyence/test: 1/2 complete examples available", report["short_examples"]
        )
        self.assertFalse(report["errors"])

    def test_extract_idempotent_and_conflict_preserved(self):
        out, manifest = self.release()
        entry = manifest["archives"][0]
        archive = out / entry["filename"]
        dest = self.root / "dest"
        extract_archive(archive, entry, dest)
        extract_archive(archive, entry, dest)
        conflict = dest / entry["members"][0]["path"]
        conflict.write_text("user data")
        with self.assertRaisesRegex(ValueError, "Conflicting destination"):
            extract_archive(archive, entry, dest)
        self.assertEqual(conflict.read_text(), "user data")

    def test_unsafe_zip_paths_links_and_wrong_contents(self):
        dest = self.root / "dest"
        dest.mkdir()
        payload = b"x"
        digest = hashlib.sha256(payload).hexdigest()
        for name in (
            "../escape",
            "/absolute",
            "images\\escape",
            "images/keyence/train/ok.png",
        ):
            archive = self.root / "unsafe.zip"
            with zipfile.ZipFile(archive, "w") as z:
                info = zipfile.ZipInfo(name)
                if name.endswith("ok.png"):
                    info.external_attr = 0o120777 << 16
                z.writestr(info, payload)
            entry = {"members": [{"path": name, "bytes": 1, "sha256": digest}]}
            with self.assertRaises(ValueError):
                extract_archive(archive, entry, dest)
        self.assertFalse((self.root / "escape").exists())
        out, manifest = self.release()
        entry = manifest["archives"][0]
        (dest / "images").symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            extract_archive(out / entry["filename"], entry, dest)

    def test_output_and_source_conflicts(self):
        with self.assertRaisesRegex(ValueError, "non-overlapping"):
            package(self.sources, Path(self.sources["keyence"]["train"][0]) / "output")
        out, _ = self.release()
        with self.assertRaisesRegex(ValueError, "empty output"):
            package(self.sources, out)

    def test_original_extensions_invalid_json_and_annotation_exclusions(self):
        folder = Path(self.sources["uw_images"]["train"][0])
        for ext in (".tif", ".tiff", ".jpeg", ".jpg", ".nd2", ".npy"):
            stem = "original" + ext[1:]
            self.sample(folder, stem)
            (folder / f"{stem}.png").rename(folder / f"{stem}{ext}")
        (folder / "sample0.json").write_text('{"unrelated": true}')
        samples, report = inventory(self.sources)
        self.assertEqual(len(samples["uw_images"]["train"]), 9)
        self.assertEqual(len(report["invalid_annotations"]), 1)
        out, manifest = self.release()
        names = [m["path"] for e in manifest["archives"] for m in e["members"]]
        self.assertNotIn("images/uw_images/train/sample0.json", names)
        self.assertIn("images/uw_images/train/sample0_seg.npy", names)
        self.assertIn("images/uw_images/train/originalnd2.nd2", names)

    def test_extraction_rejects_symlink_ancestor_and_changed_member(self):
        out, manifest = self.release()
        entry = manifest["archives"][0]
        real = self.root / "real"
        real.mkdir()
        link = self.root / "link"
        link.symlink_to(real, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            extract_archive(out / entry["filename"], entry, link / "nested")
        bad = self.root / "changed.zip"
        with zipfile.ZipFile(bad, "w") as z:
            for member in entry["members"]:
                z.writestr(member["path"], b"x" * member["bytes"])
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            extract_archive(bad, entry, self.root / "dest")
        self.assertFalse(list((self.root / "dest").rglob("*.png")))

    def test_cli_fetch_discovers_manifest_before_archives(self):
        from zf_cht_cell_counter.data.download import main

        out, _ = self.release()
        with self.server(out) as (url, requests):
            links = {p.name: f"{url}/{p.name}" for p in out.iterdir()}
            with (
                patch(
                    "zf_cht_cell_counter.data.download.published_files",
                    return_value=links,
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(
                    main(
                        [
                            "examples",
                            "--destination",
                            str(self.root / "dest"),
                            "--cache-dir",
                            str(self.root / "cache"),
                            "--yes",
                        ]
                    ),
                    0,
                )
            self.assertEqual(requests[0][0], "/" + MANIFEST_FILENAME)
            self.assertEqual(len(requests), 4)

    def test_malformed_manifest_and_duplicate_destinations(self):
        import copy

        out, manifest = self.release()
        with self.assertRaisesRegex(ValueError, "JSON object"):
            validate_manifest([])
        bad = copy.deepcopy(manifest)
        bad["archives"][0]["members"].append(bad["archives"][0]["members"][0])
        with self.assertRaisesRegex(ValueError, "Conflicting manifest"):
            validate_manifest(bad)
        for field, value in (
            ("filename", None), ("splits", "train"), ("splits", [["train"]]),
            ("splits", ["train", "train"]), ("sha256", 42),
            ("members", [None]), ("members", [{"bytes": 1}]),
            ("members", [{"bytes": 1, "sha256": "0" * 64}]),
        ):
            bad = copy.deepcopy(manifest)
            bad["archives"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_manifest(bad)
        bad = copy.deepcopy(manifest)
        del bad["archives"][0]["filename"]
        with self.assertRaises(ValueError):
            validate_manifest(bad)

    @contextlib.contextmanager
    def server(self, directory, range_support=True, truncate_first=False):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append((self.path, self.headers.get("Range")))
                path = directory / self.path.lstrip("/")
                if not path.is_file():
                    self.send_error(404)
                    return
                payload = path.read_bytes()
                start = 0
                if range_support and self.headers.get("Range"):
                    start = int(self.headers["Range"].split("=")[1].split("-")[0])
                    self.send_response(206)
                    self.send_header(
                        "Content-Range",
                        f"bytes {start}-{len(payload) - 1}/{len(payload)}",
                    )
                else:
                    self.send_response(200)
                self.send_header("Content-Length", str(len(payload) - start))
                self.end_headers()
                self.wfile.write(payload[start:17] if truncate_first and len(requests) == 1 else payload[start:])

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", requests
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_both_modes_and_cached_rerun_over_local_http(self):
        out, manifest = self.release()
        with self.server(out) as (url, requests):
            links = {p.name: f"{url}/{p.name}" for p in out.glob("*.zip")}
            with contextlib.redirect_stdout(io.StringIO()) as output:
                fetch(
                    "examples",
                    self.root / "dest",
                    self.root / "cache",
                    yes=True,
                    manifest=manifest,
                    links=links,
                )
                self.assertEqual(len(requests), 3)
                fetch(
                    "examples",
                    self.root / "dest",
                    self.root / "cache",
                    yes=True,
                    manifest=manifest,
                    links=links,
                )
                self.assertEqual(len(requests), 3)
                fetch(
                    "all",
                    self.root / "dest",
                    self.root / "cache",
                    yes=True,
                    manifest=manifest,
                    links=links,
                )
            self.assertIn("bytes", output.getvalue())
            self.assertEqual(
                len(list((self.root / "dest/examples").rglob("*.png"))), 18
            )
            self.assertEqual(len(list((self.root / "dest/images").rglob("*.png"))), 27)

    def test_resume_fallback_and_checksum_failure(self):
        payload = self.root / "payload"
        payload.write_bytes(b"abcdef" * 100)
        digest = sha256(payload)
        for supported in (True, False):
            destination = self.root / f"cached-{supported}"
            destination.with_name(destination.name + ".part").write_bytes(
                payload.read_bytes()[:17]
            )
            with self.server(self.root, supported) as (url, requests):
                download_file(
                    f"{url}/payload", destination, payload.stat().st_size, digest
                )
                self.assertEqual(requests[0][1], "bytes=17-")
            self.assertEqual(destination.read_bytes(), payload.read_bytes())
        with self.server(self.root) as (url, _):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                download_file(f"{url}/payload", self.root / "bad", 600, "0" * 64)
        self.assertFalse((self.root / "bad").exists())
        self.assertFalse((self.root / "bad.part").exists())

    def test_interrupted_http_transfer_retains_partial_then_resumes(self):
        payload = self.root / "payload"
        payload.write_bytes(b"abcdef" * 100)
        destination = self.root / "interrupted"
        with self.server(self.root, truncate_first=True) as (url, requests):
            with self.assertRaisesRegex(ValueError, "Incomplete download retained"):
                download_file(f"{url}/payload", destination, 600, sha256(payload))
            self.assertEqual(destination.with_name("interrupted.part").stat().st_size, 17)
            self.assertFalse(destination.exists())
            download_file(f"{url}/payload", destination, 600, sha256(payload))
            self.assertEqual(requests[1][1], "bytes=17-")
        self.assertEqual(destination.read_bytes(), payload.read_bytes())

    def test_published_manifest_discovery_and_unpublished_message(self):
        from urllib.error import HTTPError

        with patch(
            "zf_cht_cell_counter.data.download.open_url",
            side_effect=HTTPError("url", 404, "missing", {}, None),
        ):
            with self.assertRaisesRegex(ValueError, "unpublished"):
                published_files()
        response = io.BytesIO(
            json.dumps(
                {
                    "files": [
                        {
                            "key": MANIFEST_FILENAME,
                            "links": {"self": "https://example.test/file"},
                        }
                    ]
                }
            ).encode()
        )
        with patch("zf_cht_cell_counter.data.download.open_url", return_value=response):
            self.assertEqual(
                published_files()[MANIFEST_FILENAME], "https://example.test/file"
            )


if __name__ == "__main__":
    unittest.main()
