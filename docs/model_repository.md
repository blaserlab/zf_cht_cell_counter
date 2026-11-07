# Pretrained model repository contract

Normal users do not create a `models/` directory in the source checkout. The
paths below are paths inside the Hugging Face repository, and
`huggingface_hub` downloads them to its standard per-device cache. This cache is
external to the installed package and is reused automatically.

## Selection, cache, and explicit revisions

The actual default model repository is **`xvesco/zf_cht_cell_counter`**. Owner and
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
within that JSON's repository directory. On a Hub or network error, the loader consults the private fallback mapping
described below. Relative Hub filenames cannot be shadowed by working-directory
files while Hub downloads succeed.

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
│       ├── best_Unet_tail_pick_red_original_04062026.json
│       └── <checkpoint named by that JSON>_ckpt.pth
├── chem_screen/
│   ├── geom_config.json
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
    ├── geom_config.json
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

## Private local fallbacks

Create `src/zf_cht_cell_counter/config/local_paths.py` on each machine that needs
fallbacks (beside the installed `model_setup.py` if running an installed copy).
This file is ignored by Git and is not distributed to other machines. It defines
`LOCAL_FILES`, mapping exact Hub filenames to existing local files:

```python
LOCAL_FILES = {
    "models/keyence/geometry.json": "/your/local/geometry.json",
    # Add model JSON and checkpoint entries using their exact Hub paths.
}
```

All machine-specific model paths belong in this script. Model assets under
`models/` and `local_models/`, and `.pth`/`.pt` files, are ignored too. Git ignore
rules do not remove previously tracked files or erase history; check with
`git ls-files '*.pth' '*.pt' 'models/*'` and `git check-ignore -v
src/zf_cht_cell_counter/config/local_paths.py`.

The Hub and its normal cache are tried first for every pretrained file. A
fallback prints the original failure and selected local path to stderr. Missing mappings preserve
the original Hub error. Map checkpoints as well as metadata: a local JSON alone
is insufficient. Keep the local files from the same release as the pinned Hub
revision. Self-trained explicit local inputs continue to load directly.

## Diagnosing repository and file errors

This is a public **model** repository at
<https://huggingface.co/xvesco/zf_cht_cell_counter/tree/main>.
Use the model API (not the dataset API) and inspect filenames at the pinned
revision, not just the current main branch:

```python
from huggingface_hub import HfApi, hf_hub_download
repo = "xvesco/zf_cht_cell_counter"
revision = "7342210a59633f2942931a05416d2b1f4f2272c1"
print(HfApi().list_repo_files(repo, revision=revision, token=False))
print(hf_hub_download(repo, "models/keyence/geometry.json",
                      revision=revision, token=False))
```

A missing repo can mean the owner/name or repo type is wrong; a missing entry
means the exact case-sensitive filename is absent; a missing revision means the
selected commit is unavailable. Check `ZF_CHT_HF_OWNER`, `ZF_CHT_HF_REPO`, and
`ZF_CHT_HF_REVISION` in the process environment, since they override defaults.
For a public repo, `token=False` tests access without a cached login. Capture the
full exception and failing URL before adding credentials or clearing caches.

The Keyence HSPC JSON currently has a historical `tail` filename, but its
`best_model_path` points to the HSPC checkpoint dated 04102026. If you rename it
on the Hub later, update the code path and pinned commit together.
