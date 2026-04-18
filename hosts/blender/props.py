"""Blender ``PropertyGroup`` declarations and update hooks.

The ``GearGenProfile`` class mirrors every field on ``core.GearProfile``. It is
read by ``adapter._propgroup_to_core`` before each gear generation. Property
names and defaults are kept in lock-step with the core dataclass.
"""

import bpy

from ...core.profile import (
    PropNames, HerringShapes, CURRENT_VERSION, INHERIT_VALUE,
)


prop_updates = []
_block_updates = False


def stop_prop_updates():
    global _block_updates
    _block_updates = True


def start_prop_updates():
    global _block_updates
    _block_updates = False


def register_prop_update(cb):
    global prop_updates
    prop_updates = [cb]


def on_prop_update(self, context):
    global prop_updates, _block_updates
    if _block_updates:
        return
    for cb in prop_updates:
        cb(self, context)


def _makePropEnum():
    return [(p, p, p, 1 << i) for i, p in enumerate(PropNames)]


_enumdef = _makePropEnum()


class GearGenProfile(bpy.types.PropertyGroup):
    local_overrides: bpy.props.EnumProperty(
        items=_enumdef, name="overrides", options={"ENUM_FLAG"}, update=on_prop_update,
    )

    key_shaft: bpy.props.BoolProperty(default=False)
    key_depth: bpy.props.FloatProperty(default=0.45)

    version: bpy.props.FloatProperty(default=CURRENT_VERSION)
    auto_generate: bpy.props.BoolProperty(default=False)

    depth: bpy.props.FloatProperty(default=1.0, update=on_prop_update)
    thickness: bpy.props.FloatProperty(default=6, update=on_prop_update)
    modulus: bpy.props.FloatProperty(default=2.0, update=on_prop_update)

    init: bpy.props.BoolProperty(update=on_prop_update)
    enabled: bpy.props.BoolProperty(update=on_prop_update)
    genshaft: bpy.props.BoolProperty(default=True, update=on_prop_update)
    shaft_diameter: bpy.props.FloatProperty(default=3, update=on_prop_update)
    zoff: bpy.props.FloatProperty(update=on_prop_update)

    spacer_on: bpy.props.BoolProperty(default=False, update=on_prop_update)
    spacer_width: bpy.props.FloatProperty(default=1.5, update=on_prop_update)
    spacer_thick: bpy.props.FloatProperty(default=1, update=on_prop_update)
    spacer_height: bpy.props.FloatProperty(default=1.5, update=on_prop_update)

    xy_scale: bpy.props.FloatProperty(default=1.0, update=on_prop_update)

    double_helical: bpy.props.BoolProperty(update=on_prop_update)
    helical_angle: bpy.props.FloatProperty(default=3.0, update=on_prop_update)
    subdivisions: bpy.props.IntProperty(default=16, update=on_prop_update)

    taper_on: bpy.props.BoolProperty(default=True, update=on_prop_update)
    taper_amount: bpy.props.FloatProperty(default=0.5, update=on_prop_update)
    taper_height: bpy.props.FloatProperty(default=0.7, update=on_prop_update)

    invert_helical: bpy.props.BoolProperty(default=False, update=on_prop_update)

    herringchannel_on: bpy.props.BoolProperty(default=True, update=on_prop_update)
    herringchannel_width: bpy.props.FloatProperty(default=0.3, update=on_prop_update)
    herringchannel_blend: bpy.props.FloatProperty(default=0.7, update=on_prop_update)
    herringchannel_depth: bpy.props.FloatProperty(default=0.2, update=on_prop_update)

    inner_gear_mode: bpy.props.BoolProperty(default=False, update=on_prop_update)
    inner_gear_depth: bpy.props.FloatProperty(default=4.0, update=on_prop_update)

    herring_shape: bpy.props.EnumProperty(default="TRIANGLE", items=HerringShapes, update=on_prop_update)

    helical_on: bpy.props.BoolProperty(default=False, update=on_prop_update)
    backlash: bpy.props.FloatProperty(default=0.05, update=on_prop_update)

    pitch_out: bpy.props.FloatProperty(
        default=-1, name="Pitch Radius",
        description="Final generated pitch radius.\nGears should be spaced apart by the sums of their pitch radii",
    )
    numteeth: bpy.props.IntProperty(default=9, update=on_prop_update)
    use_numteeth: bpy.props.BoolProperty(default=False, update=on_prop_update)
    no_cutouts: bpy.props.BoolProperty(default=False, update=on_prop_update)

    pressure_angle: bpy.props.FloatProperty(default=20, update=on_prop_update)

    paste_local_settings: bpy.props.BoolProperty(default=True)

    def set_defaults(self):
        self.init = True
        self.genshaft = True
        self.zoff = 0
        self.spacer_on = False
        self.spacer_width = 1.5
        self.spacer_thick = 1
        self.enabled = False
        self.depth = 2.0
        self.thickness = 2.0


def handleVersioningOb(scene, ob):
    if ob.geargen.version < 0.2:
        ob.geargen.thickness = INHERIT_VALUE
    if ob.geargen.version < 0.5:
        ob.geargen.modulus = -1
    ob.geargen.version = CURRENT_VERSION


def handleVersioningScene(scene, ob):
    gear = scene.geargen
    if gear.thickness < 0:
        gear.thickness = -gear.thickness
    if gear.modulus < 0:
        gear.modulus = -gear.modulus
    if gear.version < 0.4:
        gear.depth *= 1.5
    gear.version = CURRENT_VERSION


def handleVersioning(scene, ob):
    stop_prop_updates()
    handleVersioningScene(scene, ob)
    handleVersioningOb(scene, ob)
    start_prop_updates()
