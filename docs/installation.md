# Installation and initial setup

Python 3.10+ is required. Python 3.12 with CPU PyTorch 2.7.1 and torchvision
0.22.1 was exercised during development; other supported platforms still need
release testing. The dependency ranges are not an exact scientific reproduction lockfile.

## Install from GitHub

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install 'git+https://github.com/blaserlab/zf_cht_cell_counter.git'
run_count --help
train_count --help
zf_download_data --help
```

From a downloaded or cloned source tree, install from its root directory:

```bash
python -m pip install .
python -m pip check
```

The counter supports NumPy 1.26.4 and 2.x, and Hugging Face Hub from 0.31.4
through 1.x. PyArrow is optional. If pandas reports `_ARRAY_API not found`
while importing an existing PyArrow installation with NumPy 2, include
`'pyarrow>=16'` in the install command to get a compatible build.

For an explicitly CPU-only installation, install a matching PyTorch pair first:

```bash
python -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu
python -m pip install 'git+https://github.com/blaserlab/zf_cht_cell_counter.git'
```

For CUDA, use the matching torch/torchvision command from the official
[PyTorch selector](https://pytorch.org/get-started/locally/) before installing
this package. Check availability with:

```bash
python -c 'import torch; print(torch.__version__, torch.cuda.is_available())'
```

Models automatically use CUDA when available. Start inference with `--batch_size 1`.
`--cht_gpu_mode` controls CHT preprocessing, not a global model-device selection.
No web service or database is required. Public pretrained inference does not
normally require a Hugging Face token. Allow access to Hugging Face and its
artifact delivery hosts; Zenodo access is needed only for requested dataset downloads.

## Optional components

Run these inside a local checkout, after the base installation:

```bash
python -m pip install '.[nd2]'
# Only for annotation / Cellpose work on a machine with a graphical display:
python -m pip install '.[labelling]'
```

ND2 is optional for raster inputs, but an example release containing ND2 images
requires the `nd2` extra to read them. Dataset packaging/downloads copy bytes
and do not require ND2 or annotation GUI dependencies.

## Development

```bash
git clone https://github.com/blaserlab/zf_cht_cell_counter.git
cd zf_cht_cell_counter
python -m pip install -e .
python -m unittest discover -s tests -v
python scripts/generate_cli_reference.py --check
```

The fixture tests use small local files and a loopback HTTP server; they do not
fetch scientific datasets or model weights. Installing the package never starts
a dataset download. Models are fetched when model metadata/checkpoints are
requested at runtime. Keep datasets and outputs outside the checkout.

Continue with the [example and counting workflow](workflows.md) or
[dataset downloads](datasets.md).
