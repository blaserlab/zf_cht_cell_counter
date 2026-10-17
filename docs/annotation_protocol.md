# Laboratory annotation protocol

This is the repository location for the research team's biological annotation
rules and published benchmark targets. Complete it through a normal pull request
so protocol changes are versioned with the software and can be cited by dataset
and model releases.

Do not put private participant information, credentials, or non-redistributable
images in this document.

## CHT annotation

- **Tool:** Python LabelMe package.
- **Current geometry:** exactly one polygon per image.
- **Label:** `tail`.
- **Boundary definition:** TODO — describe landmarks and how to resolve faint or
  ambiguous boundaries.
- **Disconnected regions:** TODO — state whether they are invalid or how they
  should be represented.
- **Exclusions/artifacts:** TODO.

## HSPC annotation

- **Saved form:** `_seg.npy` accepted by `_load_seg_mask`: either an array or a
  scalar object containing a dictionary with a `masks` entry.
- **Background:** integer `0`.
- **Instances:** positive integer labels, one ID per cell.
- **Cell inclusion rule:** TODO.
- **Dim/out-of-focus cells:** TODO.
- **Touching or overlapping cells:** TODO.
- **Partial and image-edge cells:** TODO.
- **Cells crossing/outside the CHT boundary:** TODO.
- **Artifacts:** TODO.

## Acquisition and channels

Complete one row per supported acquisition domain.

| Domain | Microscope | File type | Shape/bit depth | Channel order | CHT reporter/channel | HSPC reporter/channel |
|---|---|---|---|---|---|---|
| Keyence | TODO | TODO | TODO | TODO | TODO | TODO |
| Chem screen | TODO | TODO | TODO | TODO | TODO | TODO |

## Review and adjudication

- **Who may annotate:** TODO.
- **Who reviews annotations:** TODO.
- **Double-annotated proportion:** TODO.
- **Disagreement resolution:** TODO.
- **Annotation rejection criteria:** TODO.

## Paper benchmarks

Copy values from the final manuscript or analysis output and identify the exact
frozen dataset and split. Do not enter remembered or rounded values without a
source.

| Task/domain | Dataset version | Split definition | Metric | Value | Source file/table |
|---|---|---|---|---:|---|
| CHT / Keyence | TODO | TODO | TODO | TODO | TODO |
| CHT / chem screen | TODO | TODO | TODO | TODO | TODO |
| HSPC / Keyence | TODO | TODO | TODO | TODO | TODO |
| HSPC / chem screen | TODO | TODO | TODO | TODO | TODO |
| HSPC / combined | TODO | TODO | TODO | TODO | TODO |

## Public example and license

- **Intended archive:** versioned Zenodo record.
- **Example image filenames/checksums:** TODO.
- **Image/annotation license:** TODO — confirm before upload.
- **Consent or institutional restrictions:** TODO or `not applicable`, with a
  brief basis.
- **Expected-output manifest:** TODO — model commit, command, count, mask shape,
  and accepted numerical tolerance.
