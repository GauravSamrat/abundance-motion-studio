"""Generate campaign photos through OpenRouter and register them in the AMS library.

Usage (from the repo root, with the project venv python):
    python scripts/make_salon_images.py --dry-run
    $env:OPENROUTER_API_KEY = "sk-or-..."; python scripts/make_salon_images.py
    python scripts/make_salon_images.py --only salon_hero_portrait --force
    python scripts/make_salon_images.py --register-only --source-dir assets/ad_scene --tool "opencode/muse-image-2.0"
    python scripts/make_salon_images.py --list-models

Generated files land in ``--out`` (default ``assets/ad_scene``) as
``<shot id>.<ext>`` plus a ``<shot id>.json`` provenance sidecar, and each shot
is registered as a photo asset under ``--library`` (default
``assets/library/<asset_id>/``) with ``asset.json`` + ``photo.<ext>``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import imagegen  # noqa: E402
import library  # noqa: E402

DEFAULT_BRIEF = ROOT / "assets" / "ad_scene" / "salon_edit_brief.json"
DEFAULT_OUT = ROOT / "assets" / "ad_scene"
DEFAULT_LIBRARY = ROOT / "assets" / "library"


def load_brief(path):
    """Read and sanity-check an ``ams.image_brief/1`` file."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise imagegen.ImageGenError(f"brief not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise imagegen.ImageGenError(f"brief is not valid JSON: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("shots"), list) or not data["shots"]:
        raise imagegen.ImageGenError("brief must contain a non-empty shots list")
    seen = set()
    for shot in data["shots"]:
        if not isinstance(shot, dict):
            raise imagegen.ImageGenError("every shot must be an object")
        shot_id = shot.get("id")
        if not isinstance(shot_id, str) or not shot_id.strip():
            raise imagegen.ImageGenError("every shot needs a string id")
        if shot_id in seen:
            raise imagegen.ImageGenError(f"duplicate shot id: {shot_id}")
        seen.add(shot_id)
        if not isinstance(shot.get("prompt"), str) or not shot["prompt"].strip():
            raise imagegen.ImageGenError(f"shot {shot_id} needs a prompt")
    return data


def resolve_shot(brief, shot):
    """Merge brief defaults + brief model/licence into a shot."""
    merged = dict(brief.get("defaults") or {})
    merged.update(shot)
    if brief.get("model") and not shot.get("model"):
        merged["model"] = brief["model"]
    if brief.get("licence") and not shot.get("licence"):
        merged["licence"] = brief["licence"]
    return merged


def _atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False,
                                     prefix="." + path.name + ".", suffix=".tmp") as handle:
        handle.write(data)
        temp = Path(handle.name)
    temp.replace(path)


def _output_extension(shot):
    fmt = str(shot.get("output_format") or "png").lower()
    return ".jpg" if fmt in ("jpeg", "jpg") else "." + fmt


def _read_key(args):
    if args.key_file:
        try:
            return Path(args.key_file).read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise imagegen.ImageGenError(f"cannot read key file: {exc}") from exc
    return imagegen.api_key(args.key)


def _register(shot, asset_id, library_root, raw, *, ext, model, provider,
              generation_id, usage, created_at, force):
    asset_dir = Path(library_root) / asset_id
    if asset_dir.exists():
        if not force:
            print(f"[skip] {asset_id}: library asset already exists")
            return False
        shutil.rmtree(asset_dir)
    manifest = imagegen.photo_manifest(
        shot, asset_id=asset_id, image_rel="photo" + ext, model=model,
        provider=provider, generation_id=generation_id, usage=usage,
        created_at=created_at, sha256=hashlib.sha256(raw).hexdigest())
    imagegen.write_photo_asset(library_root, manifest, raw)
    return True


