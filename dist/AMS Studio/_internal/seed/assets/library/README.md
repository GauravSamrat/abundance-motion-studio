# AMS Asset Library (`ams.asset/1`)

Filesystem-first, no database. One folder per asset: `assets/library/<id>/`.

```
<id>/
  asset.json      schema, id, type, version, tags, asset_class, provenance, licence, files
  identity.json   fixed traits, palette, proportions, invariants (ams.identity/1)
  rig.json        parts, pivots, offsets, z-order, slots, expressions (ams.rig/1)
  poses.json      named pose presets (ams.poses/1)
  layers/         PNG payloads referenced by rig.json
  renders/        QA previews (not part of asset_hash)
```

## Rules

- `id`: lowercase slug (`chr_sample_01`); must match the folder name.
- `type`: `character | product | ingredient | environment | look | scene`.
- `provenance.origin`: `procedural | ai_generated | licensed | captured | derived`.
  `ai_generated` requires `model` + `prompt`; `licensed`/`captured` require `source`.
- `licence`: `name` (non-empty) and `commercial_use` (boolean) are mandatory.
- `asset_hash(asset_dir)` hashes `asset.json` plus identity, rig, poses and layers.

## Code

- `src/library.py` — `validate_manifest`, `validate_asset`, `load_asset`, `list_assets`,
  `write_asset`, `asset_hash`, `AssetError`. Standard library only.
- `src/rig2d.py` — cutout renderer: `render(character_dir, pose, expression, transform,
  canvas_size, background)` and `pose_sheet(...)`. Pillow only.
- `scripts/make_sample_character.py` — rebuilds `chr_sample_01` deterministically.
