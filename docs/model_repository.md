# Pretrained model repository contract

Pretrained artifacts live in the Hugging Face model repository
`x-vesco/zf_cell_counter`. Upload them before release-candidate testing; this
package intentionally does not bundle checkpoints in its wheel or source
distribution.

Normal users do not create a `models/` directory in the source checkout. The
paths below are paths inside the Hugging Face repository, and
`huggingface_hub` downloads them to its standard per-device cache. This cache is
external to the installed package and is reused automatically.

## Required layout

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

## Release procedure

1. Upload the JSON, geometry, and `_ckpt.pth` files to a private staging branch
   or draft repository using the layout above.
2. Run clean CPU and, where supported, CUDA inference against a representative
   example.
3. Check that every state dictionary strictly matches the architecture and
   preprocessing recorded in its JSON.
4. Add a model card with provenance, training/validation populations, intended
   use, limitations, code/model licenses, and example commands.
5. Make the repository public and record the tested commit SHA.
6. Set that SHA as `ZF_CHT_HF_REVISION` in release verification and document it
   with the software release. A tag is useful for people; the commit SHA is the
   immutable identity.

Never upload patient/private data, training logs containing private paths, API
tokens, optimizer states not needed for inference, or unrelated experiment
outputs.

## Optional local lab mirror

Labs may keep the same relative tree on an untracked local or shared filesystem
and set `ZF_CHT_MODEL_ROOT` to its root. Resolution order is: an explicit
existing path, the optional local mirror, then Hugging Face Hub. A checkout-local
`local_models/` directory is ignored by Git, but an absolute shared path is
preferable for multi-user systems. The mirror is an optimization/fallback; the
public Hugging Face revision remains the reproducible model identity.
