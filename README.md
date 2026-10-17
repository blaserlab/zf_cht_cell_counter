# Zebrafish CHT cell counter

Segment the caudal hematopoietic tissue (CHT) and count fluorescent hematopoietic
stem and progenitor cells (HSPCs) with a PyTorch command-line tool. Pretrained
models support the repository's Keyence and chemical-screen imaging domains;
check channel mappings and applicability before interpreting counts from a new lab.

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
does not download datasets or pretrained models.

## Download examples and count

**Dataset release status:** the Zenodo DOI is reserved; ZIPs have not yet been
uploaded/published. The commands below become usable after publication. Until
then the downloader explains that the record/files are unavailable.

```bash
zf_download_data examples --destination ./data
run_count --img_dir ./data/examples/keyence/validation \
  --img_type keyence --mode full --inf_dir ./results/keyence --batch_size 1
```

The downloader displays the size and asks before downloading. For automation,
add `--yes`. Example archives copy up to two completely annotated images from
each existing split; they do not define new scientific splits.

Full counting writes CHT masks, HSPC patches/probabilities, stitched visualizations,
and a dated `*_cellcounts_*.csv` under `--inf_dir`. Pretrained model metadata and
checkpoints are fetched from Hugging Face and reused through its normal cache.
Real example counts and expected-output tolerances still need maintainer verification.

## Guides

- [Installation and first run](docs/installation.md)
- [Examples, own images, counting, training, and outputs](docs/workflows.md)
- [Every `run_count` and `train_count` argument](docs/cli_reference.md)
- [Download examples or all datasets](docs/datasets.md)
- [Package data and publish on Zenodo](docs/dataset_packaging.md)
- [Pretrained models, cache, and revisions](docs/model_repository.md)
- [Image formats, channels, and annotations](docs/image_formats.md)
- [Laboratory annotation protocol](docs/annotation_protocol.md)
- [Annotation tooling roadmap (proposed features)](docs/annotation_workflow.md)
- [Open maintainer questions](docs/maintainer_todos.md)

Please cite this repository and the dataset record after it is published.
