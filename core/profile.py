"""CAD-agnostic gear profile / configuration.

``GearProfile`` holds all the parameters that drove the old
``bpy.types.PropertyGroup`` (``GearGenProfile``), as plain Python attributes.
Host adapters (Blender's ``bpy.props``, FreeCAD's ``App::Property``) read/write
these fields so the same core algorithm can run in either environment.
"""

from dataclasses import dataclass, field


HerringShapes = [
    ("TRIANGLE", "Triangle", "", 0),
    ("SMOOTHSTEP", "Smoothstep", "", 1),
    ("WIDE", "Wide", "", 2),
    ("PINCHED", "Pinched", "", 3),
]


PropNames = [
    "depth",
    "thickness",
    "modulus",
    "shaft_diameter",
    "zoff",
    "genshaft",
    "spacer_on",
    "spacer_width",
    "spacer_thick",
    "spacer_height",
    "xy_scale",

    "double_helical",
    "helical_angle",
    "subdivisions",
    "taper_on",
    "taper_amount",
    "taper_height",
    "invert_helical",
    "herringchannel_blend",
    "herringchannel_depth",
    "herringchannel_on",
    "herringchannel_width",
    "inner_gear_mode",
    "inner_gear_depth",
    "herring_shape",
    "helical_on",
    "backlash",
    "no_cutouts",
    "pressure_angle",
    "key_shaft",
    "key_depth",
]


NonPropNames = set([
    "numteeth",
    "inner_gear_mode",
    "invert_helical",
    "inner_gear_depth",
    "enabled",
])


PropBits = {name: 1 << i for i, name in enumerate(PropNames)}


CURRENT_VERSION = 0.5
INHERIT_VALUE = -1


@dataclass
class GearProfile:
    """Plain-Python mirror of the former ``GearGenProfile`` PropertyGroup.

    Both Blender (``bpy.props``) and FreeCAD (``App::Property``) adapters build
    one of these and hand it to ``core.gear.genGear``. The ``local_overrides``
    set plays the role of the old Blender ``EnumProperty(ENUM_FLAG)``: names in
    the set are honored locally, otherwise ``resolve()`` falls back to scene.
    """

    # Bookkeeping
    version: float = CURRENT_VERSION
    auto_generate: bool = False
    init: bool = False
    enabled: bool = False
    use_numteeth: bool = False
    paste_local_settings: bool = True
    local_overrides: set = field(default_factory=set)

    # Core gear parameters
    depth: float = 1.0
    thickness: float = 6.0
    modulus: float = 2.0
    shaft_diameter: float = 3.0
    zoff: float = 0.0
    xy_scale: float = 1.0
    pressure_angle: float = 20.0
    backlash: float = 0.05
    numteeth: int = 9
    pitch_out: float = -1.0

    # Shaft / spacer
    genshaft: bool = True
    spacer_on: bool = False
    spacer_width: float = 1.5
    spacer_thick: float = 1.0
    spacer_height: float = 1.5
    key_shaft: bool = False
    key_depth: float = 0.45

    # Helical / herringbone
    double_helical: bool = False
    helical_on: bool = False
    helical_angle: float = 3.0
    subdivisions: int = 16
    invert_helical: bool = False
    herring_shape: str = "TRIANGLE"

    # Herringbone channel
    herringchannel_on: bool = True
    herringchannel_width: float = 0.3
    herringchannel_blend: float = 0.7
    herringchannel_depth: float = 0.2

    # Taper
    taper_on: bool = True
    taper_amount: float = 0.5
    taper_height: float = 0.7

    # Inner-gear mode
    inner_gear_mode: bool = False
    inner_gear_depth: float = 4.0

    # Misc
    no_cutouts: bool = False

    def get(self, name):
        return getattr(self, name)

    def set(self, name, value):
        setattr(self, name, value)

    def as_dict(self):
        d = {}
        for name in PropNames:
            d[name] = getattr(self, name)
        for name in NonPropNames:
            d[name] = getattr(self, name)
        d["numteeth"] = self.numteeth
        d["pitch_out"] = self.pitch_out
        d["local_overrides"] = set(self.local_overrides)
        return d

    @classmethod
    def from_dict(cls, d):
        p = cls()
        for k, v in d.items():
            if hasattr(p, k):
                setattr(p, k, v)
        return p


def resolve(local, scene, name):
    """Return ``local.name`` if it is overridden locally, else ``scene.name``.

    Replacement for the old ``myprops.getprop(object, scene, name)`` which read
    ``object.geargen.local_overrides``. Works on any object exposing
    ``local_overrides`` and the named attribute — Blender's PropertyGroup (via
    the adapter's ``to_core()``), FreeCAD's GearFeature, or a plain
    ``GearProfile``.
    """
    overrides = getattr(local, "local_overrides", None)
    if overrides is not None and name in overrides:
        return getattr(local, name)
    return getattr(scene, name)


def handle_versioning(scene, local):
    """Mutate ``local`` / ``scene`` in place to bring them up to CURRENT_VERSION.

    Port of the old ``myprops.handleVersioning`` logic. Hosts call this before
    running the generator.
    """
    if scene.thickness < 0:
        scene.thickness = -scene.thickness
    if scene.modulus < 0:
        scene.modulus = -scene.modulus
    if scene.version < 0.4:
        scene.depth *= 1.5
    scene.version = CURRENT_VERSION

    if local.version < 0.2:
        local.thickness = INHERIT_VALUE
    if local.version < 0.5:
        local.modulus = -1
    local.version = CURRENT_VERSION
