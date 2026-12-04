"""Transport tests: arbitrary bytes deliberately are not valid scientific annotations."""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from zf_cht_cell_counter.data import package as packaging, download
from zf_cht_cell_counter.utils.input_rules import BLOCKED_IMAGE_SUFFIXES


def triplet(root, name, payload=b'image'):
    root.mkdir(parents=True, exist_ok=True)
    image = root / name
    image.write_bytes(payload)
    image.with_suffix('.json').write_bytes(b'not JSON and never parsed')
    image.with_name(image.stem + '_seg.npy').write_bytes(b'not NPY and never loaded')
    return image


def fixture(root):
    sources = {}
    for group in packaging.GROUPS:
        sources[group] = {}
        for split in ('train', 'test', 'validation'):
            folder = root / group / split
            sources[group][split] = [str(folder.relative_to(root))]
            for name in ('b.TIF', 'a.png'):
                triplet(folder, name, f'{group}/{split}/{name}'.encode())
    return sources


class PackagingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.sources = fixture(self.root)

    def package(self, **kwargs):
        output = self.root / 'upload'
        with contextlib.redirect_stdout(io.StringIO()):
            report = packaging.package(self.sources, output, base=self.root, **kwargs)
        return output, report

    @patch.dict(os.environ, {'ZF_CHT_DATASET_DOI': ''})
    def test_mapping_triplet_bytes_and_manifest(self):
        output, report = self.package()
        self.assertEqual(report['complete_triplets'], 24)
        manifest = json.loads((output / 'dataset-manifest.json').read_text())
        self.assertNotIn(str(self.root), json.dumps(manifest))
        self.assertIsNone(manifest['doi'])
        self.assertEqual(report['zip_count'], 2)
        self.assertEqual(report['upload_file_count'], 3)
        with zipfile.ZipFile(output / 'zf-cell-counter-data-001.zip') as archive:
            self.assertEqual(len(archive.namelist()), 72)
            for group, dataset in packaging.GROUPS.items():
                for split in packaging.SPLITS:
                    folder = self.root / group / split
                    for file in folder.iterdir():
                        member = f'{packaging.ROOT}/{dataset}/{split}/{file.name}'
                        self.assertEqual(archive.read(member), file.read_bytes())
        for entry in manifest['archives']:
            self.assertEqual(entry['bytes'], (output / entry['filename']).stat().st_size)
            self.assertEqual(entry['sha256'], packaging.sha256(output / entry['filename']))

    def test_extensions_block_list_and_incomplete_orphans(self):
        folder = self.root / 'keyence/train'
        for extension in ('.PNG', '.tIf', '.TIFF', '.Nd2'):
            triplet(folder, 'extra' + extension.lower()[1:] + extension)
        for suffix in BLOCKED_IMAGE_SUFFIXES:
            if Path(suffix).suffix.lower() in packaging.IMAGE_EXTENSIONS:
                triplet(folder, 'blocked' + suffix)
        triplet(folder, 'unsupported.jpg')
        (folder / 'incomplete.tif').write_bytes(b'x')
        (folder / 'incomplete.json').write_bytes(b'x')
        (folder / 'orphan.json').write_bytes(b'x')
        (folder / 'orphan_seg.npy').write_bytes(b'x')
        samples, report, _ = packaging.inventory(self.sources, self.root)
        self.assertIs(packaging.BLOCKED_IMAGE_SUFFIXES, BLOCKED_IMAGE_SUFFIXES)
        self.assertEqual(len(samples), 28)
        self.assertEqual(report['incomplete'], [{'image': str(folder/'incomplete.tif'), 'missing': ['incomplete_seg.npy']}])
        self.assertIn(str(folder/'orphan.json'), report['orphans'])
        self.assertIn(str(folder/'orphan_seg.npy'), report['orphans'])
        self.assertFalse(any('blocked' in s['relative'] for s in samples))

    def test_examples_deterministic_validation_first_and_short(self):
        samples, report, _ = packaging.inventory(self.sources, self.root)
        chosen = packaging.select_examples(list(reversed(samples)), report)
        self.assertEqual(len(chosen), 8)
        for group in packaging.GROUPS:
            subset = [s for s in chosen if s['group'] == group]
            self.assertEqual([(s['split'], s['relative']) for s in subset], [('validation','a.png'), ('validation','b.TIF')])
        remaining = [s for s in samples if s['group'] != 'keyence' or s['split'] == 'test' and s['relative'] == 'a.png']
        chosen = packaging.select_examples(remaining, report)
        self.assertEqual(len(chosen), 7)
        self.assertTrue(report['short_examples'])

    def test_example_fallback_collision_keeps_both(self):
        samples, report, _ = packaging.inventory(self.sources, self.root)
        samples = [s for s in samples if s['relative'] == 'a.png']
        examples = packaging.select_examples(samples, report)
        entry = packaging.write_archive(self.root, 'examples.zip', 'examples', examples)
        self.assertEqual(entry['member_count'], 24)
        with zipfile.ZipFile(self.root/'examples.zip') as archive:
            self.assertIn(f'{packaging.ROOT}/keyence/example/test/a.png', archive.namelist())
            self.assertIn(f'{packaging.ROOT}/keyence/example/validation/a.png', archive.namelist())

    def test_parts_soft_target_and_oversized_triplet(self):
        output, report = self.package(target_bytes=1)
        self.assertEqual(len(report['oversized_triplets']), 24)
        parts = [e for e in report['archives'] if e['classification'] == 'data']
        self.assertEqual(len(parts), 24)
        for entry in parts:
            with zipfile.ZipFile(output/entry['filename']) as archive:
                self.assertEqual(len(archive.namelist()), 3)
        # Exact sum of two triplets permits two, but not three, per part.
        samples, _, _ = packaging.inventory(self.sources, self.root)
        target = sum(p.stat().st_size for s in samples[:2] for p in s['files'])
        other = self.root/'other'
        with contextlib.redirect_stdout(io.StringIO()):
            result = packaging.package(self.sources, other, target, base=self.root)
        with zipfile.ZipFile(other/result['archives'][0]['filename']) as archive:
            self.assertEqual(len(archive.namelist()), 6)

    def test_missing_directory_and_nonempty_output(self):
        self.sources['keyence']['train'] = ['missing']
        with self.assertRaisesRegex(ValueError, 'Missing source'):
            self.package()
        self.sources = fixture(self.root)
        self.package()
        with self.assertRaisesRegex(ValueError, 'empty'):
            self.package()

    def test_quota_and_file_limits(self):
        entries = [{'bytes': 1} for _ in range(100)]
        total, errors = packaging.check_limits(entries, 1, 50_000_000_000)
        self.assertEqual(total, 101)
        self.assertIn('100 upload files', ' '.join(errors))
        entries = [{'bytes': 30_000_000_000}, {'bytes': 30_000_000_000}]
        total, errors = packaging.check_limits(entries, 1, packaging.DEFAULT_QUOTA)
        self.assertIn('Splitting into more ZIPs will not fix', ' '.join(errors))
        self.assertFalse(packaging.check_limits(entries, 1, 100_000_000_000)[1])
        with self.assertRaisesRegex(ValueError, 'individual ZIP'):
            self.package(record_quota=1)
        report = json.loads((self.root/'upload/packaging-report.json').read_text())
        self.assertFalse(report['ready'])
        self.assertFalse(report['fits_configured_quota'])
        self.assertEqual(report['total_upload_bytes'], sum(e['bytes'] for e in report['archives']) + (self.root/'upload/dataset-manifest.json').stat().st_size)

    def test_packaging_rejects_actual_upload_file_overflow(self):
        folder = self.root/'keyence/train'
        for index in range(76):
            triplet(folder, f'additional-{index}.png')
        with self.assertRaisesRegex(ValueError, '100 upload files'):
            self.package(target_bytes=1)
        report = json.loads((self.root/'upload/packaging-report.json').read_text())
        self.assertEqual(report['upload_file_count'], 102)
        self.assertFalse(report['within_file_limit'])
        self.assertFalse(report['ready'])

    def test_multiple_folders_and_nested_relative_paths(self):
        folder = self.root/'extra'
        triplet(folder/'nested', 'fish.nd2')
        self.sources['keyence']['test'].append(str(folder))
        output, _ = self.package()
        with zipfile.ZipFile(output/'zf-cell-counter-data-001.zip') as archive:
            self.assertIn(f'{packaging.ROOT}/keyence/test/nested/fish.nd2', archive.namelist())


