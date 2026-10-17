# Downloading datasets

The configured dataset DOI is defined once in
[`data/config.py`](../src/zf_cht_cell_counter/data/config.py) as `DATASET_DOI`.
It currently refers to a reserved Zenodo record. ZIPs and the manifest have not
been uploaded yet. A reservation does not make files public.

After the maintainer uploads and publishes the release:

```bash
# Only the three small example ZIPs:
zf_download_data examples --destination ./data
# All full-dataset ZIPs; does not also fetch examples:
zf_download_data all --destination ./data
```

Each command retrieves the published record's file links through the Zenodo API,
reads `dataset-manifest.json`, and selects archives by classification. It does
not construct guessed ZIP URLs. If the record is private/unpublished, has no
files, or lacks the manifest, the command reports the unavailable prerequisite.
Network connection failures are reported separately as download failures.

The command prints the total compressed bytes and extracted bytes before
asking for confirmation. Add `--yes` for an explicit noninteractive download.
Only the small manifest is requested before that confirmation.

```bash
zf_download_data examples --destination ./data --cache-dir ./download-cache --yes
zf_download_data all --destination ./data --cache-dir ./download-cache --yes
```

| Argument | Default | Effect |
|---|---|---|
| `mode` | required: `examples` or `all` | Three example ZIPs, or every full ZIP |
| `--destination` | current directory | Parent of `examples/` or `images/`; do not append those names yourself |
| `--cache-dir` | `./.zf-data-cache` | Stores verified ZIPs and interrupted `*.part` downloads |
| `--yes` | false | Confirms downloading without an interactive prompt; size is still printed |

## Resulting paths

```text
data/
├── examples/
│   ├── keyence/{train,test,validation}/
│   ├── chem_screen/{train,test,validation}/
│   └── uw_images/{train,test,validation}/
└── images/
    ├── keyence/{train,test,validation}/
    ├── chem_screen/{train,test,validation}/
    └── uw_images/{train,test,validation}/
```

Only the selected mode's tree is created. Absent/empty source splits have no
files and may not create a directory. Every archive already contains its final
`images/…` or `examples/…` prefix. Chemical-screen `large_files` samples go into
`chem_screen/<existing split>/`, with no extra `large_files` directory.

## Integrity, restart, and conflicts

Downloads stream to disk. A partial file resumes using HTTP Range when supported;
a server that ignores Range causes a clean restart. SHA-256 and byte sizes are
checked against the manifest before extraction. ZIP contents and extracted file
hashes are also checked against the manifest. The manifest is retrieved through
HTTPS from the published record; checksums establish consistency with that record,
not an independent signature.

Reruns reuse verified cached ZIPs and accept identical extracted files. Existing
files with different content cause an error and are preserved. Move conflicting
files or select a new destination/cache directory before retrying. Corrupt partials
with a checksum mismatch are removed so a retry can start cleanly. Do not edit the
manifest to bypass verification.

Extraction rejects traversal paths, absolute paths, backslashes, symlinks,
encrypted/special members, duplicate paths, and unexpected archive members.
Files are verified in temporary staging and published with exclusive creation.
Keep enough space for compressed archives, extracted data, and staging for one
archive. Never load an untrusted pickle-based `_seg.npy`; packaging/downloading
preserves annotation bytes without unpickling them.

The definitions are **train** = weight updates, **test** = evaluation during
training, **validation** = held out for final evaluation. Examples are copies
of these assignments, not newly sampled training splits. See
[workflows](workflows.md) before training: the current `train_count` command
resplits flat input rather than directly consuming a published split tree.
