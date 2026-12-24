"""Custom AMS scene renderers registered alongside the native templates.

Loaders are deliberately lazy so the base AMS engine remains usable without
optional renderer dependencies (for example NumPy) until the scene is used.
"""
from collections.abc import Iterator, Mapping
from importlib import import_module

_LOADERS = {
    "atom_visual": ("scenes.atom", "render"),
    "text_flow": ("scenes.text_flow", "render"),
    "ad_scene": ("scenes.ad_scene", "render"),
    "cinematic_s01": ("scenes.cinematic_s01", "render"),
}


class _LazySceneRegistry(Mapping):
    def __init__(self, loaders):
        self._loaders = dict(loaders)
        self._loaded = {}

    def __getitem__(self, name):
        if name in self._loaded:
            return self._loaded[name]
        try:
            module_name, attribute = self._loaders[name]
        except KeyError:
            raise KeyError(name) from None
        value = getattr(import_module(module_name), attribute)
        self._loaded[name] = value
        return value

    def __iter__(self) -> Iterator[str]:
        return iter(self._loaders)

    def __len__(self) -> int:
        return len(self._loaders)

    def __contains__(self, name) -> bool:
        return name in self._loaders


CUSTOM_SCENES = _LazySceneRegistry(_LOADERS)
