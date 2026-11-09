"""Package complete source triplets without reading scientific file contents."""

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

from .config import DATASET_DOI, MANIFEST_FILENAME, SPLITS
from ..utils.input_rules import BLOCKED_IMAGE_SUFFIXES

GROUPS = {
    "keyence": "keyence",
    "chem_screen": "chem_screen",
    "chem_screen_large_files": "chem_screen/large_imgs",
    "uw_images": "uw_images",
}
ROOT = "zf_cht_cell_counter_dataset"
IMAGE_EXTENSIONS = {".png", ".tif", ".tiff", ".nd2"}
DEFAULT_QUOTA = 50_000_000_000


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inventory(sources, base=Path(".")):
    if not isinstance(sources, dict) or set(sources) != set(GROUPS):
        raise ValueError("Sources must contain exactly: " + ", ".join(GROUPS))
    samples = []
    report = {"notice": "LOCAL REVIEW ONLY: may contain private paths; normally do not upload",
              "incomplete": [], "orphans": [], "short_examples": [], "oversized_triplets": []}
    destinations = set()
    roots = []
    for group, dataset in GROUPS.items():
        mapping = sources[group]
        if not isinstance(mapping, dict) or set(mapping) != set(SPLITS):
            raise ValueError(f"{group}: expected train, test, validation")
        for split in SPLITS:
            folders = mapping[split]
            if not isinstance(folders, list) or any(not isinstance(f, str) or not f for f in folders):
                raise ValueError(f"{group}/{split}: expected a list of folder paths")
            for folder in folders:
                root = (Path(base) / Path(folder).expanduser()).resolve()
                if not root.is_dir():
                    raise ValueError(f"Missing source directory: {root}")
                if root in roots:
                    raise ValueError(f"Source directory assigned more than once: {root}")
                roots.append(root)
                files = sorted((p for p in root.rglob("*") if p.is_file()),
                               key=lambda p: p.relative_to(root).as_posix())
                paired = set()
                for image in files:
                    if image.suffix.lower() not in IMAGE_EXTENSIONS or image.name.lower().endswith(BLOCKED_IMAGE_SUFFIXES):
                        continue
                    annotation = image.with_suffix(".json")
                    if not annotation.is_file():
                        annotation = root.parent.parent / (image.stem + ".json")
                    companions = [annotation, image.with_name(image.stem + "_seg.npy")]
                    paired.update(p for p in companions if p.is_file())
                    missing = [p.name for p in companions if not p.is_file()]
                    if missing:
                        report["incomplete"].append({"image": str(image), "missing": missing})
                        continue
                    relative = image.relative_to(root)
                    paths = [image, *companions]
                    names = [
                        f"{ROOT}/{dataset}/{split}/{(relative.parent / p.name).as_posix()}"
                        for p in paths
                    ]
                    for name in names:
                        if "\\" in name or ":" in name:
                            raise ValueError(f"Nonportable archive filename: {name}")
                        if name in destinations:
                            raise ValueError(f"Conflicting archive destination: {name}; use distinct relative source names")
                        destinations.add(name)
                    samples.append({"group": group, "split": split, "relative": relative.as_posix(),
                                    "files": paths, "names": names})
                report["orphans"].extend(str(p) for p in files if
                    (p.suffix == ".json" or p.name.endswith("_seg.npy")) and p not in paired)
    return samples, report, roots


def select_examples(samples, report):
    selected = []
    priority = {"validation": 0, "test": 1, "train": 2}
    for group in GROUPS:
        choices = sorted((s for s in samples
                         if s["group"] == group and s["split"] == "validation"),
                         key=lambda s: (priority[s["split"]], s["relative"]))[:2]
        if len(choices) < 2:
            report["short_examples"].append(f"{group}: {len(choices)}/2 complete examples")
        selected.extend(choices)
    return selected


def write_archive(output, filename, classification, samples):
    logical_paths = set()
    names = set()
    with zipfile.ZipFile(output / filename, "x", zipfile.ZIP_DEFLATED, allowZip64=True) as archive:
        for sample in samples:
            split = "example" if classification == "examples" else sample["split"]
            prefix = f"{ROOT}/{GROUPS[sample['group']]}/{split}"
            logical_paths.add(prefix)
            for source, full_name in zip(sample["files"], sample["names"]):
                relative = Path(sample["relative"]).parent / source.name
                if classification == "examples" and sum(
                    s["group"] == sample["group"] and s["relative"] == sample["relative"]
                    for s in samples
                ) > 1:
                    relative = Path(sample["split"]) / relative
                name = f"{prefix}/{relative.as_posix()}" if classification == "examples" else full_name
                if name in names:
                    raise ValueError(f"Conflicting example destination: {name}; use unique relative sample names")
                names.add(name)
                archive.write(source, name)
    path = output / filename
    return {"filename": filename, "classification": classification,
            "bytes": path.stat().st_size, "sha256": sha256(path),
            "logical_paths": sorted(logical_paths), "member_count": len(names)}


