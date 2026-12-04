"""Registre des collecteurs : ajouter une plateforme = une classe décorée par @register."""
from __future__ import annotations

from .base import Collector

_REGISTRY: dict[str, type[Collector]] = {}


def register(cls: type[Collector]) -> type[Collector]:
    _REGISTRY[cls.name] = cls
    return cls


def _load_builtin() -> None:
    from . import collectors  # noqa: F401  (l'import enregistre les collecteurs)


def available() -> dict[str, type[Collector]]:
    _load_builtin()
    return dict(_REGISTRY)


def build_collector(name: str, options: dict) -> Collector:
    _load_builtin()
    if name not in _REGISTRY:
        raise KeyError(f"collecteur inconnu: {name!r} (disponibles: {sorted(_REGISTRY)})")
    return _REGISTRY[name](**options)
