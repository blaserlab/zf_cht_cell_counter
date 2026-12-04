"""Configuration for packaging and downloading the annotated dataset."""

import os
import re

MANIFEST_FILENAME = "dataset-manifest.json"
DATASETS = ("keyence", "chem_screen", "uw_images")
SPLITS = ("train", "test", "validation")


def dataset_doi():
    value = os.environ.get("ZF_CHT_DATASET_DOI", "").strip()
    if not value:
        return None
    if not re.fullmatch(r"10\.5281/zenodo\.[1-9][0-9]*", value):
        raise ValueError("ZF_CHT_DATASET_DOI must be a bare Zenodo DOI for the dataset version.")
    return value
