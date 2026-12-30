"""Logical asset ID -> verified repository path resolver.

Fail loudly: an unknown ID, an unresolved null path, a missing file or an
unknown variant raises AssetError. There is no fallback or silent substitute.
"""
from __future__ import annotations

from pathlib import Path

from config import INTRO_REUSE, REPO_ROOT, load_manifest, validate_asset_references


class AssetError(FileNotFoundError):
    pass


class AssetResolver:
    def __init__(self, manifest: dict | None = None, root: Path | None = None):
        self.root = Path(root or REPO_ROOT)
        self.manifest = manifest or load_manifest()
        self.by_id = {a["id"]: a for a in self.manifest["assets"]}

    def check_references(self, timeline: dict) -> None:
        validate_asset_references(timeline, self.manifest)

    def _entry(self, asset_id: str) -> dict:
        if asset_id in INTRO_REUSE:
            return {"id": asset_id, "path": None, "intro_path": INTRO_REUSE[asset_id]}
        if asset_id not in self.by_id:
            raise AssetError(
                f"Unknown asset id {asset_id!r}; add it to config/asset_manifest.json"
            )
        return self.by_id[asset_id]

    def relative(self, asset_id: str, variant: str | None = None) -> str:
        entry = self._entry(asset_id)
        if variant:
            variants = entry.get("variants") or {}
            if variant not in variants:
                raise AssetError(
                    f"Asset {asset_id!r} has no variant {variant!r} "
                    f"(available: {sorted(variants) or 'none'})"
                )
            rel = variants[variant]
        else:
            rel = entry.get("path")
        if not rel:
            raise AssetError(
                f"Asset {asset_id!r} has no resolved path in asset_manifest.json"
            )
        return rel

    def resolve(self, asset_id: str, variant: str | None = None) -> Path:
        if asset_id in INTRO_REUSE:
            path = Path(INTRO_REUSE[asset_id])
            if not path.is_file():
                raise AssetError(f"Reused Episode 01 intro plate is missing: {path}")
            return path
        rel = self.relative(asset_id, variant)
        path = self.root / rel
        if not path.is_file():
            raise AssetError(
                f"Asset {asset_id!r}{'/' + variant if variant else ''} is missing: {path}"
            )
        return path

    def alt(self, asset_id: str, variant: str) -> Path:
        """Explicitly require an alternate pose/view of an asset."""
        return self.resolve(asset_id, variant)

    def report(self, timeline: dict | None = None) -> list[dict]:
        rows = []
        for entry in self.manifest["assets"]:
            aid = entry["id"]
            p = self.resolve(aid)
            row = {
                "id": aid,
                "status": entry.get("status"),
                "path": self.relative(aid),
                "exists": p.is_file(),
                "variants": {},
            }
            for v in (entry.get("variants") or {}):
                row["variants"][v] = self.resolve(aid, v).is_file()
            rows.append(row)
        if timeline is not None:
            self.check_references(timeline)
        return rows

    def check_all(self, timeline: dict | None = None) -> list[dict]:
        rows = self.report(timeline)
        missing = [r["id"] for r in rows if not r["exists"]]
        bad_variants = [
            f"{r['id']}/{v}" for r in rows for v, ok in r["variants"].items() if not ok
        ]
        if missing or bad_variants:
            raise AssetError(
                f"Unresolved assets: missing={missing} variants={bad_variants}"
            )
        return rows
