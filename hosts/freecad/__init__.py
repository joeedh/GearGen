"""FreeCAD host adapter for GearGen.

Provides ``FreeCADHost`` and ``PartMeshBuilder`` implementing the same
``core.Host`` / ``core.MeshBuilder`` contract as the Blender adapter. The
FreeCAD path does not use Blender's ``bmesh`` — it builds an in-memory
half-edge structure using ``core.mesh_ops`` for the few topological
operations the gear generator needs, and on ``commit`` converts to a
``Mesh.Mesh`` (or ``Part.Shape``) attached to a ``FeaturePython`` scripted
object.

See ``feature.py`` for the scripted-object definition and ``adapter.py`` for
the mesh builder. ``task_panel.py`` (optional) provides a PySide task panel.
"""
