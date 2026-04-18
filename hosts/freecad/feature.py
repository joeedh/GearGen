"""FreeCAD ``FeaturePython`` scripted object for GearGen.

Register a ``GearFeature`` on a FreeCAD document. Editing its ``App::Property``
fields and recomputing the document runs the CAD-agnostic gear generator.

Minimal usage (FreeCAD Python console)::

    import GearGen.hosts.freecad.feature as gearfeat
    doc = App.newDocument("gears")
    obj = doc.addObject("Mesh::FeaturePython", "Gear")
    gearfeat.GearFeature(obj)
    obj.ViewObject.Proxy = 0
    doc.recompute()

See ``task_panel.py`` for an optional PySide editing UI.
"""

from ...core.profile import GearProfile, PropNames, HerringShapes
from .adapter import FreeCADHost
from ...core import gear as core_gear


class GearFeature:
    """Scripted-object proxy that exposes a ``GearProfile`` as App::Property fields."""

    def __init__(self, obj):
        self.Type = "Gear"
        self._add_properties(obj)
        obj.Proxy = self

    def _add_properties(self, obj):
        defaults = GearProfile()
        # Map each GearProfile field to the matching App::Property* type.
        for name in vars(defaults).keys():
            value = getattr(defaults, name)
            if name == "local_overrides":
                obj.addProperty("App::PropertyStringList", "local_overrides", "GearGen", "Overridden fields")
                setattr(obj, "local_overrides", [])
                continue
            if name == "herring_shape":
                obj.addProperty("App::PropertyEnumeration", name, "GearGen", name)
                setattr(obj, name, [s[0] for s in HerringShapes])
                setattr(obj, name, value)
                continue
            if isinstance(value, bool):
                obj.addProperty("App::PropertyBool", name, "GearGen", name)
            elif isinstance(value, int):
                obj.addProperty("App::PropertyInteger", name, "GearGen", name)
            elif isinstance(value, float):
                obj.addProperty("App::PropertyFloat", name, "GearGen", name)
            else:
                continue
            try:
                setattr(obj, name, value)
            except Exception:
                pass

    def execute(self, obj):
        """FreeCAD recompute hook — regenerate the mesh."""
        host = FreeCADHost(obj)
        builder = host.get_mesh_builder()
        local = host.get_active_profile()
        scene = host.get_scene_profile()
        result = core_gear.genGear(local, scene, builder, addon_path=host.addon_path())
        host.commit(builder)
        host.write_back(result)
