"""AMS adapter for the deterministic Atom scientific scene."""
from __future__ import annotations

from typing import Any

try:
    from . import atom_renderer, atom_vertical
except ModuleNotFoundError as exc:
    if exc.name == "numpy":
        raise RuntimeError(
            "The atom_visual scene requires NumPy. Run AMS from a Python "
            "environment that has the project requirements installed."
        ) from exc
    raise

_SCENE_KEYS = frozenset(atom_renderer.SCENE_DEFAULTS)
_BRAND_KEYS = frozenset(atom_renderer.BRAND_DEFAULTS)

_DRAFT_CLOUD_POINTS = 2200
_DRAFT_DUST_PARTICLES = 50


def _atom_brand(ctx: dict[str, Any], scene: dict[str, Any]) -> dict[str, Any]:
    brand = ctx["brand"]
    atom_brand = {
        "background": brand["background"],
        "text": brand["foreground"],
        "gold": brand["accent"],
        "blue": "#55B9F5",
        "proton": "#E0725A",
        "neutron": "#A3ABB4",
        "font_regular": None,
        "font_bold": None,
    }
    overrides = scene.get("brand")
    if isinstance(overrides, dict):
        atom_brand.update({k: v for k, v in overrides.items() if k in _BRAND_KEYS})
    return atom_brand


def _atom_scene(scene: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    data = {k: scene[k] for k in _SCENE_KEYS if k in scene}
    if ctx.get("draft") or ctx.get("preview"):
        cloud = int(data.get("cloud_points", atom_renderer.SCENE_DEFAULTS["cloud_points"]))
        dust = int(data.get("dust_particles", atom_renderer.SCENE_DEFAULTS["dust_particles"]))
        data["cloud_points"] = min(cloud, _DRAFT_CLOUD_POINTS)
        data["dust_particles"] = min(dust, _DRAFT_DUST_PARTICLES)
    return data


def render(scene: dict[str, Any], t: float, ctx: dict[str, Any]):
    """Render one Atom frame through the AMS template contract."""
    renderer = (
        atom_vertical.render_frame
        if ctx["height"] > ctx["width"]
        else atom_renderer.render_frame
    )
    return renderer(
        t,
        ctx["width"],
        ctx["height"],
        _atom_scene(scene, ctx),
        _atom_brand(ctx, scene),
    )
