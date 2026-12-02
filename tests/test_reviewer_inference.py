import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
from PIL import Image

from zf_cht_cell_counter.config.runtime import build_patches_for_splits
from zf_cht_cell_counter.pipelines.inference_pipeline import packaged_example_inputs, run_hspc_splits
from zf_cht_cell_counter.preproc.datasets import InferenceDataset


class ReviewerInferenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "zf_cht_cell_counter_dataset"
        self.output = Path(temp.name) / "counts"
        self.output.mkdir()

    def image(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("L", (16, 16)).save(path)
        return path

    def test_packaged_examples_match_model_and_exclude_other_splits(self):
        small = self.image(self.root / "keyence/example/a.png")
        medium = self.image(self.root / "chem_screen/example/nested/b.png")
        large = self.image(self.root / "chem_screen/large_imgs/example/c.png")
        self.image(self.root / "keyence/validation/held_out.png")
        self.image(self.root / "uw_images/example/external.png")
        self.image(small.with_name("a_mask.png"))
        self.assertEqual(packaged_example_inputs(self.root, "chem_screen", self.output), [medium, large])
        self.assertEqual(packaged_example_inputs(self.root, "combined", self.output), [small, medium, large])
        self.image(self.root / "chem_screen/example/a.png")
        with self.assertRaisesRegex(ValueError, "Duplicate example image stem"):
            packaged_example_inputs(self.root, "combined", self.output)

    def test_png_reader_does_not_import_optional_nd2(self):
        self.image(self.output / "image.png")
        with patch("zf_cht_cell_counter.preproc.datasets._require_nd2",
                   side_effect=AssertionError("PNG must not request ND2")):
            images = InferenceDataset(str(self.output), aug_type="original", cutoff_small=None,
                                      cutoff_large=None, rgb_to_grey="pick_red",
                                      nd2_chan="R", nd2_rgb_index="GR")
            self.assertEqual(len(images), 1)
            images[0]

    def test_only_populated_size_group_enters_patching_and_counting(self):
        self.image(self.output / "between/b.png")
        (self.output / "small").mkdir()
        model = SimpleNamespace(rgb_to_grey="pick_red", aug_type="original", patch_height=16)
        cfg = SimpleNamespace(cht=model, hspc=model, cht_between=model, split_small_dir="small",
                              split_between_dir="between", split_large_dir="large",
                              geometry=SimpleNamespace(patch_height=16, cht_final_dim={"small": 32, "large": 64}))
        rt = {"adj_patch_height": 16, "adj_cht_final_dim": cfg.geometry.cht_final_dim}
        args = SimpleNamespace(auto_rescale_cell_area=None, img_type="combined")
        with patch("zf_cht_cell_counter.config.runtime.dir_image_proc_cht",
                   return_value=(16, 64, pd.DataFrame())) as crop:
            build_patches_for_splits(args=args, inf_dir=self.output, cfg=cfg, rt=rt)
        self.assertEqual(crop.call_count, 1)
        self.assertEqual(crop.call_args.kwargs["root_dir"], self.output / "between")
        with patch("zf_cht_cell_counter.pipelines.inference_pipeline.run_hspc_for_split",
                   return_value=None) as count:
            run_hspc_splits(args=args, inf_dir=self.output, cfg=cfg, rt=rt, roi_meta_df=None)
        self.assertEqual(count.call_count, 1)
        self.assertEqual(count.call_args.kwargs["split_name"], "between")
