# Zebrafish CHT cell counter

Segment the caudal hematopoietic tissue (CHT) and count fluorescent hematopoietic
stem and progenitor cells (HSPCs) with a PyTorch command-line tool. Pretrained
models support the repo's Keyence and chemical-screen imaging domains.

## Install

Download `zf_cht_cell_counter-1.0.4.tar.gz` from the [software and examples record](https://doi.org/10.5281/zenodo.24786595).
From the download directory, install it in a Python 3.10 or newer virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install ./zf_cht_cell_counter-1.0.4.tar.gz
```

PyTorch uses CUDA when available and otherwise CPU. See
[installation](docs/installation.md) for installation from GitHub, CPU and GPU setup, ND2 support, and tests.
On first use, the counter downloads pretrained models from the
[Blaser Lab Hugging Face repository](https://huggingface.co/OSUblaserlab/zf_cht_cell_counter).

## Run the six reviewer images

Download `sample_images.zip` and the reference counts CSV from the same
[software and examples record](https://doi.org/10.5281/zenodo.24786595). In the
directory containing the ZIP, run:

```bash
unzip sample_images.zip
run_count --img_dir ./sample_images --img_type combined --mode full \
  --cht_preprocessing_backend cv2_roi_local --batch_size 1 --inf_dir ./results/combined
```

The six PNGs
can be processed on CPU with the base installation.

Open `results/combined/combined_cellcounts_<date>.csv` and compare the
`file` and `cell_count` columns against the reference CSV, matching rows by filename.
The table below shows the original Linux CPU reference run at commit `e961114`.
Counts can differ slightly between systems.
Cell-size summaries can vary because the algorithm samples starting points
when splitting a cluster into individual cells.

| File | Predicted HSPCs |
| --- | ---: |
| `B13_0.041152uM_ibrutinib_20x_11082024_red.png` | 33 |
| `B5_08292025.png` | 21 |
| `B7_1.111111uM_ibrutinib_20x_10122024_red.png` | 47 |
| `E11_0.015432uM_gilteritinib_20x_11082024_red.png` | 42 |
| `runx_mcherry_inX_mtd_72hpf_06242024_red_03.png` | 84 |
| `runx_mcherry_inX_mtd_72hpf_06242024_red_05.png` | 22 |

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

## Annotate and fine-tune

Training requires original images with matching CHT LabelMe `.json`
annotations and HSPC `_seg.npy` instance annotations. Both sidecars are
required by the current training pipeline, including in tail mode.

Read the [laboratory annotation protocol](docs/annotation_protocol.md)
and [fine-tuning instructions](docs/workflows.md#fine-tune-on-newly-annotated-images)
before preparing a training run.

The [manuscript analysis code and R data package](https://doi.org/10.5281/zenodo.24786496) are available separately.

## Guides

- [Installation and first run](docs/installation.md)
- [Examples, own images, counting, training, and outputs](docs/workflows.md)
- [Every `run_count` and `train_count` argument](docs/cli_reference.md)
- [Download examples or all datasets](docs/datasets.md)
- [Pretrained models, cache, and revisions](docs/model_repository.md)
- [Image formats, channels, and annotations](docs/image_formats.md)
- [Laboratory annotation protocol](docs/annotation_protocol.md)
- [Annotation tooling roadmap (proposed features)](docs/annotation_workflow.md)
