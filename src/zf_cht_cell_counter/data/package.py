"""Read-only source inventory and independent dataset ZIP creation."""

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

from .config import DATASET_DOI, DATASETS, SPLITS, MANIFEST_FILENAME
from ..utils.input_rules import MODEL_INPUT_EXTS, is_blocked_model_input_name


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def inventory(sources, base=Path(".")):
    """Sources explicitly assign leaf folders to existing splits; never infer splits."""
    report = {
        "errors": [],
        "missing_annotations": [],
        "orphan_annotations": [],
        "invalid_annotations": [],
        "excluded": [],
        "ignored": [],
        "short_examples": [],
        "counts": {},
        "source_folders": [],
        "todos": [
            "Confirm any lab-specific original-image exclusions beyond the shared filename rules.",
            "Confirm source mappings, especially uw_images and chem_screen_large_files, against the server.",
        ],
    }
    samples = {d: {s: [] for s in SPLITS} for d in DATASETS}
    expected = set(DATASETS) | {"chem_screen_large_files"}
    if not isinstance(sources, dict) or set(sources) != expected:
        report["errors"].append(
            "Source map must have exactly: " + ", ".join(sorted(expected))
        )
        return samples, report
    seen_folders = set()
    for group, mapping in sources.items():
        dataset = "chem_screen" if group == "chem_screen_large_files" else group
        if not isinstance(mapping, dict) or set(mapping) != set(SPLITS):
            report["errors"].append(
                f"{group}: explicitly list train, test, validation (use [] for absent splits)"
            )
            continue
        for split, folders in mapping.items():
            if not isinstance(folders, list) or any(
                not isinstance(x, str) or not x for x in folders
            ):
                report["errors"].append(
                    f"{group}/{split}: expected a list of folder paths"
                )
                continue
            for folder in folders:
                root = (base / Path(folder).expanduser()).resolve()
                report["source_folders"].append(
                    {"group": group, "dataset": dataset, "split": split, "path": str(root)}
                )
                if root in seen_folders:
                    report["errors"].append(f"Folder assigned more than once: {root}")
                    continue
                seen_folders.add(root)
                if not root.is_dir():
                    report["errors"].append(f"Missing source folder: {root}")
                    continue
                files = sorted(root.iterdir(), key=lambda p: p.name)
                images = {}
                sidecars = set()
                for p in files:
                    if "\\" in p.name or ":" in p.name:
                        report["errors"].append(f"Nonportable archive filename: {p}")
                        continue
                    if p.is_symlink():
                        report["errors"].append(
                            f"Symlink source requires explicit real-file mapping: {p}"
                        )
                        continue
                    if not p.is_file():
                        report["ignored"].append(str(p))
                        if p.is_dir():
                            report["errors"].append(
                                f"Unmapped subdirectory: {p}; map leaf split folders explicitly"
                            )
                        continue
                    if p.suffix.lower() == ".json" or p.name.lower().endswith(
                        "_seg.npy"
                    ):
                        sidecars.add(p)
                    if p.suffix.lower() in MODEL_INPUT_EXTS:
                        if is_blocked_model_input_name(p.name):
                            report["excluded"].append(str(p))
                        else:
                            images.setdefault(p.stem.casefold(), []).append(p)
                    elif p not in sidecars:
                        report["ignored"].append(str(p))
                sidecars_by_name = {}
                for sidecar in sorted(sidecars):
                    sidecars_by_name.setdefault(sidecar.name.casefold(), []).append(
                        sidecar
                    )
                paired = set()
                for candidates in images.values():
                    if len(candidates) != 1:
                        report["errors"].append(
                            "Ambiguous image basename: "
                            + ", ".join(map(str, candidates))
                        )
                        continue
                    image = candidates[0]
                    matches = []
                    missing = []
                    for suffix in (".json", "_seg.npy"):
                        name = image.stem + suffix
                        possible = sidecars_by_name.get(name.casefold(), [])
                        if len(possible) > 1 or (possible and possible[0].name != name):
                            report["errors"].append(
                                f"Ambiguous/case-mismatched annotation for {image}: {possible}"
                            )
                        elif possible:
                            annotation = possible[0]
                            if suffix == ".json":
                                try:
                                    data = json.loads(annotation.read_text())
                                    shapes = (
                                        data.get("shapes", [])
                                        if isinstance(data, dict)
                                        else []
                                    )
                                    points = (
                                        shapes[0].get("points")
                                        if isinstance(shapes, list)
                                        and shapes
                                        and isinstance(shapes[0], dict)
                                        else None
                                    )
                                    if (
                                        not isinstance(points, list)
                                        or not points
                                        or any(
                                            not isinstance(p, list) or len(p) != 2
                                            for p in points
                                        )
                                    ):
                                        raise ValueError(
                                            "expected LabelMe shapes[0].points (coordinate pairs)"
                                        )
                                except (
                                    ValueError,
                                    OSError,
                                    IndexError,
                                    AttributeError,
                                ) as e:
                                    report["invalid_annotations"].append(
                                        {"path": str(annotation), "reason": str(e)}
                                    )
                                    missing.append(name)
                                    continue
                            matches.append(annotation)
                            paired.add(annotation)
                        else:
                            missing.append(name)
                    if missing:
                        report["missing_annotations"].append(
                            {"image": str(image), "missing": missing}
                        )
                    samples[dataset][split].append(
                        {
                            "image": image,
                            "files": [image] + matches,
                            "complete": len(matches) == 2,
                        }
                    )
                report["orphan_annotations"].extend(
                    str(p) for p in sorted(sidecars - paired)
                )
    # Flattening source folders must never overwrite or silently choose a source.
    for dataset in DATASETS:
        total = 0
        for split in SPLITS:
            group = samples[dataset][split]
            names = {}
            stems = {}
            for sample in group:
                stem = sample["image"].stem.casefold()
                if stem in stems:
                    report["errors"].append(
                        f"Conflicting sample in {dataset}/{split}: {stems[stem]} and {sample['image']}"
                    )
                stems[stem] = sample["image"]
                for p in sample["files"]:
                    key = p.name.casefold()
                    if key in names:
                        report["errors"].append(
                            f"Conflicting destination {dataset}/{split}/{p.name}: {names[key]} and {p}"
                        )
                    names[key] = p
            complete = sum(x["complete"] for x in group)
            report["counts"][f"{dataset}/{split}"] = {
                "images": len(group),
                "complete": complete,
            }
            if complete < 2:
                report["short_examples"].append(
                    f"{dataset}/{split}: {complete}/2 complete examples available"
                )
            total += len(group)
        if not total:
            report["errors"].append(
                f"{dataset}: no eligible source images; inspect server layout before packaging"
            )
    return samples, report


