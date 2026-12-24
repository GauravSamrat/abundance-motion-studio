"""Combined native and custom scene registry used by the timeline/compiler."""
from collections.abc import Iterator, Mapping

from templates import TEMPLATES
from scenes import CUSTOM_SCENES


class SceneRegistry(Mapping):
    def __init__(self, native, custom):
        self._native = native
        self._custom = custom

    def __getitem__(self, name):
        if name in self._native:
            return self._native[name]
        try:
            return self._custom[name]
        except KeyError:
            raise KeyError(name) from None

    def __iter__(self) -> Iterator[str]:
        seen = set()
        for source in (self._native, self._custom):
            for name in source:
                if name not in seen:
                    seen.add(name)
                    yield name

    def __len__(self) -> int:
        return len(set(self._native) | set(self._custom))

    def __contains__(self, name) -> bool:
        return name in self._native or name in self._custom


SCENES = SceneRegistry(TEMPLATES, CUSTOM_SCENES)
