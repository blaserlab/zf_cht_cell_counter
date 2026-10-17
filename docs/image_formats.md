# Images, channels, and annotations

Original model-input extensions are `.png`, `.tif`, `.tiff`, `.jpg`, `.jpeg`,
`.nd2`, and `.npy`. Input collection is nonrecursive. Exact derived suffixes are
shared in [`utils/input_rules.py`](../src/zf_cht_cell_counter/utils/input_rules.py).
The packager uses those same rules. Unmarked crops/patches cannot be identified
from filenames alone; maintainers must supply any additional original-image rules.

For one original `sample.png` (or other supported extension), use:

```text
sample.png        original image
sample.json       CHT LabelMe annotation
sample_seg.npy    HSPC instance annotations
```

The basename must match exactly. Keep images with their annotations in the
same source split folder. Do not include image extensions inside sidecar
basenames. Full dataset packaging includes incomplete samples and reports their
missing annotations; examples require both annotations.

CHT JSON currently uses the first shape's `points` polygon. Use one continuous
polygon labeled `tail`; multiple regions/holes are not safely represented by
the converter. Training generates `sample_mask.png`; that derived mask is not
part of the original-dataset archives.

HSPC annotations are either integer label arrays or scalar object arrays
containing a dictionary with a `masks` entry. Background is 0; each cell uses a
positive instance ID. The runtime loader casts to `int32`. Match the original
image's spatial dimensions. Object-array annotations may use pickle; load only
trusted files. Packaging and downloading never unpickle them.

## Channel behavior

Pretrained models specify `rgb_to_grey` in their JSON. Current model families
use the repository's Runx1-mCherry training domains; suitability for another
reporter or acquisition setup must be checked rather than assumed.

| Mode | Effect |
|---|---|
| `rgb` / `none` | Three-channel model input |
| `stdgreyconv` | Fixed RGB-to-grey conversion (0.299 R + 0.587 G + 0.114 B) |
| `learn_grey` | Model learns a 1×1 channel conversion |
| `pick_red`, `pick_green`, `pick_blue` | Use the selected color channel |
| `auto` | Loader/model automatic channel handling; confirm behavior on your acquisition before a study |

For ND2, install `.[nd2]`. `--nd2_rgb_index GR` maps ND2 channel 0 to green
and channel 1 to red. Inference defaults are `--cht_nd2_chan R` and
`--hspc_nd2_chan G`; training defaults for both are `None`. Channel mappings
must match actual acquisition order. `--nd2_rgb_index` is a free string; its
length should match the ND2 channel count. R/G/B/GREY channel selection is
separate from the metadata's RGB-to-grey setting.

**TODO — lab input:** record reporter/channel order, bit depth, projection rules,
and the intended model family for every released uw_images acquisition: ______.
See [annotation protocol](annotation_protocol.md) for existing biological rules.
