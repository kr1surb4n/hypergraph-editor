# Small attribute components that describe view, data, and mutability as separate pieces.

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PresentationAttrs:
    # Store local placement and size values for how an item is shown.
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0


@dataclass
class ViewAttrs:
    # Store the chosen representation and view-local settings for an item.
    representation: str = ""


@dataclass
class DataAttrs:
    # Store data-facing attributes that may come from linked or local sources.
    payload: Any = None


@dataclass
class MutabilityAttrs:
    # Store whether linked data or source location can be changed by default.
    data_writable: bool = False
    source_location_writable: bool = False


@dataclass
class ProvenanceAttrs:
    # Store where an item or copy came from.
    source: Any = None


@dataclass
class ExtensionAttrs:
    # Store namespaced extra fields without hard-coding their shape.
    extra: dict[str, Any] = field(default_factory=dict)
