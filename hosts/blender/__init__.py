"""Blender host adapter for GearGen.

Wraps ``bpy.types.PropertyGroup`` / ``bpy.types.Operator`` / ``bpy.types.Panel``
around the CAD-agnostic ``GearGen.core`` package.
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


def register():
    from . import register as _register_module
    _register_module.register()


def unregister():
    from . import register as _register_module
    _register_module.unregister()
