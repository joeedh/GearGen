"""Blender property panels (unchanged from the original ``myprops.py`` UI)."""

import bpy


def objectprop(context, layout, prop):
    row = layout.row()
    row2 = row.row()

    if prop in context.object.geargen.local_overrides:
        icon = "UNLOCKED"
        row2.enabled = True
    else:
        icon = "LOCKED"
        row2.enabled = False

    row2.prop(context.object.geargen, prop)
    row.prop_enum(context.object.geargen, "local_overrides", prop, text="", icon=icon)


def uifunc(self, context, gear):
    col = self.layout.column()
    col.prop(context.object.geargen, "enabled")
    col.label(text="Information")
    col.prop(context.object.geargen, "pitch_out")
    col.label(text="Local settings")

    row = col.row()

    col2 = row.column()
    col2.prop(context.object.geargen, "numteeth")
    col2.prop(context.object.geargen, "inner_gear_mode")
    col2 = row.column()
    col2.prop(context.object.geargen, "invert_helical")
    col2.prop(context.object.geargen, "inner_gear_depth")

    col.label(text="Overrides")
    row = col.row()
    col2 = row.column()

    objectprop(context, col2, "modulus")
    objectprop(context, col2, "depth")
    objectprop(context, col2, "thickness")
    objectprop(context, col2, "helical_on")
    objectprop(context, col2, "double_helical")
    objectprop(context, col2, "helical_angle")
    objectprop(context, col2, "herring_shape")
    objectprop(context, col2, "subdivisions")
    objectprop(context, col2, "herringchannel_on")
    objectprop(context, col2, "herringchannel_width")
    objectprop(context, col2, "herringchannel_blend")
    objectprop(context, col2, "herringchannel_depth")
    objectprop(context, col2, "taper_on")
    objectprop(context, col2, "taper_amount")
    objectprop(context, col2, "taper_height")

    col2 = row.column()
    objectprop(context, col2, "pressure_angle")
    objectprop(context, col2, "backlash")
    objectprop(context, col2, "helical_angle")

    row2 = col2.column()
    objectprop(context, row2, "genshaft")
    objectprop(context, row2, "shaft_diameter")

    row2 = col2.column()
    objectprop(context, row2, "key_shaft")

    row2 = col2.column()
    row2.enabled = gear.key_shaft
    objectprop(context, row2, "key_depth")

    row2 = col2.column()
    objectprop(context, row2, "spacer_on")
    objectprop(context, row2, "spacer_width")
    objectprop(context, row2, "spacer_thick")
    objectprop(context, row2, "spacer_height")

    row2 = col2.column()
    objectprop(context, row2, "no_cutouts")

    row = col.column()
    row.operator("object.geargen_recalc_gear")


class GearPanel(bpy.types.Panel):
    bl_label = "Gear Generation"
    bl_idname = "OBJECT_PT_geargen_settings"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "object"

    def draw(self, context):
        layout = self.layout
        box = layout.box()
        box.prop(context.scene.geargen, "paste_local_settings", text="Paste Local Settings")

        row = box.row()
        row.operator("object.geargen_copy_settings")
        row.operator("object.geargen_paste_settings")

        uifunc(self, context, context.object.geargen)


class SceneGearPanel(bpy.types.Panel):
    bl_label = "Default Gear Settings"
    bl_idname = "SCENE_PT_geargen_settings"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "scene"

    def draw(self, context):
        box = self.layout.box()
        box.prop(context.scene.geargen, "paste_local_settings", text="Paste Local Settings")

        row = box.row()
        row.operator("scene.geargen_copy_settings")
        row.operator("scene.geargen_paste_settings")

        row = self.layout.row()
        col = row.column()

        col.prop(context.scene.geargen, "auto_generate")
        col.prop(context.scene.geargen, "depth")
        col.prop(context.scene.geargen, "modulus")
        col.prop(context.scene.geargen, "backlash")
        col.prop(context.scene.geargen, "thickness")
        col.prop(context.scene.geargen, "pressure_angle")
        col.prop(context.scene.geargen, "spacer_on")

        col.label(text="Cutouts")
        col.prop(context.scene.geargen, "no_cutouts")

        col.label(text="Shaft")
        col.prop(context.scene.geargen, "genshaft")

        col2 = col.column()
        col2.enabled = context.scene.geargen.genshaft
        col2.prop(context.scene.geargen, "shaft_diameter")
        col2.prop(context.scene.geargen, "key_shaft")
        col2.prop(context.scene.geargen, "key_depth")

        col.label(text="Herringbone Mode")
        col.prop(context.scene.geargen, "double_helical")
        col.prop(context.scene.geargen, "helical_angle")
        col.prop(context.scene.geargen, "subdivisions")
        col.prop(context.scene.geargen, "herring_shape")

        col.prop(context.scene.geargen, "herringchannel_on")
        col.prop(context.scene.geargen, "herringchannel_width")
        col.prop(context.scene.geargen, "herringchannel_blend")
        col.prop(context.scene.geargen, "herringchannel_depth")

        col.prop(context.scene.geargen, "taper_on")
        if context.scene.geargen.taper_on:
            col.prop(context.scene.geargen, "taper_amount")
            col.prop(context.scene.geargen, "taper_height")

        col.prop(context.scene.geargen, "helical_on")
        col.operator("object.geargen_recalc_all_gears")
