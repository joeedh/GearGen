"""GearGen — CAD-agnostic involute gear generator.

Directly importable core::

    from GearGen.core import gear, GearProfile, MeshBuilder, Host

Blender add-on entry point::

    from GearGen import register, unregister  # delegate to hosts.blender

FreeCAD add-on entry point::

    from GearGen.hosts.freecad.feature import GearFeature

The root module's ``register()`` / ``unregister()`` functions only load
``hosts.blender`` when ``bpy`` is available, so importing this package from
FreeCAD (or plain Python) does not fail.
"""

bl_info = {
    "name": "Gear Generator",
    "author": "Joseph Eagar",
    "version": (0, 8),
    "blender": (2, 80, 0),
    "location": "Properties > Object > GearGen",
    "description": "Generates gears. Replaces existing mesh data.",
    "warning": "",
    "wiki_url": "",
    "category": "Mesh",
}


def _have_bpy():
    try:
        import bpy  # noqa: F401
        return True
    except ImportError:
        return False


def register():
    if not _have_bpy():
        raise RuntimeError("register() is the Blender entry point; bpy is not available")
    from .hosts.blender import register as _register
    _register()


def unregister():
    if not _have_bpy():
        return
    from .hosts.blender import unregister as _unregister
    _unregister()


if __name__ == "__main__":
    register()
