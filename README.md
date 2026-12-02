# Zebrafish CHT cell counter

Segment the caudal hematopoietic tissue (CHT) and count fluorescent hematopoietic
stem and progenitor cells (HSPCs) with a PyTorch command-line tool. Pretrained
models support the repo's Keyence and chemical-screen imaging domains.

## Install

Use Python 3.10 or newer in a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install 'git+https://github.com/x-vesco/zf_cht_cell_counter.git'
```

PyTorch uses CUDA when available and otherwise CPU. See
[installation](docs/installation.md) for CPU wheels, GPU setup, ND2 support,
local development, and tests. Dataset downloads are always explicit; installation
does not download datasets or pretrained models, which are automatically downloaded
from [Hugging Face](https://huggingface.co/xvesco/zf_cht_cell_counter).

## Count your own images

Place your own images in one folder; input collection does not search
subdirectories. Annotations are not required for ordinary counting.
Check the [image formats and channel settings](docs/image_formats.md)
before running. Internet access is needed on the first run to download
pretrained models. The public model weights download anonymously, including on machines with an expired Hugging Face login.

```bash
run_count \
  --img_dir /path/to/images \
  --img_type keyence \
  --mode full \
  --inf_dir ./results/keyence \
  --batch_size 1
```

Choose the pretrained model family appropriate for your images:

- **keyence:** Models trained on fluorescence microscopy images acquired with a Keyence BZ-X710 microscope at 10× magnification, centered on the CHT region of zebrafish embryos.
- **chem_screen:** Models trained on fluorescence microscopy images acquired with a PerkinElmer Opera Phenix Plus High-Content Screening System at 20× magnification for chemical screening.
- **combined:** An HSPC model trained on both datasets, paired with
  size-dependent CHT segmentation models.

Use a separate output directory and start with a few representative images.
`--mode tail` generates only CHT predictions.

Inspect predicted masks and validate cell counts against manual annotations
before analyzing a new dataset. See
[counting workflows](docs/workflows.md#count-your-own-images) and
[output files](docs/workflows.md#counting-stages-and-outputs) for details.

## Download examples and count

**Dataset release status:** the Zenodo DOI not created but the commands below become usable
after Zenodo publication.

```bash
zf_download_data examples --destination ./data
run_count --img_dir ./data/zf_cht_cell_counter_dataset/keyence/example \
  --img_type keyence --mode full --inf_dir ./results/keyence --batch_size 1
```

If you received the examples ZIP with the review materials, extract it and run
the following command from the directory containing `zf_cht_cell_counter_dataset/`:

```bash
run_count --img_dir ./zf_cht_cell_counter_dataset --img_type combined --mode full \
  --inf_dir ./results/combined --batch_size 1
```

At this archive root, the combined model selects the Keyence, Opera Phenix,
and large Opera Phenix `example/` folders. It leaves training splits and the
external UW images out of the run. A direct image folder also works, including
one containing only a single image size. Install the `nd2` extra when processing
an actual ND2 file. To use the manuscript CHT preprocessing settings, add
`--cht_preprocessing_backend cv2_roi_local`.

The downloader displays the size and asks before downloading. For automation,
add `--yes`. One examples ZIP copies two complete triplets per source group,
preferentially from validation, then test, then train. It does not define new splits.

```bash
zf_download_data all --destination ./data
```

Both modes extract beneath `data/zf_cht_cell_counter_dataset/`: groups are
`keyence`, `chem_screen`, `chem_screen/large_imgs`, and `uw_images`. Examples
use `<group>/example/`; all-data uses `<group>/{train,test,validation}/` and
does not download examples. See [exact paths and cache behavior](docs/datasets.md).

Full counting writes CHT masks, HSPC patches/probabilities, stitched visualizations,
and a dated `*_cellcounts_*.csv` under `--inf_dir`. Pretrained model metadata and
checkpoints are fetched from Hugging Face and reused through its normal cache.
Real example counts and expected-output tolerances still need maintainer verification.

## Annotate and fine-tune

Training requires original images with matching CHT LabelMe `.json`
annotations and HSPC `_seg.npy` instance annotations. Both sidecars are
required by the current training pipeline, including in tail mode.

Read the [laboratory annotation protocol](docs/annotation_protocol.md)
and [fine-tuning instructions](docs/workflows.md#fine-tune-on-newly-annotated-images)
before preparing a training run.

## Guides

- [Installation and first run](docs/installation.md)
- [Examples, own images, counting, training, and outputs](docs/workflows.md)
- [Every `run_count` and `train_count` argument](docs/cli_reference.md)
- [Download examples or all datasets](docs/datasets.md)
- [Pretrained models, cache, and revisions](docs/model_repository.md)
- [Image formats, channels, and annotations](docs/image_formats.md)
- [Laboratory annotation protocol](docs/annotation_protocol.md)
- [Annotation tooling roadmap (proposed features)](docs/annotation_workflow.md)
