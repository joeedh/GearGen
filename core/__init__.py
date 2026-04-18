"""CAD-agnostic core for GearGen.

This package contains the gear generation algorithm and data model with no
dependency on Blender (bpy/bmesh/mathutils) or FreeCAD. Host adapters live in
``GearGen.hosts``.
"""

from . import mathx, mesh, profile, host, myrandom
from .profile import (
    GearProfile,
    PropNames,
    NonPropNames,
    PropBits,
    HerringShapes,
    CURRENT_VERSION,
    INHERIT_VALUE,
    resolve,
)
from .mathx import Vec3
from .mesh import MeshBuilder
from .host import Host, GearResult

__all__ = [
    "mathx", "mesh", "profile", "host", "myrandom",
    "GearProfile", "PropNames", "NonPropNames", "PropBits",
    "HerringShapes", "CURRENT_VERSION", "INHERIT_VALUE", "resolve",
    "Vec3", "MeshBuilder", "Host", "GearResult",
]
