# Pretrained model repository contract

Normal users do not create a `models/` directory in the source checkout. The
paths below are paths inside the Hugging Face repository, and
`huggingface_hub` downloads them to its standard per-device cache. This cache is
external to the installed package and is reused automatically.

## Selection, cache, and explicit revisions

The actual default model repository is **`x-vesco/zf_cell_counter`**. Owner and
repository overrides are `ZF_CHT_HF_OWNER` and `ZF_CHT_HF_REPO`. The default
revision is the commit recorded in `config/model_setup.py`:
`7342210a59633f2942931a05416d2b1f4f2272c1`.
Override it explicitly before running either inference or pretrained fine-tuning:

```bash
export ZF_CHT_HF_REVISION=7342210a59633f2942931a05416d2b1f4f2272c1
run_count --img_dir /path/to/images --img_type keyence --inf_dir ./results
```

All pretrained metadata and checkpoints use `hf_hub_download` and the same
selected revision. A JSON's resolved snapshot revision is retained when fetching
its checkpoint, including legacy absolute checkpoint paths resolved by basename
within that JSON's repository directory. No local pretrained-model mirror or
project-specific model directory is consulted. Relative Hub filenames cannot
be shadowed by files in the current directory.

The standard cache is normally `~/.cache/huggingface/hub`; use Hugging Face's
`HF_HOME` or `HF_HUB_CACHE` to relocate it. This relocates the standard cache,
not the model repository's layout. `HF_HUB_OFFLINE=1` reuses already cached
files; every required metadata/checkpoint file must have been fetched first.

`--img_type` chooses `keyence`, `chem_screen`, or `combined`. Component overrides
`--cht_img_type` / `--hspc_img_type` can choose supported pretrained families.
`combined` routes CHT using the Keyence and chem-screen metadata and uses its
own HSPC model. There is no separate uw_images pretrained family.
`self_trained` selects explicit local bundle/metadata paths, with local
checkpoints preserved by the training workflow. `--model_dir` remains a local
training option and is unrelated to pretrained cache management. The current
trainer creates that directory but writes checkpoints/JSON under `--inf_dir`;
see [training outputs](workflows.md#fine-tune-on-newly-annotated-images).

## Hugging Face layout

```text
models/
├── keyence/
│   ├── geometry.json
│   ├── cht/
│   │   ├── best_Unet_tail_pick_red_original_04062026.json
│   │   └── <checkpoint named by that JSON>_ckpt.pth
│   └── hspc/
│       ├── best_Unet_hspc_pick_red_original_04102026.json
│       └── <checkpoint named by that JSON>_ckpt.pth
├── chem_screen/
│   ├── geometry.json
│   ├── cht/
│   │   ├── best_Unet_tail_pick_red_original_rotation_04072026.json
│   │   └── <small checkpoint>_ckpt.pth
│   ├── cht_large/
│   │   ├── best_Unet_tail_pick_red_original_rotation_04072026.json
│   │   └── <large checkpoint>_ckpt.pth
│   └── hspc/
│       ├── best_Unet_hspc_pick_red_normalize_original_04142026.json
│       └── <checkpoint named by that JSON>_ckpt.pth
└── combined/
    ├── geometry.json
    └── hspc/
        ├── best_Unet_hspc_pick_red_normalize_original_04152026.json
        └── <checkpoint named by that JSON>_ckpt.pth
```

Directories distinguish artifacts whose historical JSON basenames collide.
Do not flatten this layout.

## JSON requirements

Each model JSON must accurately identify:

- `best_model_path` (preferred) or `model_path`, naming its corresponding
  checkpoint;
- `architecture` (defaults to `Unet` only for legacy metadata);
- `aug_type`;
- `rgb_to_grey`;
- `train_dim`;
- `best_threshold` or `cellprob_threshold`;
- HSPC `med_cell_area`, `ninety_five_perc_area`, and `patch_height` where used.

A checkpoint filename alone is supported when the checkpoint is beside the
JSON. A repository-relative path is also supported. Avoid publishing workstation
paths in new metadata even though the loader has a legacy basename fallback.

`geometry.json` supplies `cht_final_dim`, `cutoff`, and `patch_height` values
used to route and patch images. Values must be copied from the corresponding
training configuration, not reconstructed from documentation.
