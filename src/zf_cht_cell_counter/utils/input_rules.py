"""Shared filename rules; dependency-free for dataset tooling."""

COMMON_DERIVED_SUFFIXES = (
    "_mask.png",
    "_norm.npy",
    "_seg.npy",
    "_inst.npy",
    "_probs.npy",
    "_full.npy",
    "_full.png",
    "_cellseg.png",
    "_overlap.png",
    "_flows.tif",
    "_flows.tiff",
    "_flows.png",
    "_weight.npy",
)

BLOCKED_IMAGE_SUFFIXES = (
    "_flows.tif",
    "_flows.tiff",
    "_flows.png",
    "_cellseg.png",
    "_overlap.png",
    "_full.png",
    "_probs.npy",
    "_inst.npy",
    "_seg.npy",
    "_norm.npy",
    "_full.npy",
    "_mask.png",
    "_mask.npy",
    "_weight.npy",
)

## well suipported by PIL
IMAGE_EXTS = (".png", ".tif", ".tiff", ".jpeg", ".jpg", ".nd2")
MODEL_INPUT_EXTS = IMAGE_EXTS + (".npy",)


def is_blocked_model_input_name(filename: str) -> bool:
    return str(filename).lower().endswith(BLOCKED_IMAGE_SUFFIXES)
