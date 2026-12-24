"""OpenRouter image generation client and photo-asset registration (stdlib only).

The OpenRouter Image API lives at ``POST /api/v1/images`` and returns either
inline base64 (``data[].b64_json``) or a short-lived signed URL
(``data[].url``); see https://openrouter.ai/docs/features/multimodal/image-generation.
This module wraps that call, downloads/normalises the bytes, and can register
the result as a photo asset in the AMS library (``files.photo``).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import library

ROOT = Path(__file__).resolve().parents[1]
API_BASE = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "bytedance-seed/seedream-4.5"
DEFAULT_TIMEOUT = 240
PHOTO_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")

_EXT_BY_MEDIA = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
}


class ImageGenError(RuntimeError):
    """Raised when image generation or photo-asset registration fails."""


def api_key(explicit=None):
    key = explicit if explicit is not None else os.environ.get("OPENROUTER_API_KEY")
    if not isinstance(key, str) or not key.strip():
        raise ImageGenError(
            "OPENROUTER_API_KEY is not set. Set it in the environment "
            "(or pass --key-file) before calling the OpenRouter Image API.")
    return key.strip()


def _base(base_url=None):
    return (base_url or API_BASE).rstrip("/")


def _request_json(url, payload=None, key=None, timeout=DEFAULT_TIMEOUT, base_url=None):
    headers = {
        "Authorization": "Bearer " + api_key(key),
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-Title": "Abundance Motion Studio",
    }
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers,
                                     method="GET" if payload is None else "POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            headers_out = response.headers
            status = response.status
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            body = json.loads(exc.read().decode("utf-8", errors="replace"))
            error = body.get("error") if isinstance(body, dict) else None
            if isinstance(error, dict):
                detail = str(error.get("message") or error.get("code") or "")
            elif error:
                detail = str(error)
        except Exception:
            detail = ""
        raise ImageGenError(
            f"OpenRouter image request failed (HTTP {exc.code})" + (f": {detail}" if detail else "")
        ) from exc
    except urllib.error.URLError as exc:
        raise ImageGenError(f"OpenRouter request failed: {exc.reason}") from exc
    except OSError as exc:
        raise ImageGenError(f"OpenRouter request failed: {exc}") from exc
    try:
        return json.loads(raw.decode("utf-8")), headers_out, status
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ImageGenError("OpenRouter returned a non-JSON response") from exc


def list_image_models(key=None, timeout=30, base_url=None):
    """Return the ids of models that can output images."""
    url = _base(base_url) + "/images/models"
    data, _, _ = _request_json(url, None, key, timeout, base_url)
    items = data.get("data") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ImageGenError("OpenRouter models response has no data list")
    return [item["id"] for item in items if isinstance(item, dict) and isinstance(item.get("id"), str)]


def build_payload(shot, model=None):
    """Build the ``POST /api/v1/images`` body for one brief shot."""
    if not isinstance(shot, dict):
        raise ImageGenError("shot must be an object")
    prompt = shot.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ImageGenError("shot.prompt is required")
    payload = {
        "model": model or shot.get("model") or DEFAULT_MODEL,
        "prompt": prompt.strip(),
        "response_format": shot.get("response_format") or "b64_json",
        "output_format": shot.get("output_format") or "png",
    }
    for key in ("aspect_ratio", "resolution", "quality", "size", "seed", "n"):
        if shot.get(key) is not None:
            payload[key] = shot[key]
    return payload


def _download(url, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": "AMS-ImageGen/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except Exception as exc:
        raise ImageGenError(f"generated image download failed: {exc}") from exc


def generate_image(prompt=None, *, shot=None, model=None, aspect_ratio=None,
                   resolution=None, quality=None, seed=None, response_format="b64_json",
                   output_format="png", timeout=DEFAULT_TIMEOUT, key=None, base_url=None):
    """Generate one image through OpenRouter and return its bytes + metadata."""
    if shot is None:
        shot = {"prompt": prompt, "aspect_ratio": aspect_ratio, "resolution": resolution,
                "quality": quality, "seed": seed, "response_format": response_format,
                "output_format": output_format}
    payload = build_payload(shot, model)
    url = _base(base_url) + "/images"
    data, headers, _ = _request_json(url, payload, key, timeout, base_url)
    items = data.get("data") if isinstance(data, dict) else None
    if not isinstance(items, list) or not items:
        raise ImageGenError("OpenRouter returned no image data")
    item = items[0]
    if not isinstance(item, dict):
        raise ImageGenError("OpenRouter image item is not an object")
    if item.get("b64_json"):
        try:
            raw = base64.b64decode(item["b64_json"])
        except Exception as exc:
            raise ImageGenError("OpenRouter returned invalid base64 image data") from exc
    elif item.get("url"):
        raw = _download(str(item["url"]), timeout)
    else:
        raise ImageGenError("OpenRouter image item has neither b64_json nor url")
    if not raw:
        raise ImageGenError("OpenRouter returned empty image bytes")
    media_type = item.get("media_type") or "image/png"
    return {
        "bytes": raw,
        "media_type": media_type,
        "generation_id": headers.get("X-Generation-Id") or "",
        "provider": headers.get("X-Provider-Name") or "",
        "usage": data.get("usage") or {},
        "payload": payload,
        "response_format": payload["response_format"],
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def extension_for(media_type="image/png", output_format="png"):
    if media_type in _EXT_BY_MEDIA:
        return _EXT_BY_MEDIA[media_type]
    fmt = (output_format or "png").lower()
    return ".jpg" if fmt in ("jpeg", "jpg") else "." + fmt


def find_photo_file(folder, stem):
    """Return ``<folder>/<stem>.<png|jpg|jpeg|webp>`` or None."""
    folder = Path(folder)
    for suffix in PHOTO_SUFFIXES:
        for candidate in (folder / (stem + suffix), folder / (stem + suffix.upper())):
            if candidate.is_file():
                return candidate
    return None


def image_size(raw):
    """Return (width, height) using Pillow when available, else None."""
    try:
        from io import BytesIO
        from PIL import Image
    except Exception:
        return None
    try:
        with Image.open(BytesIO(raw)) as image:
            return image.size
    except Exception:
        return None


def photo_manifest(shot, *, asset_id=None, image_rel="photo.png", model=None,
                   provider="openrouter", generation_id="", usage=None,
                   created_at=None, sha256=None, origin="ai_generated"):
    """Build an ``ams.asset/1`` manifest for a generated photo (files.photo)."""
    if not isinstance(shot, dict) or not isinstance(shot.get("prompt"), str) or not shot["prompt"].strip():
        raise ImageGenError("shot.prompt is required")
    asset_id = asset_id or shot.get("asset_id") or shot.get("id")
    if not isinstance(asset_id, str) or not asset_id:
        raise ImageGenError("shot needs an asset_id")
    licence = shot.get("licence") or {"name": "AI-generated concept asset", "commercial_use": True}
    provenance = {
        "origin": origin,
        "model": model or shot.get("model") or DEFAULT_MODEL,
        "prompt": shot["prompt"].strip(),
        "provider": provider or "openrouter",
        "generation_id": generation_id or "",
        "created_at": created_at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "aspect_ratio": shot.get("aspect_ratio") or "",
        "resolution": shot.get("resolution") or "",
        "sha256": sha256 or "",
    }
    if usage:
        provenance["usage"] = usage
    manifest = {
        "schema": library.SCHEMA,
        "id": asset_id,
        "type": shot.get("asset_type") or "scene",
        "version": "1.0.0",
        "name": shot.get("name") or asset_id,
        "tags": list(shot.get("tags") or []),
        "provenance": provenance,
        "licence": dict(licence),
        "files": {"photo": image_rel},
    }
    if shot.get("source"):
        provenance["source"] = shot["source"]
    return manifest


def write_photo_asset(library_root, manifest, image_bytes):
    """Atomically create ``<library_root>/<id>/`` with photo + asset.json."""
    if not isinstance(manifest, dict) or not isinstance(manifest.get("id"), str):
        raise ImageGenError("manifest.id is required")
    if not isinstance(image_bytes, (bytes, bytearray)) or not image_bytes:
        raise ImageGenError("image bytes are empty")
    root = Path(library_root)
    target = root / manifest["id"]
    if target.exists():
        raise ImageGenError(f"photo asset already exists: {target}")
    root.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=f".{manifest['id']}.", dir=root))
    try:
        rel = manifest["files"]["photo"]
        photo_path = temp / rel
        photo_path.parent.mkdir(parents=True, exist_ok=True)
        photo_path.write_bytes(bytes(image_bytes))
        temp.rename(target)
    except Exception:
        shutil.rmtree(temp, ignore_errors=True)
        raise
    try:
        library.write_asset(target, manifest)
        library.validate_asset(target)
    except Exception:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return target
