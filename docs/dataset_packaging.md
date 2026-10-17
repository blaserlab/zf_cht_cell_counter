# Package datasets and publish on Zenodo

Run packaging on the server holding the original datasets. No source files are
moved, renamed, rewritten, or deleted. Originals remain authoritative.

## 1. Inspect the server and map existing splits

The repository and its older documentation do not contain the dataset tree.
The only `uw_images` source evidence is a laboratory ND2 path in `utils/q_viz.py`;
it does not establish any split structure. Do not assume it matches the other
datasets. Inspect the server first, for example:

```bash
find /actual/data/root -maxdepth 4 -type d
```

Copy [`dataset_sources.template.json`](dataset_sources.template.json) to
`dataset_sources.json` and replace each list with the actual **leaf folders**
for that already assigned split. Paths can be absolute or relative to the JSON
file. Each split accepts multiple folders. Map `chem_screen_large_files` to its
existing train/test/validation folders; the packager merges these with the
regular chem-screen split destinations.

All four source groups and all three split keys are required. Use `[]` only
when you have confirmed a split/group has no corresponding source folder.
There is deliberately no default server layout, inferred split, random split,
or automatic mapping of a flat `uw_images` folder. If uw_images is flat and no
split assignments exist, stop and supply an authoritative assignment before
packaging it. Do not create assignments merely to make packaging succeed.
Nested directories are reported as unmapped errors so omitted original data
cannot silently disappear; map their leaf folders explicitly or point at a
clean source view containing only the original split files.

## 2. Inventory, package, and inspect

From an installed checkout on the data server:

```bash
zf_package_data --sources ./dataset_sources.json \
  --output /path/to/release-inventory --report-only
# Inspect /path/to/release-inventory/packaging-report.json and correct mappings.
zf_package_data --sources ./dataset_sources.json \
  --output /path/to/zenodo-upload --target-mib 2048
```

The output directory must be new/empty and in a separate tree from sources.
Use another empty output directory after correcting an error; existing release
files are never overwritten. `python -m zf_cht_cell_counter.data.package` is an
equivalent invocation if console scripts are unavailable.

| Option | Default | Meaning |
|---|---|---|
| `--sources` | required | JSON mapping of existing split leaf folders |
| `--output` | required | Empty release output directory outside source trees |
| `--target-mib` | `2048` | Positive soft uncompressed-size target per full archive, in MiB |
| `--report-only` | false | Scan and write report, without ZIPs or release manifest |

The size target includes an allowance for ZIP headers and uses uncompressed
source sizes. It is not an exact compressed-size cap. A single sample larger
than the target stays together in one oversized ZIP. Full splits are chunked
into independent ZIPs; no multipart-archive software or other parts are needed
to extract one ZIP. Each dataset has one examples ZIP, not size-sharded.

### Selection and pairing

The packager imports the same `MODEL_INPUT_EXTS` and
`is_blocked_model_input_name`/`BLOCKED_IMAGE_SUFFIXES` used by model input
collection. These live in the dependency-free `utils/input_rules.py` and are
re-exported by `utils/file_io.py`. Supported inputs are `.png`, `.tif`, `.tiff`,
`.jpeg`, `.jpg`, `.nd2`, and original `.npy` arrays. The block list excludes
known masks, probabilities, instance maps, weights, normalized arrays, flows,
full-image derivatives, overlaps, and cell segmentation visualizations.

Only images pass through image suffix exclusions. For an eligible
`sample.<extension>`, the packager separately looks for exact, same-folder
`sample.json` and `sample_seg.npy`. This retains legitimate `_seg.npy`
annotations even though `_seg.npy` is excluded as an image. JSON must contain
recognizable LabelMe `shapes[0].points` coordinate pairs, matching the current
converter's contract; invalid/unrelated JSON is reported and omitted. This is
not biological annotation validation. NPY annotation payloads are not loaded.

Full archives retain every eligible image and whichever valid matching
annotations exist. Missing/invalid annotations are listed explicitly; orphan
annotations and unrelated files are omitted. Examples use only samples with
both annotations. Within each existing split, eligible complete samples are
ordered by SHA-256 of `dataset/split/image-filename`; the first two are copied.
The choice does not depend on server directory names or traversal order.
Fewer than two complete samples is reported; no substitute from another split
is taken. Fix/review short examples before publishing a release advertised as
having two per split.

Ambiguous same-basename images (including multiple formats), case-mismatched
annotation names, duplicate source assignments, and destination conflicts are
errors before any ZIP is created. Normal runtime image selection prioritizes
ND2, PNG, TIFF/TIF, JPEG/JPG, NPY; packaging deliberately reports ambiguous
originals rather than silently dropping a potentially distinct original.
Same-basename samples from regular chem-screen and large_files are conflicts,
even if their bytes match. Resolve the source map explicitly; no overwrite or
renaming hides the conflict.

**TODO — maintainer input:** shared filename rules cannot identify unmarked
patches/crops or lab-specific image exclusions. Supply exact additional rules
and their scientific reason here: ______. No additional filename patterns are
guessed. Confirm uw_images split provenance and large_files mapping: ______.

### Generated files and layout

```text
zenodo-upload/
├── dataset-manifest.json
├── packaging-report.json
├── keyence-train-001.zip
├── keyence-test-001.zip
├── keyence-validation-001.zip
├── chem_screen-<split>-<part>.zip
├── uw_images-<split>-<part>.zip
├── keyence-examples.zip
├── chem_screen-examples.zip
└── uw_images-examples.zip
```

The part numbering expands as needed. ZIPs use these internal paths:

- Full: `images/<dataset>/<train|test|validation>/<original filename>`.
- Example: `examples/<dataset>/<train|test|validation>/<original filename>`.

There is no source-folder basename prefix. Chem-screen large_files is merged
into the regular chem-screen destinations. Each image and available matching
annotations are in the same archive.

The version-1 manifest records the configured DOI and every ZIP's filename,
`classification` (`full` or `example`), dataset, splits, compressed byte size,
SHA-256, extraction root, and exact member paths with byte sizes and SHA-256.
`packaging-report.json` records source paths, counts, missing/invalid/orphan
annotations, exclusions, ignored files, conflicts, short examples, and TODOs.
Inspect it locally; it can contain private server paths.

## 3. Upload, then publish

1. Run the packaging script on the original-data server.
2. Inspect the report, ZIP member lists, counts, split assignments, checksums,
   and example selections. Check license/redistribution and resolve TODOs.
3. Upload **all generated `*.zip` files and `dataset-manifest.json`** to the
   reserved Zenodo record configured in `data/config.py`. The report is a local
   audit artifact and need not be uploaded. Do not change ZIPs without
   regenerating the manifest.
4. Publish the record. A reserved DOI or private draft alone cannot be used by
   the public downloader.
5. In a fresh destination, verify both downloader modes against published files:

```bash
zf_download_data examples --destination ./published-check --cache-dir ./published-cache --yes
zf_download_data all --destination ./published-check --cache-dir ./published-cache --yes
# Repeat to verify cache reuse and idempotent extraction:
zf_download_data examples --destination ./published-check --cache-dir ./published-cache --yes
zf_download_data all --destination ./published-check --cache-dir ./published-cache --yes
```

Then run the [minimal counting example](workflows.md) with the pinned model
revision and record the expected counts/mask dimensions/tolerances. Local
synthetic fixture tests establish packaging/transfer behavior; they do not
establish scientific accuracy or live Zenodo availability.
