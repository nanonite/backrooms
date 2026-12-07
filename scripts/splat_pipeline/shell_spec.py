#!/usr/bin/env python3
"""The authored collision shell: a reviewable footprint, planes and obstacles.

A reconstructed splat is a rendering of surfaces, not a statement about which
side of them a person can stand on: the voxel pipeline's shell sealed parts of
the walked route and its floor support varied from 55 % to 100 % across
captures.  This module carries the alternative the proposals call *authoring*:
the collision is declared as explicit, axis-aligned plan rectangles between the
measured floor and ceiling planes, and every number in the declaration records
where it came from.

Two kinds of claim are separated on purpose:

* **geometry** -- the footprint rectangles, the floor and ceiling planes, the
  obstacle boxes.  This is what the mesh and the occupancy are built from.
* **openings** -- named rectangles that must remain free.  A doorway is an
  author's claim that a gap exists; :func:`ShellSpec.validate_openings` checks
  the claim against the geometry, so an opening cannot be recorded where a wall
  or post fills it.

Nothing here reads a splat: :mod:`shell_author` derives a candidate spec from
the reconstruction's own floor/obstruction evidence, and a person can edit the
JSON instead.  The builder treats both identically.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

#: Schema version of the candidate-local spec file.
SCHEMA_VERSION = 1


class ShellSpecError(ValueError):
    """Raised when an authored shell spec is malformed or self-contradictory."""


@dataclass(frozen=True)
class PlanRect:
    """An axis-aligned world x/z rectangle, in metres."""

    x0: float
    x1: float
    z0: float
    z1: float
    source: str = ""

    def __post_init__(self) -> None:
        if not self.x0 < self.x1 or not self.z0 < self.z1:
            raise ShellSpecError(
                "plan rectangle is degenerate: x %.4f..%.4f, z %.4f..%.4f"
                % (self.x0, self.x1, self.z0, self.z1)
            )

    def contains(self, point) -> bool:
        """Whether a world ``(x, z)`` pair lies inside the rectangle."""
        return self.x0 <= point[0] < self.x1 and self.z0 <= point[1] < self.z1

    def to_json(self) -> dict:
        record = {
            "x": [round(self.x0, 6), round(self.x1, 6)],
            "z": [round(self.z0, 6), round(self.z1, 6)],
        }
        if self.source:
            record["source"] = self.source
        return record

    @classmethod
    def from_json(cls, data: dict, label: str) -> "PlanRect":
        try:
            x = data["x"]
            z = data["z"]
            return cls(
                x0=float(x[0]),
                x1=float(x[1]),
                z0=float(z[0]),
                z1=float(z[1]),
                source=str(data.get("source", label)),
            )
        except (KeyError, TypeError, ValueError, IndexError) as error:
            raise ShellSpecError("%s is not an {x: [x0, x1], z: [z0, z1]} record" % label) from error


@dataclass(frozen=True)
class ObstacleBox(PlanRect):
    """A solid box cut out of the walkable plan: a post or an interior wall.

    ``base_m`` and ``top_m`` are world heights; by default the obstacle fills the
    cavity from the authored floor surface to the ceiling, because a splat
    obstruction band at 0.30--1.80 m says a column blocks a person but says
    nothing reliable about where the object above it stops.
    """

    base_m: float | None = None
    top_m: float | None = None

    def to_json(self) -> dict:
        record = super().to_json()
        if self.base_m is not None:
            record["base_m"] = round(self.base_m, 6)
        if self.top_m is not None:
            record["top_m"] = round(self.top_m, 6)
        return record

    @classmethod
    def from_json(cls, data: dict, label: str) -> "ObstacleBox":
        rect = PlanRect.from_json(data, label)
        return cls(
            x0=rect.x0,
            x1=rect.x1,
            z0=rect.z0,
            z1=rect.z1,
            source=rect.source,
            base_m=None if data.get("base_m") is None else float(data["base_m"]),
            top_m=None if data.get("top_m") is None else float(data["top_m"]),
        )


@dataclass(frozen=True)
class Opening(PlanRect):
    """A named gap that must remain navigable through the authored shell."""

    name: str = "opening"
    note: str = ""

    def to_json(self) -> dict:
        record = super().to_json()
        record["name"] = self.name
        if self.note:
            record["note"] = self.note
        return record

    @classmethod
    def from_json(cls, data: dict, label: str) -> "Opening":
        rect = PlanRect.from_json(data, label)
        name = str(data.get("name", "")).strip()
        if not name:
            raise ShellSpecError("%s has no name" % label)
        return cls(
            x0=rect.x0,
            x1=rect.x1,
            z0=rect.z0,
            z1=rect.z1,
            source=rect.source,
            name=name,
            note=str(data.get("note", "")),
        )


@dataclass(frozen=True)
class ShellSpec:
    """One candidate's authored collision shell."""

    scene_id: str
    floor_surface_m: float
    ceiling_surface_m: float
    footprint: tuple[PlanRect, ...]
    obstacles: tuple[ObstacleBox, ...] = ()
    openings: tuple[Opening, ...] = ()
    floor_thickness_m: float = 0.30
    ceiling_thickness_m: float = 0.30
    wall_thickness_m: float = 0.30
    origin: str = ""
    notes: str = ""
    schema_version: int = SCHEMA_VERSION

    def validate(self) -> None:
        """Reject a spec that cannot produce one closed shell."""
        if self.schema_version != SCHEMA_VERSION:
            raise ShellSpecError(
                "schema_version %r is not supported (expected %d)"
                % (self.schema_version, SCHEMA_VERSION)
            )
        if not self.scene_id:
            raise ShellSpecError("the spec carries no scene_id")
        if not np.isfinite([self.floor_surface_m, self.ceiling_surface_m]).all():
            raise ShellSpecError("the floor and ceiling planes must be finite")
        if not self.ceiling_surface_m > self.floor_surface_m:
            raise ShellSpecError(
                "ceiling %.4f is not above floor %.4f" % (self.ceiling_surface_m, self.floor_surface_m)
            )
        for name in ("floor_thickness_m", "ceiling_thickness_m", "wall_thickness_m"):
            if getattr(self, name) <= 0.0:
                raise ShellSpecError("%s must be positive" % name)
        if not self.footprint:
            raise ShellSpecError("the footprint has no rectangles")
        self.validate_openings()

    def validate_openings(self) -> None:
        """Require every declared opening to be free and inside the footprint.

        This is the check that makes an opening an authored *claim* rather than a
        label: a doorway as wide as its declared rectangle has to exist in the
        same geometry the mesh is built from.
        """
        for opening in self.openings:
            centre = (0.5 * (opening.x0 + opening.x1), 0.5 * (opening.z0 + opening.z1))
            if not any(rect.contains(centre) for rect in self.footprint):
                raise ShellSpecError(
                    "opening %r is not inside the footprint at %s"
                    % (opening.name, np.round(centre, 4).tolist())
                )
            for obstacle in self.obstacles:
                if _overlap(opening, obstacle):
                    raise ShellSpecError(
                        "opening %r overlaps obstacle %r; the gap it claims is solid"
                        % (opening.name, obstacle.source or "unlabelled")
                    )

    def bounds(self) -> tuple[np.ndarray, np.ndarray]:
        """Return the footprint's world x/z minimum and maximum corners."""
        low = np.array(
            [min(rect.x0 for rect in self.footprint), min(rect.z0 for rect in self.footprint)]
        )
        high = np.array(
            [max(rect.x1 for rect in self.footprint), max(rect.z1 for rect in self.footprint)]
        )
        return low, high

    def footprint_area_m2(self) -> float:
        """Return the exact area of the union of the footprint rectangles.

        A coordinate-compression sweep rather than a raster: the rectangles of a
        derived spec are many and narrow, and a millimetre raster over a 15 x 10 m
        room would allocate far more than the geometry it is measuring.
        """
        xs = np.unique(np.concatenate([[rect.x0, rect.x1] for rect in self.footprint]))
        zs = np.unique(np.concatenate([[rect.z0, rect.z1] for rect in self.footprint]))
        area = 0.0
        for first in range(len(xs) - 1):
            cx = 0.5 * (xs[first] + xs[first + 1])
            width = xs[first + 1] - xs[first]
            for second in range(len(zs) - 1):
                cz = 0.5 * (zs[second] + zs[second + 1])
                if any(rect.x0 <= cx < rect.x1 and rect.z0 <= cz < rect.z1 for rect in self.footprint):
                    area += width * (zs[second + 1] - zs[second])
        return float(area)

    def to_json(self) -> dict:
        record = {
            "schema_version": self.schema_version,
            "scene_id": self.scene_id,
            "floor": {
                "surface_m": round(self.floor_surface_m, 6),
                "thickness_m": self.floor_thickness_m,
            },
            "ceiling": {
                "surface_m": round(self.ceiling_surface_m, 6),
                "thickness_m": self.ceiling_thickness_m,
            },
            "wall_thickness_m": self.wall_thickness_m,
            "footprint": [rect.to_json() for rect in self.footprint],
            "obstacles": [box.to_json() for box in self.obstacles],
            "openings": [opening.to_json() for opening in self.openings],
            "origin": self.origin,
            "notes": self.notes,
        }
        return record

    @classmethod
    def from_json(cls, data: dict) -> "ShellSpec":
        try:
            floor = data["floor"]
            ceiling = data["ceiling"]
            spec = cls(
                schema_version=int(data.get("schema_version", SCHEMA_VERSION)),
                scene_id=str(data["scene_id"]),
                floor_surface_m=float(floor["surface_m"]),
                ceiling_surface_m=float(ceiling["surface_m"]),
                floor_thickness_m=float(floor.get("thickness_m", 0.30)),
                ceiling_thickness_m=float(ceiling.get("thickness_m", 0.30)),
                wall_thickness_m=float(data.get("wall_thickness_m", 0.30)),
                footprint=tuple(
                    PlanRect.from_json(entry, "footprint[%d]" % index)
                    for index, entry in enumerate(data["footprint"])
                ),
                obstacles=tuple(
                    ObstacleBox.from_json(entry, "obstacles[%d]" % index)
                    for index, entry in enumerate(data.get("obstacles", ()))
                ),
                openings=tuple(
                    Opening.from_json(entry, "openings[%d]" % index)
                    for index, entry in enumerate(data.get("openings", ()))
                ),
                origin=str(data.get("origin", "")),
                notes=str(data.get("notes", "")),
            )
        except (KeyError, TypeError, ValueError) as error:
            if isinstance(error, ShellSpecError):
                raise
            raise ShellSpecError("spec is missing a required record: %s" % error) from error
        spec.validate()
        return spec

    @classmethod
    def load(cls, path: str | Path) -> "ShellSpec":
        """Load and validate a spec file."""
        resolved = Path(path)
        if not resolved.exists():
            raise ShellSpecError("no shell spec at %s" % resolved)
        with resolved.open(encoding="utf-8") as handle:
            return cls.from_json(json.load(handle))

    def save(self, path: str | Path) -> Path:
        """Write the spec as pretty JSON and return the path."""
        resolved = Path(path)
        resolved.parent.mkdir(parents=True, exist_ok=True)
        with resolved.open("w", encoding="utf-8") as handle:
            json.dump(self.to_json(), handle, indent=2)
            handle.write("\n")
        return resolved


@dataclass(frozen=True)
class ShellEvidence:
    """Why an authored spec looks the way it does, kept beside the geometry."""

    method: str
    details: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {"method": self.method, "details": self.details}


def _overlap(first: PlanRect, second: PlanRect) -> bool:
    """Whether two plan rectangles share any area."""
    return (
        first.x0 < second.x1
        and second.x0 < first.x1
        and first.z0 < second.z1
        and second.z0 < first.z1
    )
