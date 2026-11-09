## Current annotation workflow

Annotation currently uses LabelMe for the CHT boundary and Cellpose for
individual HSPCs. The repository does not provide a `zf-annotate` command
or an integrated annotation interface.

### 1. Prepare the images

Keep the original images unchanged. Prepare a working folder containing
the images you want to annotate.

For training, use a flat folder with matching filenames:

```text
annotated_images/
├── sample_01.png
├── sample_01.json
├── sample_01_seg.npy
├── sample_02.png
├── sample_02.json
└── sample_02_seg.npy
```

Save each image's annotations beside that image. Keep their original
dimensions and coordinate system.

### 2. Install the annotation tools

From the repository directory, install the optional annotation dependencies:

```bash
python -m pip install -e '.[labelling]'
```

LabelMe and Cellpose require a graphical desktop or a working remote
display session.

### 3. Annotate the CHT in LabelMe

Launch LabelMe:

```bash
labelme /path/to/annotated_images
```

For each image:

1. Open the original image and confirm the expected channel and orientation.
2. Draw exactly one polygon around the CHT.
3. Use the label `tail`.
4. Save the annotation with the same basename as the image:
   `sample_01.png` → `sample_01.json`.

For zebrafish embryos at 72–96 hpf, outline the blood vessel network along
the underside of the tail. Start just behind the yolk extension and follow
the network until it narrows. Keep the yolk outside the annotation. Where
the boundary is faint, use nearby visible regions to guide the outline.

Annotate the CHT as one continuous region. Keep fluorescence artifacts
within that region inside the CHT annotation; do not trace around them.

The current converter uses only the first polygon in the LabelMe JSON.
Do not draw multiple CHT polygons or add unrelated shapes to that file.

### 4. Annotate HSPCs in Cellpose

Launch the Cellpose interface:

```bash
python -m cellpose
```

Open each image and annotate individual HSPCs. If using automatic
segmentation to generate initial masks, inspect and correct those masks
before accepting them.

Follow the laboratory annotation rules:

- Identify cells by their fluorescence and expected morphology.
- Include dim or out-of-focus cells when they match the expected morphology.
- Separate touching or overlapping cells using their identifiable centers.
- Include partial cells and cells at the image edge.
- Annotate cells crossing or outside the CHT boundary.
- Do not annotate imaging artifacts as HSPCs.

Save the Cellpose segmentation as `sample_01_seg.npy` beside
`sample_01.png`.

The repository accepts either a two-dimensional instance-label array or
a Cellpose dictionary containing a `masks` entry. Background must be `0`;
each cell must have its own positive integer ID. The label array must
match the source image's height and width.

### 5. Check the annotations

Before training, inspect the annotations in the editing tools and confirm:

- Every image has a matching `.json` and `_seg.npy`.
- Each CHT JSON contains exactly one polygon labeled `tail`.
- CHT and HSPC annotations align with the original image.
- Individual HSPCs have separate instance labels.
- Filenames match exactly, including capitalization.
- Model predictions have not been mistaken for reviewed annotations.

Both annotation files are required by the current training pipeline,
including when using `--mode tail`.

There is currently no integrated `zf-annotate validate` command.

### 6. Inspect the generated CHT masks

The training pipeline generates `_mask.png` files from the LabelMe JSONs.
To generate them separately for inspection, use the existing converter:

```bash
python - <<'PY'
from zf_cht_cell_counter.preproc.gen_labels import gen_all_labelme

gen_all_labelme("/path/to/annotated_images")
PY
```

This writes `sample_01_mask.png` beside the matching JSON, with a white
CHT region on a black background. Inspect its alignment against the
original image. The converter can overwrite existing `_mask.png` files,
so use it in your annotation working folder.

### 7. Fine-tune using the annotated images

For example, to start from the Keyence models:

```bash
train_count \
  --img_dir /path/to/annotated_images \
  --inf_dir ./training-run \
  --model_dir ./trained-models \
  --cht_starting_model keyence \
  --hspc_starting_model keyence \
  --mode full \
  --perc_test 0.1 \
  --perc_val 0.1
```

The current training pipeline creates its own train, test, and validation
directories from the flat input folder. Do not combine an existing held-out
publication validation set with new training inputs.

Record the code commit, starting model revision, annotation rules, and
training settings used for the run.

### 8. Package an existing split dataset for Zenodo

Once the dataset and annotations have been reviewed, use the existing
`zf_package_data` command with a source mapping for its train, test, and
validation folders.

Packaging preserves the existing split assignments. It checks for complete
image/JSON/segmentation triplets, but does not establish that the annotations
are biologically correct.
