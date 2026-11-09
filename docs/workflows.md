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
`--compare_inst_seg --save_inst_npy` requires matching `_seg.npy` annotations.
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
which appends `.png`. Interactive selection is also available.

Keep `--inf_dir` distinct from input and use a fresh output directory for each
experiment. The current runtime hardlinks copied images and removes old CHT
masks in the output tree unless `--keep_existing_cht_masks` is supplied.
**Do not point inference at the original dataset as its output directory.**

## Counting stages and outputs -- What is happening under the hood? 

1. Fetches geometry/model JSON and checkpoints through Hugging Face's cache.
2. Collects original images and copy/link selected files into `--inf_dir`.
3. Predicts CHT masks; route by metadata size cutoffs when multiple CHT models exist.
4. In full mode, localizes/rotates/crops the CHT and create sHSPC patches.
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

The count is an estimate of the number of unique cells in a given image, not the number of positive
pixels. A stitched image represents the aligned CHT region, not the entire original field. Full-image labels/count corrections are available for
agreement analysis; see the [argument reference](cli_reference.md).

## Fine-tune on newly annotated images

`train_count`  expects a **flat folder** of original images with matching `.json` CHT annotations and `_seg.npy` HSPC annotations.
The converter creates `_mask.png` from the first LabelMe polygon. Read the
[annotation protocol](annotation_protocol.md).

```bash
train_count --img_dir /path/to/new-annotated-images \
  --inf_dir ./training-run --model_dir ./trained-models \
  --cht_starting_model keyence --hspc_starting_model keyence \
  --mode full --perc_test 0.1 --perc_val 0.1
```

Starting models download from Hugging Face. The command uses pretrained metadata when present;
architecture, augmentation and channel arguments fill missing metadata rather
than replacing existing pretrained settings.Learning rates, augmentation multipliers, batch sizes, and early-stopping
patience configure the training calls. Those calls cap epochs at 100; no
`train_count --epochs` argument exists.

The pipeline copies into `--inf_dir`, builds `full_img_split/{train,test,validation}`,
trains CHT, selects thresholds using test data, then (full mode) builds
`crop_and_rotated/<split>` and `patches/<split>`, trains HSPC, and evaluates
validation patches after training. Local checkpoint/JSON outputs remain supported; removing
pretrained mirrors does not remove `--model_dir` or local self-trained bundles.
Full mode writes `train_zebrafish_counter_MM_DD_YYYY.json` under `--inf_dir`. Tail mode
returns earlier and does not write that full-pipeline bundle.

To reuse a full training bundle:

```bash
run_count --img_dir /path/to/new-images --img_type self_trained \
  --json_path /path/to/training-run/train_zebrafish_counter_MM_DD_YYYY.json \
  --inf_dir ./results/self-trained --batch_size 1
```

Replace the filename with the actual emitted file. Bundle checkpoint
paths must exist, or keep matching checkpoint basenames beside the bundle.
Missing local training files produce an error rather than a speculative Hub fetch.

## Preserve the published split definitions

- **train:** used to update model weights.
- **test:** used for evaluation during training, including early stopping and threshold selection.
- **validation:** held out for final evaluation.

**`train_count` does not consume the published split root directly.** It collects a flat folder
and randomly creates splits, without a CLI seed. Passing `images/keyence`
will not recurse into its split folders. Pooling the published splits before
using `train_count` would discard their held-out meaning.

The `sweep_train_splits` interface and lower-level `train_unet` can
consume existing split folders; they require prepared CHT masks/HSPC patches
and appropriate experiment/geometry configuration. 

