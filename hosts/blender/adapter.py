"""Blender implementations of ``core.MeshBuilder`` and ``core.Host``.

``BMeshBuilder`` is a thin passthrough over ``bmesh`` — each method maps to a
single ``bmesh``/``bmesh.ops`` call so Blender's native performance is
preserved. ``BlenderHost`` hands Profile/GearProfile values to the core by
copying out of the active object's/scene's ``GearGenProfile`` PropertyGroup.
"""

import os
import sys

import bpy
import bmesh
from mathutils import Vector

from ...core import GearProfile, MeshBuilder, Host, GearResult
from ...core.profile import PropNames, NonPropNames


class BMeshBuilder(MeshBuilder):
    """Thin ``bmesh`` wrapper implementing ``core.MeshBuilder``.

    bmesh's own ``BMVert``/``BMEdge``/``BMFace`` already satisfy the handle
    protocols the core expects (``.co``, ``.index``, ``.verts``, ``.link_edges``,
    ``.link_faces``, ``.other_vert``) so the builder can return them directly.
    """

    def __init__(self, bm=None):
        self.bm = bm if bm is not None else bmesh.new()

    # primitives
    def add_vert(self, co):
        return self.bm.verts.new(Vector([co[0], co[1], co[2]]))

    def add_edge(self, v1, v2):
        return self.bm.edges.new([v1, v2])

    def add_face(self, verts):
        return self.bm.faces.new(verts)

    def remove_vert(self, v):
        self.bm.verts.remove(v)

    def remove_edge(self, e):
        self.bm.edges.remove(e)

    def remove_face(self, f):
        self.bm.faces.remove(f)

    # iteration
    def iter_verts(self): return iter(self.bm.verts)
    def iter_edges(self): return iter(self.bm.edges)
    def iter_faces(self): return iter(self.bm.faces)

    @property
    def verts(self): return self.bm.verts

    @property
    def edges(self): return self.bm.edges

    @property
    def faces(self): return self.bm.faces

    # indexing
    def index_update_verts(self): self.bm.verts.index_update()
    def index_update_edges(self): self.bm.edges.index_update()

    # ops
    def extrude_face_region(self, geom):
        return bmesh.ops.extrude_face_region(self.bm, geom=geom)["geom"]

    def remove_doubles(self, verts, dist):
        return bmesh.ops.remove_doubles(self.bm, verts=list(verts), dist=dist)

    def triangle_fill(self, edges, use_beauty=True):
        return bmesh.ops.triangle_fill(self.bm, edges=list(edges), use_beauty=use_beauty)

    def recalc_face_normals(self, faces=None):
        if faces is None:
            faces = list(self.bm.faces)
        return bmesh.ops.recalc_face_normals(self.bm, faces=list(faces))

    def reverse_faces(self, faces):
        return bmesh.ops.reverse_faces(self.bm, faces=list(faces))

    def dissolve_faces(self, faces):
        return bmesh.ops.dissolve_faces(self.bm, faces=list(faces))

    def smooth_vert(self, verts, factor=1.0):
        return bmesh.ops.smooth_vert(self.bm, verts=list(verts), factor=factor)

    def duplicate(self, geom):
        return bmesh.ops.duplicate(self.bm, geom=list(geom))

    def edge_split(self, edge, vert, factor):
        return bmesh.utils.edge_split(edge, vert, factor)

    def normal_update(self):
        self.bm.normal_update()

    def copy(self):
        new = BMeshBuilder(self.bm.copy())
        return new

    def commit_to_object(self, ob):
        self.bm.to_mesh(ob.data)
        ob.data.update()


def _propgroup_to_core(pg):
    """Copy a ``GearGenProfile`` PropertyGroup into a plain ``GearProfile``."""
    p = GearProfile()
    for name in PropNames:
        if hasattr(pg, name):
            setattr(p, name, getattr(pg, name))
    for name in NonPropNames:
        if hasattr(pg, name):
            setattr(p, name, getattr(pg, name))
    p.numteeth = int(getattr(pg, "numteeth", p.numteeth))
    p.use_numteeth = bool(getattr(pg, "use_numteeth", p.use_numteeth))
    p.version = float(getattr(pg, "version", p.version))
    p.pitch_out = float(getattr(pg, "pitch_out", p.pitch_out))
    p.zoff = float(getattr(pg, "zoff", p.zoff))
    overrides = getattr(pg, "local_overrides", None)
    if overrides is not None:
        p.local_overrides = set(overrides)
    return p


def _find_addon_path():
    """Locate the GearGen addon directory on disk (contains implicitgear/)."""
    results = []
    for path in sys.path:
        path = os.path.abspath(os.path.normpath(path))
        if "scripts" + os.path.sep + "addons" in path:
            results.append(path)
    for path in results:
        candidate = os.path.join(path, "GearGen")
        if os.path.exists(candidate) and os.path.exists(os.path.join(candidate, "implicitgear")):
            return candidate
    # Fall back to this file's parents: hosts/blender/adapter.py -> GearGen/
    here = os.path.dirname(os.path.abspath(__file__))
    candidate = os.path.abspath(os.path.join(here, "..", ".."))
    if os.path.exists(os.path.join(candidate, "implicitgear")):
        return candidate
    return None


class BlenderHost(Host):
    def __init__(self, context, ob=None):
        self.context = context
        self.ob = ob if ob is not None else context.active_object

    def get_active_profile(self):
        return _propgroup_to_core(self.ob.geargen)

    def get_scene_profile(self):
        return _propgroup_to_core(self.context.scene.geargen)

    def get_mesh_builder(self):
        return BMeshBuilder()

    def commit(self, builder):
        builder.commit_to_object(self.ob)

    def write_back(self, result):
        if result is None:
            return
        self.ob.geargen.pitch_out = result.pitch_out

    def addon_path(self):
        return _find_addon_path()

    def report_info(self, msg):
        print(msg)

    def report_error(self, msg):
        print("ERROR:", msg)
