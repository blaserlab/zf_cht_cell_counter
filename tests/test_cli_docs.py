import runpy
import unittest
from pathlib import Path

from zf_cht_cell_counter.cli.run_count import build_parser as run_parser
from zf_cht_cell_counter.cli.train_count import build_parser as train_parser


class CliDocumentationTests(unittest.TestCase):
    def test_help_renders_for_both_user_commands(self):
        for factory in (run_parser, train_parser):
            with self.subTest(command=factory.__module__):
                self.assertIn("--img_dir", factory().format_help())

    def test_reference_matches_real_parsers(self):
        root = Path(__file__).resolve().parents[1]
        generator = runpy.run_path(str(root / "scripts/generate_cli_reference.py"))
        self.assertEqual(
            (root / "docs/cli_reference.md").read_text(), generator["render"]()
        )

    def test_documented_minimal_commands_and_defaults(self):
        args = run_parser().parse_args(
            [
                "--img_dir",
                "./data/zf_cht_cell_counter_dataset/keyence/example",
                "--img_type",
                "keyence",
                "--mode",
                "full",
                "--inf_dir",
                "./results/keyence",
                "--batch_size",
                "1",
            ]
        )
        self.assertEqual(args.batch_size, 1)
        self.assertTrue(args.patch_write_files)
        self.assertEqual(args.nd2_rgb_index, "GR")
        args = train_parser().parse_args(
            [
                "--img_dir",
                "/path/to/new-annotated-images",
                "--inf_dir",
                "./training-run",
                "--model_dir",
                "./trained-models",
                "--cht_starting_model",
                "keyence",
                "--hspc_starting_model",
                "keyence",
                "--mode",
                "full",
                "--perc_test",
                "0.1",
                "--perc_val",
                "0.1",
            ]
        )
        self.assertEqual(args.cht_lr, 1e-4)
        self.assertEqual(args.hspc_lr, 5e-5)
        self.assertIsNone(args.cutoff)
        self.assertIsNone(args.cht_nd2_chan)
        self.assertTrue(args.patch_write_files)
