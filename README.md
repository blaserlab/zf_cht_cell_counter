# zf_cht_cell_counter

`zf_cht_cell_counter` is a PyTorch command-line tool for segmenting the
caudal hematopoietic tissue (CHT) and counting fluorescent hematopoietic stem
and progenitor cells (HSPCs) in zebrafish images.

## Installation

Python 3.10 or newer is required. In a clean virtual environment, install a
built wheel with:

```bash
python -m pip install zf_cht_cell_counter-1.0.0-py3-none-any.whl
```

The inference dependencies include PyTorch and torchvision. PyTorch wheels are
platform-specific; follow the [PyTorch installation selector](https://pytorch.org/get-started/locally/)
first if a particular CUDA build is required. Inference automatically uses CUDA
when it is available and otherwise uses the CPU, which is expected to be slower.

ND2 input is optional:

```bash
python -m pip install 'zf_cht_cell_counter[nd2]'
```

Labeling and Cellpose dependencies are not required for pretrained inference:

```bash
python -m pip install 'zf_cht_cell_counter[labelling]'
```

The package dependency ranges describe supported installations; they are not
an exact result-reproduction environment. The current known-working laboratory
environment includes NumPy 2.2.6, pandas 2.3.2, Pillow 11.3.0,
scikit-image 0.25.2, SciPy 1.15.3, PyTorch 2.11.0+cu128, torchvision
0.26.0+cu128, and CUDA toolkit 12.8.1. The Python version and a clean CPU
installation still need to be recorded before release.

Configuration environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `ZF_CHT_HF_OWNER` | `x-vesco` | Hugging Face owner |
| `ZF_CHT_HF_REPO` | `zf_cell_counter` | Hugging Face model repository |
| `ZF_CHT_HF_REVISION` | unset | Commit SHA/tag used for every download |
| `ZF_CHT_MODEL_ROOT` | unset | Optional untracked local/lab mirror checked before the Hub |

By default there is no project-specific model directory: `hf_hub_download`
stores and reuses artifacts in Hugging Face's standard device cache (normally
under `~/.cache/huggingface/hub`, or the location selected by Hugging Face cache
environment variables). Model files are not installed in the wheel and should
not be committed to this source repository. After a successful online run,
setting `HF_HUB_OFFLINE=1` allows an offline run when every required file is
cached. Public pretrained inference should not require authentication.

For lab machines that already have the same repository-relative model tree on a
shared disk, set `ZF_CHT_MODEL_ROOT` to that directory. For a temporary mirror
inside a checkout, use the ignored `local_models/` directory, for example:

```bash
export ZF_CHT_MODEL_ROOT="$PWD/local_models"
```

Do not copy the Hugging Face cache into the Git repository.

## Public example (release requirement)

Archive one redistribution-cleared example and its expected-output manifest at
Zenodo (or another DOI-bearing public archive). The archive should contain:

```text
zf_cht_cell_counter_example/
├── input/example.tif
└── expected_output.json
```

The manifest must record the archive checksum, input checksum, model repository
and commit, model family, exact command, expected cell count, output mask shape,
and any numerical tolerance. Once the DOI exists, replace the placeholders
below with the immutable versioned file URL and SHA-256 digest:

```bash
curl -L '<ZENODO_VERSIONED_ARCHIVE_URL>' -o zf_cht_cell_counter_example.zip
echo '<ARCHIVE_SHA256>  zf_cht_cell_counter_example.zip' | sha256sum --check -
unzip zf_cht_cell_counter_example.zip
```

Do not use a Zenodo concept/latest URL for the regression example because its
contents can change.

From a directory outside this source repository, run:

```bash
export ZF_CHT_HF_REVISION='<TESTED_HUGGING_FACE_COMMIT_SHA>'
run_count \
  --img_dir "$PWD/zf_cht_cell_counter_example/input" \
  --img_type keyence \
  --mode full \
  --inf_dir "$PWD/zf_cht_cell_counter_output" \
  --batch_size 1
```

This command must be executed against the real model before release. Its cell
count and mask shape must match `expected_output.json`; a mocked download or
random model is not a scientific acceptance test.

## Inputs and preprocessing

Supported model-input suffixes are `.png`, `.tif`, `.tiff`, `.jpg`, `.jpeg`,
`.nd2`, and `.npy`. Derived files such as `*_mask.png`, `*_seg.npy`,
`*_probs.npy`, and `*_weight.npy` are excluded from input discovery.

The pretrained model JSON controls the architecture, color/channel conversion,
augmentation-compatible normalization, training dimension, segmentation
threshold, and relevant cell-area measurements. Do not override these values
unless intentionally evaluating a scientifically different configuration.

The existing model families target Runx1-mCherry images:

- `keyence`: images resembling the laboratory's 640×480 Keyence acquisition.
- `chem_screen`: larger chemical-screen images (approximately 1806×1753 in the
  training material, with substantial variation and black background).
- `combined`: mixed-source HSPC model with CHT routing based on image size.
- `self_trained`: explicit local training/bundle JSON supplied with
  `--json_path`.

Applicability to other reporters, microscopes, bit depths, orientations, or
biological conditions has not been established and must be treated as a model
limitation rather than assumed.

For two-channel ND2 data, `--nd2_rgb_index GR` maps channel 0 to green and
channel 1 to red. `--cht_nd2_chan` defaults to `R`; `--hspc_nd2_chan` defaults
to `G`. Verify acquisition channel order rather than relying on these defaults.

## Outputs

`--mode tail` writes a CHT `*_mask.png` beside each copied inference image.
`--mode full` additionally creates CHT-aligned patches, HSPC probability maps,
stitched outputs, and a dated cell-count CSV under `--inf_dir`. Intermediate
crop files are optional; use `run_count --help` for the current switches.

The final count is obtained by thresholding the HSPC probability output using
the threshold stored in model metadata and applying the package's instance
segmentation/postprocessing. It is not a raw count of positive pixels.

## Training and development

`train_count` and `sweep_train_splits` are research/development interfaces and
are not required to run pretrained inference. Exact experiment reproduction
should use a separately archived environment specification rather than copying
the complete laboratory `pip list` into runtime dependencies.

Users who want to annotate and fine-tune on their own images should first read
the [annotation and fine-tuning roadmap](docs/annotation_workflow.md). It
describes the current file contract, a safe annotation protocol, quality
control, dataset splitting, and the remaining product work needed before the
training interface should be advertised as a supported end-user workflow.

## Troubleshooting

- **CUDA out of memory:** start with `--batch_size 1`. CPU fallback is automatic
  when CUDA is unavailable.
- **Wrong ND2 colors:** check channel acquisition order and `--nd2_rgb_index`.
- **No input images:** ensure names do not use reserved derived suffixes such as
  `_mask`, `_seg`, `_probs`, or `_weight`.

##  Citation

Please cite this repository until this page is updated w/ any citation information.
