"""Host (CAD application) abstraction.

A ``Host`` provides the gear generator with:
  - the active-object and scene-level ``GearProfile``
  - a fresh ``MeshBuilder`` per run
  - a commit path (bm.to_mesh in Blender, feature.Mesh/Shape in FreeCAD)
  - write-back of computed values (pitch_out, etc) onto the source object

The ``GearResult`` carries values the generator wants to push back onto the
host's underlying property store.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class GearResult:
    pitch_out: float = -1.0
    numteeth: int = 0
    extras: dict = field(default_factory=dict)


class Host(ABC):
    @abstractmethod
    def get_active_profile(self):
        """Return the active object's ``GearProfile`` (local settings)."""

    @abstractmethod
    def get_scene_profile(self):
        """Return the scene-level ``GearProfile`` (defaults / fallbacks)."""

    @abstractmethod
    def get_mesh_builder(self):
        """Return a fresh ``MeshBuilder`` to populate."""

    @abstractmethod
    def commit(self, builder):
        """Commit ``builder`` to the host's active geometry output
        (bm.to_mesh(ob.data) in Blender, feature.Mesh = ... in FreeCAD)."""

    def write_back(self, result):
        """Optional: push values from ``result`` back onto the host's store."""
        return None

    def report_info(self, msg):
        print(msg)

    def report_error(self, msg):
        print("ERROR:", msg)

    def addon_path(self):
        """Return the on-disk path to the GearGen addon (used by the Node.js
        implicit-gear variant to locate its JS helper). Host-specific because
        Blender and FreeCAD install addons under different directories."""
        return None
