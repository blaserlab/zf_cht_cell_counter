import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from zf_cht_cell_counter.config.model_setup import get_cached_file, load_model


class ModelFileResolutionTests(unittest.TestCase):
    def test_no_local_mirror_uses_hugging_face_cache(self):
        calls = []

        def fake_download(**kwargs):
            calls.append(kwargs)
            return "/tmp/hf-cache/snapshots/abc/models/keyence/model.json"

        fake_hub = types.SimpleNamespace(hf_hub_download=fake_download)
        with patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
            result = get_cached_file(
                "models/keyence/model.json",
                model_root=None,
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
        with tempfile.TemporaryDirectory() as model_root, patch.dict(
            sys.modules, {"huggingface_hub": fake_hub}
        ):
            result = get_cached_file(
                "models/keyence/model.json",
                model_root=model_root,
                hf_id="owner",
                hf_repo="repo",
                revision="abc123",
            )

        self.assertEqual(
            calls,
            [
                {
                    "repo_id": "owner/repo",
                    "filename": "models/keyence/model.json",
                    "revision": "abc123",
                }
            ],
        )
        self.assertEqual(result.name, "model.json")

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
                model_root=root / "mirror",
                hf_id="owner",
                hf_repo="repo",
            )

        self.assertEqual(meta.checkpoint_path, checkpoint.resolve())
        self.assertEqual(meta.architecture, "Unet")
        self.assertEqual(meta.rgb_to_grey, "pick_red")


if __name__ == "__main__":
    unittest.main()
