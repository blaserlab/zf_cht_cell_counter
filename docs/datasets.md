# Download public datasets

The annotated dataset has no assigned DOI. You can run `zf_package_data` now.
It writes `"doi": null` in `dataset-manifest.json` by default. Once Zenodo assigns
the dataset version a DOI, set `ZF_CHT_DATASET_DOI` to that bare DOI before
packaging, or enter the DOI directly in the existing manifest before upload.

After publication, set `ZF_CHT_DATASET_DOI` to the dataset version's DOI in
your shell before running either download command. The six reviewer PNGs can
be used directly with `run_count` without setting this variable.

```bash
zf_download_data examples --destination ./data
zf_download_data all --destination ./data
```

`examples` retrieves only `zf-cell-counter-examples.zip`; `all` retrieves every
full-data part, without the examples ZIP. Both read `dataset-manifest.json`
through file links returned by Zenodo's public record API. No authentication
is needed. Size is printed before confirmation; add `--yes` for automation.
`--cache-dir ./download-cache` overrides the default `./.zf-data-cache`.
Valid cached ZIPs are reused. Downloads stream to disk and must match the
manifest's compressed size and SHA-256 before automatic extraction.

The destination is the parent of this archive layout:

```text
data/zf_cht_cell_counter_dataset/
├── keyence/{train,test,validation,example}/
├── chem_screen/{train,test,validation,example}/
├── chem_screen/large_imgs/{train,test,validation,example}/
└── uw_images/{train,test,validation,example}/
```

Only `example/` paths are created by `examples`; only train/test/validation paths
are created by `all`. Empty splits have no files and need not create directories.
For example, ordinary Keyence examples are in
`data/zf_cht_cell_counter_dataset/keyence/example/`; large chem-screen examples
are in `data/zf_cht_cell_counter_dataset/chem_screen/large_imgs/example/`.
To count the archive with the combined model, pass
`data/zf_cht_cell_counter_dataset` as `--img_dir`. At that root, the program
collects the Keyence, Opera Phenix, and large Opera Phenix example folders.
For the manuscript settings, use `--cht_preprocessing_backend cv2_roi_local`.

Nested source paths are retained. When selected examples have the same relative
filename across splits, they get a split subdirectory beneath `example/`.

Extraction rejects traversal paths and symlinks. Identical existing files are
accepted; different files are preserved and cause an error. Use a clean destination
or move conflicts before retrying. Keep space for ZIPs, extracted files, and a
staging copy of the archive contents. Annotation bytes are preserved without
parsing JSON or loading/unpickling `_seg.npy`.

Packaging copies only complete image/JSON/segmentation triplets. Incomplete
triplets are skipped and reported locally; annotation contents are not validated.
Each source group contributes up to two annotated examples, selected first from
validation, then test, then train. Full-data archives retain the original splits.
The six PNGs supplied with the manuscript are described in the
[reviewer walkthrough](../README.md#run-the-six-reviewer-images).
