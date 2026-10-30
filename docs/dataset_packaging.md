# Package datasets for Zenodo

On the machine holding the existing source datasets, install the package, then:

```bash
cp docs/dataset_sources.template.json dataset_sources.json
# Edit paths only if needed.
zf_package_data
```

`dataset_sources.json` is Git-ignored because it may contain private paths.
Each of the four groups explicitly maps `train`, `test`, and `validation` to
lists of existing source directories. Relative paths resolve beside the JSON;
absolute paths work too. Multiple folders and nested subdirectories are supported.
No split assignments are inferred or changed. Missing directories are errors;
use an empty list only for an intentionally absent split.

Packaging copies only complete triplets: `.png`, `.tif`, `.tiff`, or `.nd2`
(case insensitive), with exact same-folder `<stem>.json` and `<stem>_seg.npy`.
The existing `utils/input_rules.py` blocked suffixes exclude derived images.
Incomplete triplets are skipped and reported; orphan annotations are reported
and omitted. Packaging does not open images, validate annotation contents,
parse LabelMe, load NPY files, or run inference. All included bytes are preserved.
Source data is read directly without copying or reorganizing it beforehand.
Conflicting archive filenames are errors rather than silent overwrites.

The default output is a new or empty `./zenodo-upload` directory, separate from
sources. Full-data parts are `zf-cell-counter-data-001.zip`, etc.; one
`zf-cell-counter-examples.zip` contains all four example groups. Each group gets
two complete samples, chosen from validation, then test, then train, sorted by
relative filename within each split. Short groups are reported. Examples remain
in the full-data splits. Relative paths are preserved; if selected examples share
a relative filename across splits, their original split is added beneath
`example/` to avoid collisions. The manifest records original group, split,
relative source image filename and image SHA-256.

```bash
zf_package_data --sources ./dataset_sources.json --output ./zenodo-upload \
  --zip-target-gb 10 --record-quota-gb 50 --release-version 1.0.0
# Alternatively specify the soft target exactly:
zf_package_data --output ./another-empty-directory --zip-target-bytes 10000000000
```

GB always means decimal GB. The default soft target is 10,000,000,000
uncompressed source bytes, with parts divided only between complete triplets.
A triplet larger than the target gets its own oversized part and is reported.
Actual compressed sizes and ZIP hashes are calculated after writing.

Zenodo's [official quota documentation](https://help.zenodo.org/docs/deposit/manage-quota/)
specifies at most 100 uploaded files and a default **total record quota of
50,000,000,000 bytes**; extra quota up to 200 GB requires approval/allocation.
ZIP packaging is recommended for deposits of 20 or more files. The command counts
all ZIPs plus the manifest toward the file limit and the total upload bytes.
No individual ZIP may exceed the selected record quota. Releases exceeding the
quota or file limit fail and are not reported ready. More ZIP parts cannot make
a 60 GB release fit a 50 GB record: request/allocate additional quota (then pass
`--record-quota-gb`) or use multiple linked records. Increase the ZIP target if
too many upload files are generated.

Before publication:

1. Inspect `packaging-report.json`, the selected examples, ZIP list, and total size.
   This report may contain private source paths and normally **must not be uploaded**.
2. Upload exactly all generated ZIPs and `dataset-manifest.json`. The command prints
   their exact names. Do not edit ZIPs without regenerating the manifest.
3. Publish the Zenodo record. The reserved DOI `10.5281/zenodo.23440804` is preserved.
4. Set the final version-specific DOI in the single configuration constant
   `DATASET_DOI` in `src/zf_cht_cell_counter/data/config.py` after publication.
5. Test both download modes from a clean destination and cache (see [downloads](datasets.md)).

No uploads or publication are automated. Local fixture tests cover transport,
not scientific annotation correctness, model accuracy, or live Zenodo availability.
Models are obtained separately through Hugging Face and never included in these
triplet-only ZIPs. Dataset installation and model installation are independent.