class DownloadTests(unittest.TestCase):
    def test_safe_extraction_and_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root/'test.zip'
            with zipfile.ZipFile(archive, 'w') as z:
                z.writestr('../escaped', b'bad')
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                download.extract_archive(archive, root/'out')
            self.assertFalse((root/'escaped').exists())
            with zipfile.ZipFile(archive, 'w') as z:
                z.writestr('nested/file', b'good')
            download.extract_archive(archive, root/'out')
            download.extract_archive(archive, root/'out')
            target = root/'out/nested/file'
            target.write_bytes(b'preserve')
            with self.assertRaisesRegex(ValueError, 'overwrite'):
                download.extract_archive(archive, root/'out')
            self.assertEqual(target.read_bytes(), b'preserve')
            target.unlink()
            (root/'out/nested').rmdir()
            (root/'out/nested').symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                download.extract_archive(archive, root/'out')

    def test_download_checks_size_hash_and_reuses_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'a.zip'
            data = b'archive bytes'
            digest = hashlib.sha256(data).hexdigest()
            for size, checksum in ((1, digest), (len(data), '0'*64)):
                with patch.object(download, 'open_url', return_value=io.BytesIO(data)):
                    with self.assertRaisesRegex(ValueError, 'mismatch'):
                        download.download_file('http://fixture', target, size, checksum)
                self.assertFalse(target.exists())
            with patch.object(download, 'open_url', return_value=io.BytesIO(data)):
                download.download_file('http://fixture', target, len(data), digest)
            with patch.object(download, 'open_url', side_effect=AssertionError('cache not reused')):
                download.download_file('http://fixture', target, len(data), digest)

    def test_download_without_usable_doi_has_no_side_effects(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(download, 'open_url') as http:
            root = Path(tmp)
            for value in ('', '  ', 'invalid'):
                with self.subTest(value=value), patch.dict(os.environ, {'ZF_CHT_DATASET_DOI': value}):
                    with self.assertRaisesRegex(ValueError, 'ZF_CHT_DATASET_DOI'):
                        download.fetch('examples', root/'out', root/'cache')
            http.assert_not_called()
            self.assertEqual(list(root.iterdir()), [])

    @patch.dict(os.environ, {'ZF_CHT_DATASET_DOI': '10.5281/zenodo.1'})
    def test_installed_cli_end_to_end_at_http_boundary(self):
        """Both installed commands, fake record API, real streamed archive bytes."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = fixture(root)
            (root/'keyence/train/missing.tif').write_bytes(b'incomplete')
            before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
            config = root/'sources.json'
            config.write_text(json.dumps(sources))
            result = subprocess.run(['zf_package_data', '--sources', str(config), '--output', str(root/'release'), '--zip-target-bytes', '160'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            release = root/'release'
            manifest = json.loads((release/'dataset-manifest.json').read_text())
            self.assertEqual(manifest['doi'], os.environ['ZF_CHT_DATASET_DOI'])
            requested = []
            record = {'files': [{'key': p.name, 'links': {'self': 'http://fixture/'+p.name}} for p in release.iterdir() if p.name != 'packaging-report.json']}

            def open_fixture(url):
                requested.append(url.rsplit('/',1)[-1])
                if '/api/records/' in url:
                    self.assertEqual(url, 'https://zenodo.org/api/records/1')
                    return io.BytesIO(json.dumps(record).encode())
                return (release/url.rsplit('/',1)[-1]).open('rb')

            # Invoke the installed entry point with only HTTP I/O replaced. No
            # manifest injection or bypass of selection/integrity/extraction.
            from importlib.metadata import distribution
            entry = next(e for e in distribution('zf_cht_cell_counter').entry_points if e.name == 'zf_download_data').load()
            for mode, kind in [('examples','examples'), ('all','data')]:
                requested.clear()
                dest = root/mode
                with patch.object(download, 'open_url', side_effect=open_fixture), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(entry([mode, '--destination', str(dest), '--cache-dir', str(root/'cache'), '--yes']), 0)
                selected = [e for e in manifest['archives'] if e['classification'] == kind]
                self.assertEqual(set(n for n in requested if n.endswith('.zip')), {e['filename'] for e in selected})
                for e in selected:
                    with zipfile.ZipFile(release/e['filename']) as archive:
                        for name in archive.namelist():
                            self.assertEqual((dest/name).read_bytes(), archive.read(name))
                if mode == 'examples':
                    self.assertEqual(len(list(dest.rglob('*.json'))), 8)
                    self.assertTrue((dest/packaging.ROOT/'chem_screen/large_imgs/example/a.png').is_file())
                else:
                    self.assertEqual(len(list(dest.rglob('*.json'))), 24)
                    self.assertFalse(any(p.name == 'example' for p in dest.rglob('*')))
            self.assertTrue(all(p.read_bytes() == data for p, data in before.items()))


if __name__ == '__main__':
    unittest.main()