def example_samples(samples, dataset, split):
    return sorted(
        (s for s in samples if s["complete"]),
        key=lambda s: hashlib.sha256(
            f"{dataset}/{split}/{s['image'].name}".encode()
        ).hexdigest(),
    )[:2]


def write_archive(output, filename, kind, dataset, split_samples):
    members = []
    path = output / filename
    prefix = "images" if kind == "full" else "examples"
    # Exclusive creation also protects archives left by earlier runs.
    with zipfile.ZipFile(
        path, "x", compression=zipfile.ZIP_DEFLATED, allowZip64=True
    ) as archive:
        for split, samples in split_samples.items():
            for sample in samples:
                for source in sample["files"]:
                    name = f"{prefix}/{dataset}/{split}/{source.name}"
                    size = source.stat().st_size
                    digest = sha256(source)
                    archive.write(source, name)
                    if source.stat().st_size != size or sha256(source) != digest:
                        raise ValueError(
                            f"Source changed during packaging: {source}; discard this release directory"
                        )
                    members.append({"path": name, "bytes": size, "sha256": digest})
    return {
        "filename": filename,
        "classification": kind,
        "dataset": dataset,
        "splits": list(split_samples),
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
        "extraction_root": prefix,
        "members": members,
    }


def package(
    sources, output, target_bytes=2 * 1024**3, *, base=Path("."), report_only=False
):
    if target_bytes <= 0:
        raise ValueError("Archive size target must be positive")
    samples, report = inventory(sources, base)
    output = Path(output).resolve()
    # Never put generated files into a selected source folder.
    roots = [
        ((base / Path(p).expanduser()).resolve())
        for m in (sources.values() if isinstance(sources, dict) else [])
        if isinstance(m, dict)
        for folders in m.values()
        if isinstance(folders, list)
        for p in folders
        if isinstance(p, str)
    ]
    if any(output == r or r in output.parents or output in r.parents for r in roots):
        raise ValueError(
            "Output and source directories must be separate, non-overlapping trees"
        )
    output.mkdir(parents=True, exist_ok=True)
    report_path = output / "packaging-report.json"
    if report_path.exists() or any(output.iterdir()):
        raise ValueError(
            "Use a new empty output directory; existing release files are never overwritten"
        )
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    if report["errors"]:
        raise ValueError(
            f"Packaging blocked: {len(report['errors'])} errors; inspect {report_path}"
        )
    if report_only:
        return report
    entries = []
    for dataset in DATASETS:
        for split in SPLITS:
            chunks, chunk, size = [], [], 0
            for sample in sorted(
                samples[dataset][split], key=lambda s: s["image"].name
            ):
                # Uncompressed bytes plus ZIP header allowance: a soft size target.
                weight = sum(
                    p.stat().st_size + 512 + len(p.name.encode()) * 2
                    for p in sample["files"]
                )
                if chunk and size + weight > target_bytes:
                    chunks.append(chunk)
                    chunk, size = [], 0
                chunk.append(sample)
                size += weight
            if chunk:
                chunks.append(chunk)
            for index, chunk in enumerate(chunks, 1):
                entries.append(
                    write_archive(
                        output,
                        f"{dataset}-{split}-{index:03d}.zip",
                        "full",
                        dataset,
                        {split: chunk},
                    )
                )
        examples = {
            s: example_samples(samples[dataset][s], dataset, s)
            for s in SPLITS
            if samples[dataset][s]
        }
        entries.append(
            write_archive(
                output, f"{dataset}-examples.zip", "example", dataset, examples
            )
        )
    manifest = {"schema_version": 1, "doi": DATASET_DOI, "archives": entries}
    (output / MANIFEST_FILENAME).write_text(json.dumps(manifest, indent=2) + "\n")
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--sources",
        type=Path,
        required=True,
        help="JSON map of existing split folders; relative paths resolve beside this file",
    )
    p.add_argument(
        "--output",
        type=Path,
        required=True,
        help="New empty release directory, separate from sources",
    )
    p.add_argument(
        "--target-mib",
        type=float,
        default=2048,
        help="Soft uncompressed full-ZIP target in MiB; samples stay together",
    )
    p.add_argument(
        "--report-only",
        action="store_true",
        help="Inventory only; writes report into a new output directory",
    )
    args = p.parse_args(argv)
    try:
        report = package(
            json.loads(args.sources.read_text()),
            args.output,
            int(args.target_mib * 1024**2),
            base=args.sources.resolve().parent,
            report_only=args.report_only,
        )
    except (ValueError, OSError, zipfile.BadZipFile) as e:
        p.exit(1, f"{e}\n")
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k not in ("excluded", "ignored", "orphan_annotations")
            },
            indent=2,
        )
    )
    print(f"Inspect {args.output}/packaging-report.json before upload.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
