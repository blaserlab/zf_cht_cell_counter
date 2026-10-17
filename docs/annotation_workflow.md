# Annotation and fine-tuning roadmap

## What must be annotated

The full pipeline learns two different targets:

1. **CHT segmentation:** one tissue-region mask for each source image. The
   current convention is an image named `sample.png` (or another supported
   image type), a LabelMe source file named `sample.json`, and the converted
   binary mask `sample_mask.png`.
2. **HSPC instance segmentation:** one integer label image named
   `sample_seg.npy`. Background is `0`; every cell instance must have its own
   positive integer ID. This is an instance map, not a binary mask and not just
   a count.

Both targets are needed for end-to-end fine-tuning. The current `train_count` pipeline requires both annotation sidecars even in
`tail` mode. Tail mode stops after CHT training/inference; it does not relax
the initial sidecar requirement. See [current workflows](workflows.md).

## Important limitation of the current converter

The present LabelMe converter uses only `shapes[0]` from each JSON and fills its
points as a polygon. It does not validate the shape label, combine several CHT
polygons, support holes, or reject unexpected shape types. Until that converter
is replaced and tested, annotators must draw **exactly one polygon** for the CHT
and label it `tail`. Multi-part CHT annotations are not safely supported.

HSPC annotations should be saved exactly as they are read by the existing
`_load_seg_mask` helper: `np.load(..., allow_pickle=True)` may return either a
plain NumPy array or a scalar object array containing a dictionary. When it is
a dictionary, the helper reads its `masks` value. The resulting array is cast
to `int32`. The validator should use this helper rather than introduce a second
interpretation of `_seg.npy`; a normalized dataset export may additionally
write the resulting two-dimensional integer array without changing its labels.

## Proposed user workflow

The `zf-annotate` commands below are proposals, not installed commands. Dataset
ZIP tooling is implemented separately in [dataset packaging](dataset_packaging.md).
Use train/test/validation as defined in [current workflows](workflows.md).

### 1. Create a dataset project

Add a future command such as:

```bash
zf-annotate init \
  --images /path/to/raw_images \
  --project /path/to/my_annotation_project \
  --cht-channel R \
  --hspc-channel G \
  --nd2-rgb-index GR
```

It should copy or link inputs without changing them, compute SHA-256 checksums,
assign stable image IDs, inspect dimensions/channels/dtypes, and write a
versioned `dataset.json`. It should fail early on duplicate basenames,
unsupported arrays, unreadable ND2 files, or ambiguous channel mappings.

Recommended project layout:

```text
my_annotation_project/
├── dataset.json
├── images/                 # immutable source images or links
├── annotations/
│   ├── cht/                # editable LabelMe JSON
│   └── hspc/               # editable instance annotations
├── exports/
│   ├── sample_mask.png     # normalized CHT binary mask
│   └── sample_seg.npy      # normalized HSPC instance map
├── review/
└── splits.csv
```

Never overwrite raw images during annotation or preprocessing.

### 2. Seed annotations with the pretrained model

Run the released model first and display its CHT and HSPC predictions as
editable proposals. The annotator should correct predictions rather than start
from a blank image. Preserve both the original prediction and the corrected
annotation so correction effort and model drift can be measured.

This is an efficiency feature, not ground truth generation: every seeded label
must be reviewed by a human who is blinded to experimental treatment when that
is scientifically appropriate.

### 3. Annotate the CHT

For the current LabelMe-based bridge:

1. Open the original image, not a resized screenshot.
2. Confirm the expected reporter channel and orientation.
3. Draw one polygon around the biologically defined CHT boundary.
4. Use the exact label `tail`.
5. Save `sample.json` beside the matching source image.
6. Convert and validate it before moving to cell annotation.

Before production, provide a wrapper that launches LabelMe with a fixed label
list and validates the JSON on save. The wrapper must show the resulting mask
overlay, not merely report that a file was written.

### 4. Annotate HSPC instances

Use an instance-aware editor such as Cellpose or a purpose-built napari plugin.
The protocol must define inclusion/exclusion rules for dim objects, touching
cells, cells intersecting the CHT boundary, truncated cells, artifacts, and
uncertain objects. Each accepted cell receives one integer ID, even when cells
touch. Export `sample_seg.npy` at exactly the source image height and width.

For production, prefer a napari-based front end because the same UI can show
the raw channels, CHT polygon/mask, model probabilities, editable HSPC labels,
and validation warnings. LabelMe can remain a supported CHT interchange format,
and Cellpose can remain an optional proposal generator; neither should define
the canonical dataset format.

The initial supported platform should be Linux with a graphical desktop. A lab
server can run the same application through a supported remote desktop or X11
session, but the GUI should not be described as working on a headless SSH
session. Keep validation and training available as CLI commands for servers and
automation.

### 5. Validate before training

Add a future command such as:

```bash
zf-annotate validate --project /path/to/my_annotation_project --report report.html
```

Validation should be non-destructive and should check:

- every manifest image exists and its checksum is unchanged;
- every annotation has a unique matching image ID;
- image, CHT mask, and HSPC map dimensions agree;
- the CHT mask is binary and non-empty;
- HSPC labels are a 2-D integer array with background `0`;
- positive instance IDs are compact or safely relabeled;
- instances do not contain impossible values or NaNs;
- cells outside the CHT are flagged for review, not silently deleted;
- ND2 channel mappings are recorded;
- no derived output has been mistaken for an input;
- annotator, review status, software version, and timestamps are present;
- optional grouping fields are internally consistent when supplied.

The validator should produce both machine-readable JSON and a visual HTML
report with overlays and thumbnails. Training should refuse unvalidated data
unless the user supplies an explicit expert-only override.

