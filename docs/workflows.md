# Counting and training workflows

## Try downloaded examples

After the dataset record is published:

```bash
zf_download_data examples --destination ./data
run_count --img_dir ./data/zf_cht_cell_counter_dataset/keyence/example \
  --img_type keyence --mode full --inf_dir ./results/keyence --batch_size 1
run_count --img_dir ./data/zf_cht_cell_counter_dataset/chem_screen/example \
  --img_type chem_screen --mode full --inf_dir ./results/chem_screen --batch_size 1
```

These demonstrate execution, not a scientific acceptance threshold. Example
images are copied from existing splits; do not train on validation examples
and then describe them as held out. If a group has fewer than two complete examples, inspect its packaging report.
Nested source files (or colliding example names from different splits) remain
in subdirectories; point the nonrecursive counting command at the actual folder.

`uw_images` is a dataset name, **not** a supported `--img_type` value. Its
appropriate pretrained model family/channel mapping needs maintainer input;
there is no documented automatic mapping. See [open questions](maintainer_todos.md).

## Count your own images

Put original images in one folder (collection is nonrecursive), confirm the
[format and channel requirements](image_formats.md), and use a separate output
folder:

```bash
run_count --img_dir /path/to/original-images \
  --img_type keyence --mode full --inf_dir ./results/my-experiment --batch_size 1
# Only localize CHT:
run_count --img_dir /path/to/original-images \
  --img_type keyence --mode tail --inf_dir ./results/cht-only
```

Input annotations are unnecessary for ordinary inference. Comparison mode
`--compare_inst_seg --save_inst_npy` requires matching `_seg.npy` sidecars.
Select `chem_screen` for that training domain; `combined` uses mixed-source HSPC
weights and size-routed CHT models. Metadata controls thresholds, architecture,
normalization, dimensions, and geometry. Changing channel handling or thresholds
changes the scientific configuration; do not override these merely to improve
the appearance of a result.

Default selection is `--specify_images none`. To select files by CSV:

```bash
gen_config --img_dir /path/to/original-images
# Edit the generated zf_counter_config.csv (file and run/useable flags).
run_count --img_dir /path/to/original-images --specify_images config \
  --file_config_path /path/to/original-images/zf_counter_config.csv \
  --img_type keyence --inf_dir ./results/selected
```

Config mode accepts `file` plus `run`, `usable`, or `useable`; true rows are
processed. Prefer explicit filenames over the legacy `root_name` conversion,
which appends `.png`. Interactive selection is also available. The image-index
CSV/XLSX branch is a research interface and has not been validated as a public
example. XLSX may need an additional pandas Excel engine.

Keep `--inf_dir` distinct from input and use a fresh output directory for each
experiment. The current runtime may hardlink copied images and removes old CHT
masks in the output tree unless `--keep_existing_cht_masks` is supplied.
Do not point inference at the original dataset as its output directory.

## Counting stages and outputs

1. Fetch geometry/model JSON and checkpoints through Hugging Face's cache.
2. Collect original images and copy/link selected files into `--inf_dir`.
3. Predict CHT masks; route by metadata size cutoffs when multiple CHT models exist.
4. In full mode, localize/rotate/crop the CHT and create HSPC patches.
5. Predict HSPC probabilities, threshold using model metadata, perform instance
   postprocessing, stitch outputs, and export cell counts.

Typical outputs are:

| Location under `--inf_dir` | Meaning |
|---|---|
| Original filenames and `*_mask.png` | Input copies/links and CHT predictions |
| `patches/` | HSPC tiles and `*_probs.npy` predictions |
| `crop_and_rotated/` | Intermediate aligned CHT images when requested with `--write_crop_and_rotated` |
| `stitched/` | Reassembled CHT-region images, masks, cell visualizations, and optional labels |
| `<output-folder>_cellcounts_MM_DD_YYYY.csv` | Final combined per-image counts and available metadata |
| `*_inst.npy` | Instance maps when `--save_inst_npy` is enabled |
| Small/between/large subtrees | Size-routed jobs when configured by model metadata |
| Benchmark CSV/JSON, overlap panels, agreement tables | Only when the corresponding comparison/benchmark options are enabled |

The count is an instance-postprocessing result, not the number of positive
pixels. A stitched image represents the aligned CHT region, not necessarily the
entire original field. Full-image labels/count corrections are available for
agreement analysis; see the [argument reference](cli_reference.md).

## Fine-tune on newly annotated images