def process_shot(shot, args, out_dir, lib_dir):
    """Generate (or register) one shot; returns 'ok', 'skip' or raises."""
    shot_id = shot["id"]
    asset_id = shot.get("asset_id") or shot_id
    asset_dir = lib_dir / asset_id

    if args.register_only:
        source_dir = Path(args.source_dir) if args.source_dir else out_dir
        source = imagegen.find_photo_file(source_dir, shot_id)
        if source is None:
            print(f"[skip] {shot_id}: no source file in {source_dir}")
            return "skip"
        if asset_dir.exists() and not args.force:
            print(f"[skip] {asset_id}: library asset already exists")
            return "skip"
        raw = source.read_bytes()
        ext = source.suffix.lower()
        if ext == ".jpeg":
            ext = ".jpg"
        tool = args.tool or shot.get("model") or imagegen.DEFAULT_MODEL
        _register(shot, asset_id, lib_dir, raw, ext=ext, model=tool,
                  provider=args.tool or "local", generation_id="", usage={},
                  created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                  force=args.force)
        print(f"[ok] {shot_id}: registered {asset_id} from {source.name}")
        return "ok"

    ext = _output_extension(shot)
    out_path = out_dir / (shot_id + ext)
    if out_path.exists() and asset_dir.exists() and not args.force:
        print(f"[skip] {shot_id}: already generated ({out_path.name})")
        return "skip"

    key = _read_key(args)
    result = imagegen.generate_image(shot=shot, model=args.model or shot.get("model"),
                                     key=key, timeout=args.timeout,
                                     base_url=args.api_base)
    raw = result["bytes"]
    ext = imagegen.extension_for(result.get("media_type") or "image/png",
                                 shot.get("output_format") or "png")
    out_path = out_dir / (shot_id + ext)
    out_dir.mkdir(parents=True, exist_ok=True)
    _atomic_write(out_path, raw)
    created_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    sidecar = {
        "schema": "ams.image_provenance/1",
        "shot": shot_id,
        "asset_id": asset_id,
        "campaign": shot.get("campaign") or "",
        "prompt": shot["prompt"],
        "model": result["payload"]["model"],
        "request": result["payload"],
        "media_type": result.get("media_type") or "",
        "generation_id": result.get("generation_id") or "",
        "provider": result.get("provider") or "openrouter",
        "usage": result.get("usage") or {},
        "sha256": result["sha256"],
        "bytes": len(raw),
        "size": imagegen.image_size(raw),
        "created_at": created_at,
    }
    _atomic_write(out_dir / (shot_id + ".json"),
                  (json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"[ok] {shot_id}: saved {out_path.name} ({len(raw)} bytes, sha256 {result['sha256'][:12]}...)")
    if args.no_register:
        print(f"[skip] {asset_id}: library registration disabled (--no-register)")
        return "ok"
    _register(shot, asset_id, lib_dir, raw, ext=ext,
              model=result["payload"]["model"],
              provider=result.get("provider") or "openrouter",
              generation_id=result.get("generation_id") or "",
              usage=result.get("usage") or {}, created_at=created_at, force=args.force)
    print(f"[ok] {asset_id}: registered in {Path(lib_dir).name}/")
    return "ok"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--brief", default=str(DEFAULT_BRIEF))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--library", default=str(DEFAULT_LIBRARY))
    parser.add_argument("--model", default=None, help="override the brief model")
    parser.add_argument("--only", default="", help="comma separated shot ids")
    parser.add_argument("--force", action="store_true", help="regenerate / re-register")
    parser.add_argument("--dry-run", action="store_true", help="print planned requests, no network")
    parser.add_argument("--no-register", action="store_true", help="save photos but skip library assets")
    parser.add_argument("--register-only", action="store_true",
                        help="register existing files from --source-dir without calling OpenRouter")
    parser.add_argument("--source-dir", default=None, help="folder with <shot id>.<png|jpg|webp> files")
    parser.add_argument("--tool", default=None, help="model/tool label recorded with --register-only")
    parser.add_argument("--list-models", action="store_true", help="list OpenRouter image model ids and exit")
    parser.add_argument("--key", default=None, help="API key (default: OPENROUTER_API_KEY env var)")
    parser.add_argument("--key-file", default=None, help="read the API key from a file")
    parser.add_argument("--api-base", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--timeout", type=float, default=imagegen.DEFAULT_TIMEOUT)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        if args.list_models:
            for model_id in imagegen.list_image_models(key=_read_key(args), timeout=args.timeout,
                                                       base_url=args.api_base):
                print(model_id)
            return 0
        brief = load_brief(args.brief)
        shots = [resolve_shot(brief, shot) for shot in brief["shots"]]
        if args.only:
            wanted = [part.strip() for part in args.only.split(",") if part.strip()]
            known = {shot["id"] for shot in shots}
            unknown = [part for part in wanted if part not in known]
            if unknown:
                raise imagegen.ImageGenError("unknown shot id(s): " + ", ".join(unknown))
            shots = [shot for shot in shots if shot["id"] in wanted]
        if args.dry_run:
            out_dir = Path(args.out)
            print(f"brief: {brief.get('campaign') or Path(args.brief).stem} — {len(shots)} shot(s), no network calls")
            for shot in shots:
                payload = imagegen.build_payload(shot)
                target = out_dir / (shot["id"] + _output_extension(shot))
                asset_id = shot.get("asset_id") or shot["id"]
                print(f"[dry-run] {shot['id']}: model={payload['model']} "
                      f"aspect={payload.get('aspect_ratio', '-')} "
                      f"resolution={payload.get('resolution', '-')} -> {target.name} "
                      f"(asset {asset_id})")
                prompt = payload["prompt"]
                print("          prompt: " + (prompt[:120] + "..." if len(prompt) > 120 else prompt))
            return 0
        out_dir = Path(args.out)
        lib_dir = Path(args.library)
        failed = 0
        for shot in shots:
            shot = dict(shot)
            shot.setdefault("campaign", brief.get("campaign") or "")
            try:
                process_shot(shot, args, out_dir, lib_dir)
            except (imagegen.ImageGenError, library.AssetError, OSError) as exc:
                failed += 1
                print(f"[fail] {shot['id']}: {exc}", file=sys.stderr)
        return 1 if failed else 0
    except (imagegen.ImageGenError, library.AssetError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