### 6. Review and measure agreement

At least a representative subset should be independently annotated twice.
Predefine adjudication rules and report:

- CHT Dice/IoU and boundary disagreement;
- HSPC count difference;
- instance precision, recall, and F1 at the selected IoU threshold;
- disagreement stratified by microscope, image size, experimental batch, and
  image-quality category.

Do not use the held-out publication validation set to tune annotation rules,
thresholds, or hyperparameters.

### 7. Freeze a dataset release

After adjudication, export a versioned, immutable dataset containing the
manifest, normalized masks, split assignments, annotation protocol, validation
report, checksums, provenance, and license. Archive the release in Zenodo or an
appropriate controlled repository. Keep raw or sensitive images out of a
public archive unless redistribution is permitted.

### 8. Fine-tune and evaluate

Only after dataset validation should `train_count` consume the frozen export.
Record the starting model commit, dataset version/checksum, random seeds,
split-grouping variables, preprocessing configuration, package commit, Python
environment, hardware, checkpoint, and selected thresholds. Always evaluate on
the untouched held-out validation group and compare against the unmodified pretrained
model.

### 9. Compare a user's images with the supported domains

A similarity report could help a user decide whether their images resemble the
Keyence or chem-screen training domains, but it should initially be advisory.
Raw-pixel cosine similarity is not reliable because translation, rotation,
resolution, black borders, exposure, and channel scaling can dominate it.

If implemented, compare cosine similarity between normalized embeddings from a
frozen, version-pinned feature extractor and reference centroids computed from
the Keyence and chem-screen training sets. Validate the score on held-out images
from both domains and on deliberately out-of-distribution images. Report both
scores and an `uncertain/out-of-domain` warning; do not silently route models by
similarity until that routing outperforms the current image-size rule on a
locked benchmark. Store the extractor version, preprocessing, reference-set
checksum, centroid files, and decision thresholds with the model release.

## Product implementation order

The smallest useful progression is:

1. **Complete the annotation protocol and canonical schema.** Add the laboratory
   rules and paper benchmarks to `docs/annotation_protocol.md` before building
   a GUI.
2. **Build `validate`.** A strict validator protects scientific correctness and
   is independently testable.
3. **Build import/export adapters.** Support LabelMe polygons and Cellpose
   masks, but normalize them into the canonical format.
4. **Add project initialization and manifests.** Eliminate filename guessing
   and preserve provenance/checksums.
5. **Add proposal-assisted annotation.** Reuse the pinned production model and
   preserve pre-correction predictions.
6. **Add a thin napari UI.** Reuse validator/import/export functions rather
   than embedding data rules in widgets.
7. **Connect validated exports to training.** Make grouped splits deterministic
   and emit a complete training manifest.
8. **Prototype domain similarity as a report.** Validate embedding similarity
   before considering it as automatic routing logic.
9. **Run usability testing.** Give a clean Linux graphical environment and a small blinded dataset
   to at least one person who did not write the code; observe completion time
   and failures without coaching.

Do not start with a custom GUI. The schema, validator, and annotation protocol
are the durable parts; UI choice can change later.

## Information needed from the research team

The following decisions materially affect implementation:

### Biological annotation policy

- Exact operational definition of the CHT boundary, including ambiguous edges.
- Exact definition of an HSPC and rules for dim, overlapping, partial,
  out-of-focus, and boundary-crossing cells.
- Whether a cell outside the CHT is ignored, recorded, or counted separately.
- Whether multiple disconnected CHT regions are biologically valid.
- Which reporter/channel identifies CHT and HSPCs for every acquisition type.

### Data and acquisition

- Five to ten representative de-identified images from each microscope,
  resolution, bit depth, channel order, and file format.
- Expected dataset size, typical cells per image, rare cases, and image-quality
  failure modes.
- Confirmation of the intended public Zenodo license for images and annotations.

### Existing annotation practice

- A representative LabelMe JSON saved by the simple Python LabelMe package; the
  current convention is one polygon for the CHT.
- Representative `_seg.npy` files in the format already accepted by
  `_load_seg_mask` (plain array or dictionary containing `masks`).
- Current written or unwritten adjudication rules.
- Who annotates, who reviews, and what level of microscopy expertise is
  required.
- Approximate annotation time per image and the most time-consuming corrections.

### Acceptance criteria

- Required agreement between annotators and acceptable count error.
- Primary model metric and clinically/biologically meaningful tolerance.
- Minimum performance by microscope/domain rather than only an aggregate score.
- Paper benchmark values and the exact dataset/split on which each was measured.
- Target Linux distribution(s), desktop/remote-display expectations, whether
  CPU fine-tuning is expected, and target GPU memory.

## First working session

Add the biological rules and benchmark values directly to
`docs/annotation_protocol.md`. Add redistributable test artifacts under
`tests/data/annotation/` in a follow-up change; if they cannot yet be committed,
provide them as an archive with filenames and checksums. The two images shared
in conversation are useful examples, but automated tests need the original
files plus their names and provenance rather than chat-rendered images.

For the next implementation session, provide:

1. one representative image plus its accepted CHT LabelMe JSON;
2. the matching accepted HSPC `_seg.npy`;
3. the written inclusion/exclusion rules in `docs/annotation_protocol.md`;
4. the paper's benchmark metrics and evaluation split description; and
5. confirmation that these specific artifacts may be used as automated test
   fixtures (or equivalent synthetic fixtures may be derived from them).

With those items, the next bounded implementation should be the canonical
dataset manifest and a read-only `validate` command with overlay-based tests.
