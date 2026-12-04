import json
import contextlib
import io
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from zf_cht_cell_counter.config.model_setup import get_cached_file, load_model


class ModelFileResolutionTests(unittest.TestCase):
    def test_authoritative_release_paths_and_revision(self):
        from zf_cht_cell_counter.config import model_setup as models

        expected = {
            "KEYENCE_GLOBAL_DEFAULT": {
                "manifest_hspc": "models/keyence/geometry.json",
                "model_hspc": "models/keyence/hspc/best_Unet_tail_pick_red_original_04062026.json",
                "manifest_cht": "models/keyence/geometry.json",
                "model_cht": "models/keyence/cht/best_Unet_tail_pick_red_original_04062026.json",
            },
            "CS_GLOBAL_DEFAULT": {
                "manifest_hspc": "models/chem_screen/geom_config.json",
                "model_hspc": "models/chem_screen/hspc/best_Unet_hspc_pick_red_normalize_original_04142026.json",
                "manifest_cht": "models/chem_screen/geom_config.json",
                "model_cht": "models/chem_screen/cht/best_Unet_tail_pick_red_original_rotation_04072026.json",
                "model_cht_large": "models/chem_screen/cht_large/best_Unet_tail_pick_red_original_rotation_04072026.json",
            },
            "COMBINED_GLOBAL_DEFAULT": {
                "manifest_hspc": "models/combined/geom_config.json",
                "model_hspc": "models/combined/hspc/best_Unet_hspc_pick_red_normalize_original_04152026.json",
            },
        }
        revision = "7342210a59633f2942931a05416d2b1f4f2272c1"
        self.assertEqual(models.HF_REVISION_DEFAULT, revision)
        self.assertEqual((models.HF_ID_DEFAULT, models.HF_REPO_DEFAULT), ("OSUblaserlab", "zf_cht_cell_counter"))
        hub = types.SimpleNamespace(hf_hub_download=unittest.mock.Mock(return_value="/cache/file"))
        with patch.dict(sys.modules, {"huggingface_hub": hub}):
            for name, paths in expected.items():
                self.assertEqual(getattr(models, name), paths)
                for filename in paths.values():
                    models.get_cached_file(filename, hf_id=models.HF_ID_DEFAULT, hf_repo=models.HF_REPO_DEFAULT)
                    hub.hf_hub_download.assert_called_with(
                        repo_id="OSUblaserlab/zf_cht_cell_counter", filename=filename, revision=revision, token=False,
                    )

    def test_no_local_mirror_uses_hugging_face_cache(self):
        calls = []

        def fake_download(**kwargs):
            calls.append(kwargs)
            return "/tmp/hf-cache/snapshots/abc/models/keyence/model.json"

        fake_hub = types.SimpleNamespace(hf_hub_download=fake_download)
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
            result = get_cached_file(
                "models/keyence/model.json",
                hf_id="owner",
                hf_repo="repo",
                revision="abc123",
            )

        self.assertEqual(calls[0]["filename"], "models/keyence/model.json")
        self.assertEqual(len(calls), 1)
        self.assertEqual(
            result.as_posix(),
            "/tmp/hf-cache/snapshots/abc/models/keyence/model.json",
        )

    def test_hub_relative_path_and_revision_are_preserved(self):
        calls = []

        def fake_download(**kwargs):
            calls.append(kwargs)
            return "/tmp/hf-cache/snapshots/abc/models/keyence/model.json"

        fake_hub = types.SimpleNamespace(hf_hub_download=fake_download)
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
            result = get_cached_file(
                "models/keyence/model.json",
                hf_id="owner",
                hf_repo="repo",
                revision="abc123",
            )

        self.assertEqual(
            calls,
            [
                {
                    "repo_id": "owner/repo",
                    "token": None,
                    "filename": "models/keyence/model.json",
                    "revision": "abc123",
                }
            ],
        )
        self.assertEqual(result.name, "model.json")

    def test_fallback_is_lazy_and_preserves_unmapped_errors(self):
        from zf_cht_cell_counter.config import model_setup as models
        from huggingface_hub.errors import LocalEntryNotFoundError
        error = LocalEntryNotFoundError("offline and uncached")
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "model.json"
            local.write_text("{}")
            hub = types.SimpleNamespace(hf_hub_download=unittest.mock.Mock(return_value="/cache/model.json"))
            with patch.dict(sys.modules, {"huggingface_hub": hub}), patch.object(models, "_local_files") as mapping:
                get_cached_file("model.json", hf_id="owner", hf_repo="repo")
                mapping.assert_not_called()
                hub.hf_hub_download.side_effect = error
                mapping.return_value = {"model.json": str(local)}
                with contextlib.redirect_stderr(io.StringIO()) as messages:
                    self.assertEqual(get_cached_file("model.json", hf_id="owner", hf_repo="repo"), local)
                self.assertIn("[model fallback]", messages.getvalue())
                self.assertIn(str(local), messages.getvalue())
                mapping.return_value = {}
                with self.assertRaises(LocalEntryNotFoundError) as caught:
                    get_cached_file("model.json", hf_id="owner", hf_repo="repo")
                self.assertIs(caught.exception, error)

    def test_fallback_metadata_and_checkpoint_still_try_hub(self):
        from zf_cht_cell_counter.config import model_setup as models
        from huggingface_hub.errors import LocalEntryNotFoundError
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "model.json"
            ckpt = Path(tmp) / "weights.pth"
            ckpt.touch()
            local.write_text(json.dumps({"best_model_path": "/old/weights.pth",
                "aug_type": "original", "rgb_to_grey": "pick_red",
                "train_dim": 32, "best_threshold": 0.5}))
            download = unittest.mock.Mock(side_effect=LocalEntryNotFoundError("offline"))
            hub = types.SimpleNamespace(hf_hub_download=download)
            mapping = {"models/test/model.json": str(local), "models/test/weights.pth": str(ckpt)}
            with patch.dict(sys.modules, {"huggingface_hub": hub}), patch.object(models, "_local_files", return_value=mapping):
                with contextlib.redirect_stderr(io.StringIO()) as messages:
                    resolved = get_cached_file("models/test/model.json", hf_id="owner", hf_repo="repo")
                    meta = load_model(model_path=resolved, kind="hspc", name="hspc_model",
                                      hf_id="owner", hf_repo="repo", pretrained=True)
            self.assertEqual(meta.checkpoint_path, ckpt)
            self.assertEqual([call.kwargs["filename"] for call in download.call_args_list],
                             ["models/test/model.json", "models/test/weights.pth"])

    def test_transport_timeout_falls_back_but_invalid_input_propagates(self):
        from huggingface_hub import __version__ as hub_version
        if hub_version.startswith("0."):
            from requests.exceptions import ReadTimeout
        else:
            from httpx import ReadTimeout

        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "model.json"
            local.write_text("{}")
            with patch("zf_cht_cell_counter.config.model_setup._local_files",
                       return_value={"model.json": local}), patch("huggingface_hub.hf_hub_download") as download:
                download.side_effect = ReadTimeout("timed out")
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(get_cached_file("model.json", hf_id="owner", hf_repo="repo"), local)
                download.side_effect = ValueError("invalid revision")
                with self.assertRaisesRegex(ValueError, "invalid revision"):
                    get_cached_file("model.json", hf_id="owner", hf_repo="repo")

    def test_model_json_uses_sibling_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_json = root / "model.json"
            checkpoint = root / "trained_ckpt.pth"
            checkpoint.touch()
            model_json.write_text(
                json.dumps(
                    {
                        "best_model_path": "/obsolete/lab/path/trained_ckpt.pth",
                        "architecture": "Unet",
                        "aug_type": "original",
                        "rgb_to_grey": "pick_red",
                        "train_dim": 640,
                        "best_threshold": 0.5,
                    }
                ),
                encoding="utf-8",
            )

            meta = load_model(
                model_path=model_json,
                kind="cht",
                name="cht_model",
                hf_id="owner",
                hf_repo="repo",
            )

        self.assertEqual(meta.checkpoint_path, checkpoint.resolve())
        self.assertEqual(meta.architecture, "Unet")
        self.assertEqual(meta.rgb_to_grey, "pick_red")

    def test_hub_filename_cannot_be_shadowed_by_local_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "model.json"
            local.write_text("local file must not replace a pretrained model")
            fake_hub = types.SimpleNamespace(
                hf_hub_download=lambda **kw: "/cache/snapshots/sha/model.json"
            )
            with patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
                with self.assertRaisesRegex(ValueError, "repository-relative"):
                    get_cached_file(local, hf_id="owner", hf_repo="repo")
                result = get_cached_file(
                    local, hf_id="owner", hf_repo="repo", allow_local=True
                )
                self.assertEqual(result, local)
            with self.assertRaises(FileNotFoundError):
                get_cached_file(
                    Path(tmp) / "missing.pth",
                    hf_id="owner",
                    hf_repo="repo",
                    allow_local=True,
                )

    def test_pipeline_families_use_same_hub_revision_for_json_and_checkpoint(self):
        from argparse import Namespace
        from zf_cht_cell_counter.config import model_setup
        import contextlib
        import io

        with tempfile.TemporaryDirectory() as tmp:
            calls = []

            def download(**kwargs):
                calls.append(kwargs)
                path = Path(tmp) / "snapshots" / "cache" / "snapshots" / kwargs["revision"] / kwargs["filename"]
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.suffix == ".json":
                    if path.name in ("geometry.json", "geom_config.json"):
                        value = {
                            "patch_height": 16,
                            "cht_final_dim": 32,
                            "cutoff": 640 if "keyence" in str(path) else 2048,
                        }
                    else:
                        value = {
                            "best_model_path": "/obsolete/lab/checkpoint.pth",
                            "architecture": "Unet",
                            "aug_type": "original",
                            "rgb_to_grey": "pick_red",
                            "train_dim": 32,
                            "best_threshold": 0.5,
                            "med_cell_area": 10,
                            "ninety_five_perc_area": 20,
                            "patch_height": 16,
                        }
                    path.write_text(json.dumps(value))
                else:
                    path.touch()
                return str(path)

            fake_hub = types.SimpleNamespace(hf_hub_download=download)
            with (
                patch.dict(sys.modules, {"huggingface_hub": fake_hub}),
                patch.object(model_setup, "HF_REVISION_DEFAULT", "selectedsha"),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                for family in ("keyence", "chem_screen", "combined"):
                    cfg = model_setup.load_pipeline_cfg(Namespace(img_type=family))
                    self.assertTrue(cfg.cht.checkpoint_path.is_file())
                    self.assertTrue(cfg.hspc.checkpoint_path.is_file())
                # Training starting-model selection uses the same Hub flow.
                cfg = model_setup.load_pipeline_cfg(
                    Namespace(
                        cht_starting_model="keyence", hspc_starting_model="keyence"
                    )
                )
                self.assertTrue(cfg.cht.checkpoint_path.is_file())
            self.assertTrue(all(c["revision"] == "selectedsha" for c in calls))
            self.assertTrue(
                all(c["repo_id"] == "OSUblaserlab/zf_cht_cell_counter" for c in calls)
            )
            self.assertTrue(
                any(c["filename"] == "models/keyence/cht/checkpoint.pth" for c in calls)
            )

    def test_self_trained_bundle_in_snapshots_folder_remains_local(self):
        from argparse import Namespace
        from zf_cht_cell_counter.config.model_setup import load_pipeline_cfg
        import contextlib
        import io

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "snapshots" / "training-run"
            root.mkdir(parents=True)
            (root / "local.pth").touch()
            model = {
                "model_path": "local.pth",
                "architecture": "Unet",
                "aug_type": "original",
                "rgb_to_grey": "rgb",
                "train_dim": 32,
                "best_threshold": 0.5,
            }
            bundle = root / "bundle.json"
            bundle.write_text(
                json.dumps(
                    {
                        "cht_final_dim": 32,
                        "patch_height": 16,
                        "cutoff": 640,
                        "cht_model": model,
                        "hspc_model": model,
                    }
                )
            )
            with (
                patch.dict(sys.modules, {"huggingface_hub": types.SimpleNamespace()}),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                cfg = load_pipeline_cfg(
                    Namespace(img_type="self_trained", json_path=str(bundle))
                )
            self.assertEqual(cfg.cht.checkpoint_path, root / "local.pth")
            self.assertEqual(cfg.hspc.checkpoint_path, root / "local.pth")


if __name__ == "__main__":
    unittest.main()
