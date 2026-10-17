"""Generate the CLI reference from installed parsers; --check detects drift."""

import argparse
import os
from pathlib import Path
from unittest.mock import patch

from zf_cht_cell_counter.cli.run_count import build_parser as run_parser
from zf_cht_cell_counter.cli.train_count import build_parser as train_parser

TRAIN_NOTES = {
    "patch_output_mode": "Parsed but not forwarded to training preprocessing; currently has no effect.",
    "patch_write_files": "Parsed but not forwarded to training preprocessing; currently has no effect.",
    "cutoff": "Parsed but not applied by training_pipeline; routing uses loaded geometry metadata instead.",
    "f1_inst_seg_type": "Parsed but not forwarded to train/test calls by training_pipeline; currently has no effect.",
    "cht_lr": "CHT learning rate passed to training; parser default is 1e-4.",
    "img_dir": "Flat source folder. Only images with both .json and _seg.npy sidecars are copied; existing split subdirectories are not consumed.",
    "inf_dir": "Separate working/output directory: copied images, generated masks, split/preprocessing trees, best checkpoints, metrics, and full-mode bundle JSON.",
    "model_dir": "Creates the requested local directory, but current train_unet overwrites its model_path and saves checkpoints/JSON under inf_dir. Follow emitted output paths; this option does not currently redirect artifacts.",
    "mode": "Use tail to train/localize CHT and return early; full continues HSPC training and final validation. Both sidecars are required in either mode. Parser accepts free strings; unsupported strings do not imply a valid mode.",
    "cht_starting_model": "Use keyence, chem_screen, or none. Loaded metadata supplies architecture/color/augmentation. Parser accepts free strings; unknown names do not establish a supported model.",
    "hspc_starting_model": "Use keyence, chem_screen, combined, or none. Loaded metadata supplies architecture/color/augmentation. From-scratch paths have documented geometry/split limitations.",
    "cht_model_architecture": "Architecture fallback for metadata without one; does not replace a loaded pretrained architecture. Implementation names in help: Unet, attention, r2unet, unet_plus_plus, small_unet; no parser-enforced choices.",
    "hspc_model_architecture": "Architecture fallback for missing metadata; does not replace a loaded pretrained architecture. Implementation names in help: Unet, attention, r2unet, unet_plus_plus, small_unet; no parser-enforced choices.",
    "rgb_to_grey": "Global channel-conversion fallback for missing model metadata; component options take precedence. Loaded pretrained metadata is retained.",
    "cht_rgb_to_grey": "CHT channel-conversion fallback; defaults to global rgb_to_grey if omitted. Does not replace a pretrained metadata value.",
    "hspc_rgb_to_grey": "HSPC channel-conversion fallback; defaults to global rgb_to_grey if omitted. Does not replace a pretrained metadata value.",
    "cht_aug_type": "CHT augmentation fallback when metadata is absent; pretrained metadata is retained in the primary branch. Help lists recipes; parser accepts a free string.",
    "hspc_aug_type": "HSPC augmentation fallback when metadata is absent; pretrained metadata is retained. Help lists recipes; parser accepts a free string.",
}
RUN_NOTES = {
    "img_type": "Pretrained family for both components; combined uses mixed HSPC and size-routed CHT. self_trained uses explicit local JSON/bundle paths.",
    "cht_img_type": "CHT-only pretrained-family override. Although self_trained is a parser choice, per-component self_trained is rejected by model selection unless the overall img_type selects the self-trained workflow.",
    "hspc_img_type": "HSPC-only pretrained-family override. Per-component self_trained is not implemented by pretrained family selection.",
    "img_dir": "Nonrecursive folder of original inputs. A CSV/XLSX image index is a separate research path; see workflows.",
    "inf_dir": "Separate output/work directory. Do not use the original input directory: runtime removes old CHT masks here unless told to keep them.",
    "auto_rescale_cell_area": "Use the supplied median cell area to adjust patch geometry/area priors (p95 becomes 1.75 times it); changes the scientific preprocessing configuration.",
}
ENV_DEFAULTS = {
    "compare_inst_debug": "ZF_COMPARE_INST_DEBUG (fallback false)",
    "crop_rot_bbox_svg_dir": "ZF_CROP_ROT_BBOX_SVG_DIR (fallback unset)",
    "cht_bbox_svg_dir": "ZF_CHT_BBOX_SVG_DIR (fallback unset)",
    "patch_bbox_svg_dir": "ZF_PATCH_BBOX_SVG_DIR (fallback unset)",
    "patch_label_viz_dir": "ZF_PATCH_LABEL_VIZ_DIR (fallback unset)",
    "label_color_viz_dir": "ZF_LABEL_COLOR_VIZ_DIR (fallback unset)",
    "label_bw_viz_dir": "ZF_LABEL_BW_VIZ_DIR (fallback unset)",
    "rgb_border_viz_dir": "ZF_RGB_BORDER_VIZ_DIR (fallback unset)",
}


