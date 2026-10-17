# Pretrained model repository contract

Normal users do not create a `models/` directory in the source checkout. The
paths below are paths inside the Hugging Face repository, and
`huggingface_hub` downloads them to its standard per-device cache. This cache is
external to the installed package and is reused automatically.

## Huggingface layout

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
