"""Blender operator classes. Each ``execute()`` body constructs a
``BlenderHost``, runs the CAD-agnostic ``core.gear.genGear`` and commits the
result. The hosts/blender package is the only thing that touches ``bpy.types.Operator``.
"""

import bpy

from ...core import gear as core_gear
from ...core.profile import PropNames, NonPropNames
from .adapter import BlenderHost
from . import props as _props


def run_generator(context, ob):
    host = BlenderHost(context, ob)
    builder = host.get_mesh_builder()
    local = host.get_active_profile()
    scene = host.get_scene_profile()
    result = core_gear.genGear(local, scene, builder, addon_path=host.addon_path())
    host.commit(builder)
    host.write_back(result)
    return result


def run_all(ctx=None):
    if ctx is None:
        ctx = bpy.context
    for ob in ctx.scene.objects:
        if ob.geargen.enabled:
            run_generator(ctx, ob)


class RecalcAllGears(bpy.types.Operator):
    """Regenerate every gear-enabled object in the scene."""
    bl_idname = "object.geargen_recalc_all_gears"
    bl_label = "Recalc All Gears"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.active_object is not None

    def execute(self, context):
        run_all(context)
        return {'FINISHED'}


class RecalcGear(bpy.types.Operator):
    """Regenerate the active gear object."""
    bl_idname = "object.geargen_recalc_gear"
    bl_label = "Recalc Gear"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.active_object is not None

    def execute(self, context):
        run_generator(context, context.active_object)
        return {'FINISHED'}


class Clipboard:
    def __init__(self):
        self.clear()

    def clear(self):
        self.props = {}
        self.nonprops = {}


clipboard = Clipboard()


class CopyGearSettingsBase:
    bl_label = "Copy To Clipboard"

    def get_geargen(self, context):
        pass

    def execute(self, context):
        geargen = self.get_geargen(context)
        clipboard.clear()
        for prop in PropNames:
            clipboard.props[prop] = [prop in geargen.local_overrides, getattr(geargen, prop)]
        for prop in NonPropNames:
            clipboard.nonprops[prop] = getattr(geargen, prop)
        return {'FINISHED'}


class CopyGearSettings(bpy.types.Operator, CopyGearSettingsBase):
    bl_idname = "object.geargen_copy_settings"

    @classmethod
    def poll(cls, context):
        return context.active_object is not None

    def get_geargen(self, context):
        return context.active_object.geargen


class SceneCopyGearSettings(bpy.types.Operator, CopyGearSettingsBase):
    bl_idname = "scene.geargen_copy_settings"

    @classmethod
    def poll(cls, context):
        return context.scene is not None

    def get_geargen(self, context):
        return context.scene.geargen


class PasteGearSettingsBase:
    bl_label = "Paste"

    def can_paste_unused(self, context):
        return True

    def execute(self, context):
        if isinstance(self, PasteGearSettings):
            geargen = context.active_object.geargen
        else:
            geargen = context.scene.geargen

        geargen.local_overrides = set()

        if context.scene.geargen.paste_local_settings:
            for nonprop, value in clipboard.nonprops.items():
                setattr(geargen, nonprop, value)

        for prop, item in clipboard.props.items():
            if not item[0] and not self.can_paste_unused(context):
                continue
            if prop in NonPropNames:
                continue
            setattr(geargen, prop, item[1])
            if item[0] and prop not in geargen.local_overrides:
                geargen.local_overrides = set(geargen.local_overrides).union(set([prop]))
            elif not item[0] and prop in geargen.local_overrides:
                geargen.local_overrides.remove(prop)

        return {'FINISHED'}


class PasteGearSettings(bpy.types.Operator, PasteGearSettingsBase):
    bl_idname = "object.geargen_paste_settings"
    bl_label = "Paste"
    bl_options = {'UNDO'}

    def can_paste_unused(self, context):
        return True

    @classmethod
    def poll(cls, context):
        return context.active_object is not None


class ScenePasteGearSettings(bpy.types.Operator, PasteGearSettingsBase):
    bl_idname = "scene.geargen_paste_settings"
    bl_label = "Paste"
    bl_options = {'UNDO'}

    def can_paste_unused(self, context):
        return False

    @classmethod
    def poll(cls, context):
        return context.scene is not None


bpy_classes = [
    RecalcAllGears,
    CopyGearSettings,
    PasteGearSettings,
    RecalcGear,
    SceneCopyGearSettings,
    ScenePasteGearSettings,
]


def on_update(self, context):
    if context.scene.geargen.auto_generate:
        run_all()


_props.register_prop_update(on_update)