`train_count` is a research interface. It expects a **flat folder** of original
images with matching `.json` CHT annotations and `_seg.npy` HSPC annotations.
Its initial copy requires **both sidecars even in tail mode**. The converter
creates `_mask.png` from the first LabelMe polygon. Read the
[annotation protocol](annotation_protocol.md) first.

```bash
train_count --img_dir /path/to/new-annotated-images \
  --inf_dir ./training-run --model_dir ./trained-models \
  --cht_starting_model keyence --hspc_starting_model keyence \
  --mode full --perc_test 0.1 --perc_val 0.1
```

This illustrates the current interface; a full scientific training run has not
been performed as part of the dataset tooling tests. Starting models download
from Hugging Face. The command uses pretrained metadata when present;
architecture, augmentation and channel arguments fill missing metadata rather
than replacing existing pretrained settings. The separate large-image branch
uses several CLI values directly, so confirm those parameters before a study.
Learning rates, augmentation multipliers, batch sizes, and early-stopping
patience configure the training calls. Those calls cap epochs at 100; no
`train_count --epochs` argument exists.

The pipeline copies into `--inf_dir`, builds `full_img_split/{train,test,validation}`,
trains CHT, selects thresholds using test data, then (full mode) builds
`crop_and_rotated/<split>` and `patches/<split>`, trains HSPC, and evaluates
validation patches. Local checkpoint/JSON outputs remain supported; removing
pretrained mirrors does not remove `--model_dir` or local self-trained bundles.
The current `train_unet` implementation saves both best/final checkpoints and
associated JSON under its output path (`--inf_dir` in this pipeline), despite
accepting a `model_path` argument. `--model_dir` is created but does not currently
redirect those artifacts; use the paths actually emitted by the run. Full mode
writes `train_zebrafish_counter_MM_DD_YYYY.json` under `--inf_dir`. Tail mode
returns earlier and does not write that full-pipeline bundle.

To reuse a full training bundle:

```bash
run_count --img_dir /path/to/new-images --img_type self_trained \
  --json_path /path/to/training-run/train_zebrafish_counter_MM_DD_YYYY.json \
  --inf_dir ./results/self-trained --batch_size 1
```

Replace the dated filename with the actual emitted file. Bundle checkpoint
paths must exist, or keep matching checkpoint basenames beside the bundle.
Missing local training files produce an error rather than a speculative Hub fetch.

## Preserve the published split definitions

- **train:** used to update model weights.
- **test:** used for evaluation during training, including early stopping and threshold selection.
- **validation:** held out for final evaluation.

The packager and downloader preserve the source assignments. **`train_count`
does not consume the published split root directly.** It collects a flat folder
and randomly creates splits, without a CLI seed. Passing `images/keyence`
will not recurse into its split folders. Pooling the published splits before
using `train_count` would discard their held-out meaning.

The research `sweep_train_splits` interface and lower-level `train_unet` can
consume existing split folders; they require prepared CHT masks/HSPC patches
and appropriate experiment/geometry configuration. The published archives
contain original annotations, not preprocessed masks/patches. A supported,
end-to-end frozen-split training recipe needs maintainer confirmation and a
real-data validation run; do not advertise a guessed config as reproducible.

## Known implementation differences and open intent

The initial README (commit `9726df2`, retained through `c28f4db`) described lab
shell wrappers `run_zf_counter.sh` and `finetune_zf_counter.sh`; installed console
commands are now `run_count` and `train_count`. Old examples used inference
batch size 16; the current default is 1. Old training text said CHT learning
rate `5e-5` and cutoff 2048; current parser defaults are `1e-4` and `None`.
Runtime cutoff comes from model geometry; the parsed training `--cutoff` is
not currently applied. Old held-out “test” wording conflicts with this
repository's terminology; use **validation** for final held-out evaluation.

Other current limitations established from the call sites:

- `train_count --patch_output_mode`, `--no_patch_write_files`, `--cutoff`, and
  `--f1_inst_seg_type` are parsed but not forwarded/applied by its pipeline.
- Training `--mode` and starting-model/architecture strings are not constrained
  by parser choices; undocumented values do not imply support.
- The legacy splitter only adds regular samples when its cutoff is an integer;
  `max_dim=None` produces empty regular splits, and the large-image path only
  copies oversized samples when there are more than one. This affects from-scratch
  and some large-image workflows. Do not claim these paths validated.
- The ND2 oversized-image training branch explicitly rejects that configuration.
- The first-polygon converter does not validate biological intent or combine
  multipart CHT regions.

See [maintainer TODOs](maintainer_todos.md) for the explanations and scientific
acceptance checks still needed. These limitations are documented rather than
silently changed as part of distribution tooling.
