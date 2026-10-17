# Laboratory annotation protocol

This document contains annotation guidelines and published benchmark targets.

## CHT annotation

- **Tool:** Python LabelMe package.
- **Current geometry:** Exactly one polygon per image.
- **Label:** `tail`.
- **Boundary definition:** For zebrafish embryos at 72–96 hpf (the developmental stages represented in this tool's training data), outline the blood vessel network along the underside of the tail. Start just behind the yolk extension—the narrow, typically highly fluorescent part of the yolk that stretches toward the tail—and follow the blood vessel network until it narrows. Keep the yolk outside the annotation. Where the boundary is faint, use nearby visible regions to guide the outline.
- **Disconnected regions:** Annotate the CHT as one continuous region.
- **Exclusions/artifacts:** Keep fluorescence imaging artifacts within the CHT region inside the annotation. The HSPC models should exclude these artifacts during inference.

## HSPC annotation

- **Saved form:** A `_seg.npy` file accepted by `_load_seg_mask`: either an array of instance labels (`0` = background; `1`, `2`, `3`, etc. = unique cell IDs) or a scalar object containing a dictionary with a `masks` entry.
- **Cell inclusion rule:** On the Blaser lab's fluorescence microscopes (Opera Phenix Plus at 20× and Keyence BZ-X710 at 10×), cells are annotated as areas of high fluorescence without clearly defined boundaries. Their appearance may differ depending on your imaging platform and settings.
- **Dim/out-of-focus cells:** Annotate if their appearance matches the expected cell morphology on your imaging platform.
- **Touching or overlapping cells:** Separate individual cells based on their identifiable centers.
- **Partial and image-edge cells:** Annotate as HSPCs.
- **Cells crossing/outside the CHT boundary:** Annotate as HSPCs.
- **Artifacts:** Do not annotate as HSPCs.

## Public example and license

- **Intended archive:** versioned Zenodo record.
- **Example image filenames/checksums:** TODO.
- **Image/annotation license:** TODO — confirm before upload.
- **Consent or institutional restrictions:** TODO or `not applicable`, with a
  brief basis.
- **Expected-output manifest:** TODO — model commit, command, count, mask shape,
  and accepted numerical tolerance.
