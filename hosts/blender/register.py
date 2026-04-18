"""Blender registration orchestration (replaces the top-level reload dance)."""

import bpy

from . import props as _props
from . import panels as _panels
from . import operators as _operators


_registered = False


def register():
    global _registered
    if _registered:
        try:
            unregister()
        except Exception:
            print("Failed to unregister gears module")

    _registered = True

    bpy.utils.register_class(_props.GearGenProfile)
    bpy.utils.register_class(_panels.GearPanel)
    bpy.utils.register_class(_panels.SceneGearPanel)

    bpy.types.Object.geargen = bpy.props.PointerProperty(
        type=_props.GearGenProfile,
        update=_props.on_prop_update,
    )
    bpy.types.Scene.geargen = bpy.props.PointerProperty(
        type=_props.GearGenProfile,
        update=_props.on_prop_update,
    )

    for cls in _operators.bpy_classes:
        bpy.utils.register_class(cls)


def unregister():
    global _registered
    if not _registered:
        return
    _registered = False

    for cls in _operators.bpy_classes:
        bpy.utils.unregister_class(cls)

    bpy.utils.unregister_class(_panels.GearPanel)
    bpy.utils.unregister_class(_panels.SceneGearPanel)
    bpy.utils.unregister_class(_props.GearGenProfile)