def cell(value):
    return " ".join(str(value).split()).replace("|", "\\|")


def default(action):
    value = action.default
    if isinstance(action, argparse._HelpAction):
        return "not applicable"
    if value is None:
        return "unset"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, Path):
        try:
            relative = value.relative_to(Path.cwd())
            return (
                "current directory"
                if str(relative) == "."
                else "current directory / " + relative.as_posix()
            )
        except ValueError:
            return str(value)
    return str(value)


def render():
    lines = [
        "# CLI argument reference",
        "",
        "Generated by `python scripts/generate_cli_reference.py`; check with `--check`.",
        "Defaults below describe an invocation with no environment overrides. Paths using",
        "the current directory are evaluated when the parser is built. `unset` means `None`.",
        "The tables distinguish parser acceptance from supported runtime behavior.",
        "",
        "See [workflows](workflows.md) for scientific split terminology, output trees,",
        "metadata precedence, training limitations, and differences from older documentation.",
        "",
    ]
    # Environment-default values must not leak machine-specific paths into docs.
    filtered = {k: v for k, v in os.environ.items() if not k.startswith("ZF_")}
    with patch.dict(os.environ, filtered, clear=True):
        for name, factory, notes in [
            ("run_count", run_parser, RUN_NOTES),
            ("train_count", train_parser, TRAIN_NOTES),
        ]:
            lines.extend(
                [
                    f"## `{name}`",
                    "",
                    f"Usage: `{name} [options]`. Run `{name} --help` for shell usage.",
                    "",
                    "| Argument | Default | Accepted values / type | Meaning and practical effect |",
                    "|---|---|---|---|",
                ]
            )
            for action in factory()._actions:
                options = ", ".join(f"`{x}`" for x in action.option_strings)
                if isinstance(
                    action,
                    (
                        argparse._StoreTrueAction,
                        argparse._StoreFalseAction,
                        argparse._HelpAction,
                    ),
                ):
                    accepted = "flag (no value)"
                elif action.choices is not None:
                    accepted = ", ".join(f"`{x}`" for x in action.choices)
                else:
                    accepted = (
                        getattr(action.type, "__name__", "str")
                        + " (not parser-restricted)"
                    )
                if action.nargs == "+":
                    accepted += "; one or more"
                effect = notes.get(action.dest, cell(action.help or ""))
                if action.dest in ("cht_aug_type", "hspc_aug_type"):
                    effect += " " + cell(action.help)
                value = default(action)
                if name == "run_count" and action.dest in ENV_DEFAULTS:
                    value = ENV_DEFAULTS[action.dest]
                lines.append(
                    "| "
                    + " | ".join(map(cell, [options, value, accepted, effect]))
                    + " |"
                )
            lines.append("")
    lines.extend(
        [
            "## Interpretation notes",
            "",
            "- Positive batch sizes, worker counts, learning rates, and sensible split fractions are expected; the parsers do not validate all numeric bounds.",
            "- Training `perc_test` and `perc_val` are fractions for newly generated splits. Train updates weights; test evaluates during training; validation is held out for final evaluation.",
            "- A component channel, augmentation, or architecture fallback is not a pretrained metadata override. The separately named run_count `*_override` options are overrides.",
            "- Full-mode comparison options require the corresponding saved predictions and ground truth. `compare_inst_only` returns before model loading and uses existing stitched outputs.",
            "- `source_image_batch_size` and `patch_batch_size` fall back to `batch_size` when unset. `--no_patch_write_files` sets its underlying destination to false; the default is true.",
            "- `cht_gpu_mode` affects preprocessing. CPU/CUDA selection inside model inference is automatic.",
            "- The documented recipes do not establish biological suitability for new microscopes/reporters. Resolve the [maintainer TODOs](maintainer_todos.md) before scientific claims.",
            "",
        ]
    )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    target = Path(__file__).resolve().parents[1] / "docs/cli_reference.md"
    expected = render()
    if args.check:
        if not target.exists() or target.read_text() != expected:
            parser.exit(
                1,
                "CLI documentation is stale; run python scripts/generate_cli_reference.py\n",
            )
        print("CLI reference matches current parsers")
    else:
        target.write_text(expected)


if __name__ == "__main__":
    main()