def check_limits(entries, manifest_bytes, quota):
    errors = []
    total = sum(e["bytes"] for e in entries) + manifest_bytes
    if len(entries) + 1 > 100:
        errors.append("More than 100 upload files. Increase the ZIP target or reconsider record organization.")
    if any(e["bytes"] > quota for e in entries):
        errors.append("An individual ZIP exceeds the configured record quota.")
    if total > quota:
        errors.append("Compressed upload exceeds the configured total-record quota. Splitting into more ZIPs will not fix it. Request/allocate additional Zenodo quota (--record-quota-gb) or use multiple linked records.")
    return total, errors


def package(sources, output, target_bytes=10_000_000_000, *, base=Path("."),
            record_quota=DEFAULT_QUOTA, release_version="1.0.0"):
    if target_bytes <= 0 or not 0 < record_quota <= 200_000_000_000:
        raise ValueError("Target must be positive; approved record quota must be between 1 byte and 200 GB")
    samples, report, roots = inventory(sources, base)
    output = Path(output).resolve()
    if any(output == r or r in output.parents or output in r.parents for r in roots):
        raise ValueError("Output must be separate from source trees")
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("Output directory must be new or empty")
    examples = select_examples(samples, report)
    entries, chunk, size = [], [], 0

    def flush():
        if chunk:
            entries.append(write_archive(output, f"zf-cell-counter-data-{len(entries)+1:03d}.zip", "data", chunk))

    for sample in samples:
        weight = sum(p.stat().st_size for p in sample["files"])
        if chunk and size + weight > target_bytes:
            flush()
            chunk, size = [], 0
        if weight > target_bytes:
            report["oversized_triplets"].append({"image": str(sample["files"][0]), "bytes": weight})
        chunk.append(sample)
        size += weight
    flush()
    entries.append(write_archive(output, "zf-cell-counter-examples.zip", "examples", examples))
    provenance = [{"group": s["group"], "split": s["split"], "relative_source_filename": s["relative"],
                   "sha256": sha256(s["files"][0])} for s in examples]
    manifest = {"schema_version": 1, "doi": DATASET_DOI, "release_version": release_version,
                "archives": entries, "examples": provenance}
    manifest_path = output / MANIFEST_FILENAME
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    total, errors = check_limits(entries, manifest_path.stat().st_size, record_quota)
    report.update(archives=entries, zip_count=len(entries), upload_file_count=len(entries)+1,
                  total_compressed_zip_bytes=sum(e["bytes"] for e in entries),
                  total_upload_bytes=total, complete_triplets=len(samples),
                  skipped_incomplete_triplets=len(report["incomplete"]), examples=provenance,
                  fits_default_quota=total <= DEFAULT_QUOTA, record_quota_bytes=record_quota,
                  fits_configured_quota=total <= record_quota, within_file_limit=len(entries)+1 <= 100,
                  errors=errors, ready=not errors)
    (output / "packaging-report.json").write_text(json.dumps(report, indent=2) + "\n")
    for entry in entries:
        print(f"{entry['filename']}: {entry['bytes']:,} compressed bytes")
    print(f"{len(entries)} ZIPs; {total:,} total upload bytes; {len(samples)} complete triplets; "
          f"{len(report['incomplete'])} incomplete skipped. Default quota fits: {report['fits_default_quota']}; "
          f"100-file limit fits: {report['within_file_limit']}")
    print("Selected examples: " + json.dumps(provenance))
    if errors:
        raise ValueError(" ".join(errors) + f" Inspect {output / 'packaging-report.json'}")
    print("Upload checklist: inspect packaging-report.json locally (normally do NOT upload it).\n"
          "Upload exactly these files:\n" + "\n".join(e["filename"] for e in entries) + "\n" + MANIFEST_FILENAME)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, default=Path("dataset_sources.json"))
    parser.add_argument("--output", type=Path, default=Path("zenodo-upload"))
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--zip-target-gb", type=float, default=10)
    target.add_argument("--zip-target-bytes", type=int)
    parser.add_argument("--record-quota-gb", type=float, default=50, help="Approved quota in decimal GB")
    parser.add_argument("--release-version", default="1.0.0")
    args = parser.parse_args(argv)
    try:
        package(json.loads(args.sources.read_text()), args.output,
                args.zip_target_bytes if args.zip_target_bytes is not None else int(args.zip_target_gb * 1_000_000_000),
                base=args.sources.resolve().parent, record_quota=int(args.record_quota_gb * 1_000_000_000),
                release_version=args.release_version)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Packaging failed: {error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
