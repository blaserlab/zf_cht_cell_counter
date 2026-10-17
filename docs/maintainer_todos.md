# Maintainer input and release checks

These details cannot be established from the repository alone. Fill in the
spaces before describing the release as scientifically reproducible.

- **Server mapping:** actual leaf paths and existing split provenance for
  keyence, chem_screen, chem_screen large_files, and especially uw_images: ______.
  No original dataset directories were available in this checkout; historical
  documentation does not establish uw_images splits.
- **Additional original-image exclusions:** exact filenames/patterns not already
  in `BLOCKED_IMAGE_SUFFIXES`, with rationale: ______. In particular, identify
  unmarked patches/crops if present. No such exclusions were invented.
- **Short/missing annotations:** review the packaging report; explain incomplete
  full samples, invalid/orphan annotations and splits with fewer than two complete
  examples: ______.
- **Dataset license and redistribution:** image/annotation license, institutional
  restrictions, and attribution for each dataset: ______.
- **uw_images scientific use:** acquisition channels/reporters, preprocessing,
  suitable pretrained family or need for retraining: ______. No `uw_images`
  pretrained model identifier exists in the current configuration.
- **Counting acceptance:** exact example filenames, pinned model commit, command,
  expected counts, mask shapes, numerical tolerance, and verified hardware/runtime:
  ______. Synthetic fixture/model-forward tests are not scientific acceptance tests.
- **Training recipe:** frozen-split preprocessing/configuration and intended
  handling of the legacy splitter/from-scratch/oversized-image limitations described
  in [workflows](workflows.md): ______. Confirm whether currently unused training
  flags should be wired up in a separate workflow change: ______.
- **Annotation intent:** confirm first-polygon-only conversion and dataset-specific
  channel/inclusion rules against [the existing protocol](annotation_protocol.md): ______.
- **After upload/publication:** run both downloader modes against the actual Zenodo
  files, repeat them to verify cache reuse, and validate the real counting/training
  examples. Live Zenodo downloading has not been verified by local fixtures.
