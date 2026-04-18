"""CAD-application host adapters for the GearGen core.

Each subpackage implements ``core.host.Host`` and ``core.mesh.MeshBuilder`` for
a specific CAD environment (Blender, FreeCAD, ...). The core algorithm has no
knowledge of which host is active.
"""
